#!/usr/bin/env python3
"""
Chia Farming Node Local Exporter
==================================
Scrapes the local Chia RPC endpoints (full_node, wallet, harvester, farmer)
and exposes metrics in Prometheus format.

Chia RPC requires mutual TLS — uses the SSL certs in ~/.chia/mainnet/config/ssl/.

Endpoints:
  Full node RPC: https://localhost:8555  (cert: full_node)
  Wallet RPC:    https://localhost:9256  (cert: wallet)
  Harvester RPC: https://localhost:8560  (cert: harvester)
  Farmer RPC:    https://localhost:8559  (cert: farmer)

Start:   py chia-exporter.py
Metrics: http://localhost:9662/metrics
"""

import http.server
import socketserver
import urllib.request
import ssl
import json
import sys
import os

LISTEN_PORT = 9662
LISTEN_HOST = "0.0.0.0"
CHIA_SSL_DIR = os.path.expandvars(r"%USERPROFILE%\.chia\mainnet\config\ssl")
REQUEST_TIMEOUT = 8
MOJOS_PER_XCH = 10 ** 12

RPCS = {
    "full_node":  ("full_node", 8555),
    "wallet":     ("wallet",    9256),
    "harvester":  ("harvester", 8560),
    "farmer":     ("farmer",    8559),
}


def make_ctx(cert_subdir):
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    ctx.load_cert_chain(
        certfile=os.path.join(CHIA_SSL_DIR, cert_subdir, f"private_{cert_subdir}.crt"),
        keyfile=os.path.join(CHIA_SSL_DIR, cert_subdir, f"private_{cert_subdir}.key"),
    )
    return ctx


def rpc(subsystem, endpoint, body=b"{}"):
    cert_subdir, port = RPCS[subsystem]
    ctx = make_ctx(cert_subdir)
    req = urllib.request.Request(
        f"https://localhost:{port}{endpoint}",
        data=body, headers={"Content-Type": "application/json"}, method="POST",
    )
    with urllib.request.urlopen(req, context=ctx, timeout=REQUEST_TIMEOUT) as r:
        return json.loads(r.read())


def fetch():
    out = {"full_node_up": 0, "wallet_up": 0, "harvester_up": 0, "farmer_up": 0}

    # Full node + blockchain state
    try:
        bs = rpc("full_node", "/get_blockchain_state").get("blockchain_state", {})
        out["full_node_up"] = 1
        sync = bs.get("sync", {})
        peak = bs.get("peak", {})
        out["fn_synced"] = 1 if sync.get("synced") else 0
        out["fn_sync_mode"] = 1 if sync.get("sync_mode") else 0
        out["fn_progress_height"] = int(sync.get("sync_progress_height", 0) or 0)
        out["fn_tip_height"] = int(sync.get("sync_tip_height", 0) or 0)
        out["fn_peak_height"] = int(peak.get("height", 0) or 0)
        out["fn_netspace_bytes"] = int(bs.get("space", 0) or 0)
        out["fn_difficulty"] = int(bs.get("difficulty", 0) or 0)
        out["fn_mempool_size"] = int(bs.get("mempool_size", 0) or 0)
    except Exception as e:
        sys.stderr.write(f"[chia] full_node fail: {e}\n")

    try:
        conns = rpc("full_node", "/get_connections").get("connections", [])
        out["fn_peer_count"] = len(conns)
    except Exception:
        out["fn_peer_count"] = 0

    # Wallet sync + balances
    try:
        ws = rpc("wallet", "/get_sync_status")
        out["wallet_up"] = 1
        out["w_synced"] = 1 if ws.get("synced") else 0
        out["w_syncing"] = 1 if ws.get("syncing") else 0
    except Exception as e:
        sys.stderr.write(f"[chia] wallet sync fail: {e}\n")

    out["w_balance_mojos"] = 0
    out["w_pending_balance_mojos"] = 0
    out["w_wallets_count"] = 0
    if out["wallet_up"]:
        try:
            wallets = rpc("wallet", "/get_wallets").get("wallets", [])
            out["w_wallets_count"] = len(wallets)
            for w in wallets:
                wid = w.get("id")
                if wid is None:
                    continue
                try:
                    bal = rpc("wallet", "/get_wallet_balance",
                              json.dumps({"wallet_id": wid}).encode()).get("wallet_balance", {})
                    out["w_balance_mojos"] += int(bal.get("confirmed_wallet_balance", 0) or 0)
                    out["w_pending_balance_mojos"] += int(bal.get("unconfirmed_wallet_balance", 0) or 0)
                except Exception:
                    pass
        except Exception:
            pass

    # Harvester — Plots
    out["h_plot_count"] = 0
    out["h_plot_size_bytes"] = 0
    out["h_no_key_plot_count"] = 0
    out["h_failed_to_open_plot_count"] = 0
    try:
        d = rpc("harvester", "/get_plots")
        out["harvester_up"] = 1
        plots = d.get("plots", []) or []
        out["h_plot_count"] = len(plots)
        out["h_plot_size_bytes"] = sum(int(p.get("file_size", 0) or 0) for p in plots)
        out["h_no_key_plot_count"] = len(d.get("no_key_filenames", []) or [])
        out["h_failed_to_open_plot_count"] = len(d.get("failed_to_open_filenames", []) or [])
    except Exception as e:
        sys.stderr.write(f"[chia] harvester fail: {e}\n")

    # Farmer — Pool state
    out["f_pool_count"] = 0
    out["f_pool_points"] = 0
    out["f_pool_difficulty"] = 0
    try:
        d = rpc("farmer", "/get_pool_state")
        out["farmer_up"] = 1
        pools = d.get("pool_state", []) or []
        out["f_pool_count"] = len(pools)
        for p in pools:
            out["f_pool_points"] += int(p.get("current_points", 0) or 0)
            out["f_pool_difficulty"] = max(out["f_pool_difficulty"], int(p.get("current_difficulty", 0) or 0))
    except Exception:
        try:
            rpc("farmer", "/get_signage_points")
            out["farmer_up"] = 1
        except Exception:
            pass

    # Farmer — Recent signage points (eligible plots avg)
    out["f_eligible_plots_avg"] = 0
    try:
        d = rpc("farmer", "/get_signage_points")
        sps = d.get("signage_points", []) or []
        if sps:
            eligible = [int(sp.get("proofs", [{}])[0].get("eligible_plots", 0) or 0) for sp in sps[-20:]]
            if eligible:
                out["f_eligible_plots_avg"] = sum(eligible) / len(eligible)
    except Exception:
        pass

    return out


METRIC_DEFS = [
    ("chia_full_node_up", "gauge", "Whether Chia full_node RPC is reachable"),
    ("chia_wallet_up", "gauge", "Whether Chia wallet RPC is reachable"),
    ("chia_harvester_up", "gauge", "Whether Chia harvester RPC is reachable"),
    ("chia_farmer_up", "gauge", "Whether Chia farmer RPC is reachable"),
    ("chia_full_node_synced", "gauge", "1 if full node is fully synced to network tip"),
    ("chia_full_node_sync_mode", "gauge", "1 if full node is actively syncing"),
    ("chia_full_node_progress_height", "gauge", "Current sync height of the local full node"),
    ("chia_full_node_tip_height", "gauge", "Network tip block height (target)"),
    ("chia_full_node_peak_height", "gauge", "Current local peak height"),
    ("chia_full_node_peer_count", "gauge", "Number of connected peers"),
    ("chia_full_node_netspace_bytes", "gauge", "Estimated network total netspace in bytes"),
    ("chia_full_node_difficulty", "gauge", "Current network difficulty"),
    ("chia_full_node_mempool_size", "gauge", "Pending transactions in mempool"),
    ("chia_wallet_synced", "gauge", "Wallet sync status"),
    ("chia_wallet_syncing", "gauge", "Wallet is in syncing mode"),
    ("chia_wallet_count", "gauge", "Number of wallets"),
    ("chia_wallet_balance_mojos", "gauge", "Confirmed wallet balance in mojos (1 XCH = 1e12 mojos)"),
    ("chia_wallet_balance_xch", "gauge", "Confirmed wallet balance in XCH"),
    ("chia_wallet_pending_balance_mojos", "gauge", "Unconfirmed/pending wallet balance in mojos"),
    ("chia_harvester_plot_count", "gauge", "Total number of plots in the harvester"),
    ("chia_harvester_plot_size_bytes", "gauge", "Total disk size of all plots"),
    ("chia_harvester_plots_no_key", "gauge", "Plots without matching key — won't earn"),
    ("chia_harvester_plots_failed", "gauge", "Plots that failed to open"),
    ("chia_farmer_pool_count", "gauge", "Number of pools the farmer is connected to"),
    ("chia_farmer_pool_points", "gauge", "Total points accumulated across pools"),
    ("chia_farmer_pool_difficulty", "gauge", "Current pool difficulty"),
    ("chia_farmer_eligible_plots_avg", "gauge", "Average eligible plots per signage point (last 20)"),
]


def render():
    d = fetch()
    lines = []
    for name, mtype, helptxt in METRIC_DEFS:
        lines.append(f"# HELP {name} {helptxt}")
        lines.append(f"# TYPE {name} {mtype}")

    lines += [
        f"chia_full_node_up {d['full_node_up']}",
        f"chia_wallet_up {d['wallet_up']}",
        f"chia_harvester_up {d['harvester_up']}",
        f"chia_farmer_up {d['farmer_up']}",
    ]

    if d["full_node_up"]:
        lines += [
            f"chia_full_node_synced {d.get('fn_synced',0)}",
            f"chia_full_node_sync_mode {d.get('fn_sync_mode',0)}",
            f"chia_full_node_progress_height {d.get('fn_progress_height',0)}",
            f"chia_full_node_tip_height {d.get('fn_tip_height',0)}",
            f"chia_full_node_peak_height {d.get('fn_peak_height',0)}",
            f"chia_full_node_peer_count {d.get('fn_peer_count',0)}",
            f"chia_full_node_netspace_bytes {d.get('fn_netspace_bytes',0)}",
            f"chia_full_node_difficulty {d.get('fn_difficulty',0)}",
            f"chia_full_node_mempool_size {d.get('fn_mempool_size',0)}",
        ]

    if d["wallet_up"]:
        lines += [
            f"chia_wallet_synced {d.get('w_synced',0)}",
            f"chia_wallet_syncing {d.get('w_syncing',0)}",
            f"chia_wallet_count {d.get('w_wallets_count',0)}",
            f"chia_wallet_balance_mojos {d.get('w_balance_mojos',0)}",
            f"chia_wallet_balance_xch {d.get('w_balance_mojos',0)/MOJOS_PER_XCH:.12f}",
            f"chia_wallet_pending_balance_mojos {d.get('w_pending_balance_mojos',0)}",
        ]

    if d["harvester_up"]:
        lines += [
            f"chia_harvester_plot_count {d.get('h_plot_count',0)}",
            f"chia_harvester_plot_size_bytes {d.get('h_plot_size_bytes',0)}",
            f"chia_harvester_plots_no_key {d.get('h_no_key_plot_count',0)}",
            f"chia_harvester_plots_failed {d.get('h_failed_to_open_plot_count',0)}",
        ]

    if d["farmer_up"]:
        lines += [
            f"chia_farmer_pool_count {d.get('f_pool_count',0)}",
            f"chia_farmer_pool_points {d.get('f_pool_points',0)}",
            f"chia_farmer_pool_difficulty {d.get('f_pool_difficulty',0)}",
            f"chia_farmer_eligible_plots_avg {d.get('f_eligible_plots_avg',0):.2f}",
        ]

    lines.append("")
    return "\n".join(lines)


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def do_GET(self):
        if self.path == "/metrics":
            body = render().encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; version=0.0.4; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        self.send_response(404)
        self.end_headers()


class ThreadingServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def main():
    print(f"Chia Farming Node Exporter — http://localhost:{LISTEN_PORT}/metrics")
    try:
        with ThreadingServer((LISTEN_HOST, LISTEN_PORT), Handler) as httpd:
            httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    except OSError as e:
        print(f"Error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
