# Chia Farming Monitor

[🇩🇪 Deutsch](README.md) · **🇬🇧 English**

Prometheus exporter + Grafana dashboard for a [Chia](https://www.chia.net) farming node on Windows. Scrapes the local Chia RPC endpoints (full_node, wallet, harvester, farmer) via mTLS and surfaces plot count, wallet balance, sync status, pool points + XCH token price.

## Components

```
Chia GUI App
├── Full Node (port 8555 RPC, mTLS) ──┐
├── Wallet    (port 9256 RPC, mTLS)   │
├── Harvester (port 8560 RPC, mTLS)   ├──► chia-exporter.py (:9662) ─┐
└── Farmer    (port 8559 RPC, mTLS)   │                              ├──► Prometheus ──► Grafana
                                                                      │
CoinGecko ─► chia-price-exporter.py (:9663) ────────────────────────┘
```

| Service              | Port | Source                                              |
| -------------------- | ---- | --------------------------------------------------- |
| Chia Node Exporter   | 9662 | this repo (`exporters/chia-exporter.py`)            |
| Chia Price Exporter  | 9663 | this repo (`exporters/chia-price-exporter.py`)      |

## What the dashboard shows

- 🟢 **Status banner** — all 4 subsystems up
- 🌾 **Plots** + **plot storage** + pool connection + theoretical daily win chance
- 💰 **Wallet XCH** + USD/EUR equivalent + pending balance
- 🔄 **Sync progress** (initial sync takes 4-12h)
- 📊 Block height (local vs network), peers, netspace, difficulty
- 📈 **Time series** — plot growth, wallet, sync, XCH price

## Installation

### Prerequisites
- Windows 10/11, Python 3.10+
- Chia GUI installed + wallet created
- Existing Prometheus + Grafana setup

### Setup

```powershell
git clone https://github.com/<USER>/chia-farming-monitor.git
cd chia-farming-monitor
.\scripts\start-chia.bat
```

Test:
```powershell
curl http://localhost:9662/metrics    # node data
curl http://localhost:9663/metrics    # token prices
```

### Prometheus

Append `prometheus/scrape-snippet.yml` to your existing `prometheus.yml` under `scrape_configs:`.

```powershell
curl -X POST http://localhost:9090/-/reload
```

### Grafana

1. Grafana → ➕ → Import → Upload JSON → `grafana/dashboard.json`
2. Pick the Prometheus datasource → Import
3. URL: http://localhost:3000/d/chia-monitor

## Metrics

| Metric | Description |
|---|---|
| `chia_full_node_up` / `_wallet_up` / `_harvester_up` / `_farmer_up` | Subsystem reachability |
| `chia_full_node_synced` | 1 = full sync |
| `chia_full_node_progress_height` / `_tip_height` / `_peak_height` | Sync position |
| `chia_full_node_peer_count` | Connected peers |
| `chia_full_node_netspace_bytes` | Network total netspace |
| `chia_full_node_difficulty` | Current difficulty |
| `chia_full_node_mempool_size` | Pending tx count |
| `chia_wallet_synced` / `_syncing` | Wallet sync state |
| `chia_wallet_balance_mojos` / `_balance_xch` | Confirmed balance |
| `chia_wallet_pending_balance_mojos` | Unconfirmed balance |
| `chia_harvester_plot_count` | Plot count |
| `chia_harvester_plot_size_bytes` | Total plot storage |
| `chia_harvester_plots_no_key` / `_plots_failed` | Problematic plots |
| `chia_farmer_pool_count` / `_pool_points` / `_pool_difficulty` | Pool stats |
| `chia_farmer_eligible_plots_avg` | Avg eligible plots per signage point |
| `xch_token_price_usd` / `_eur` | XCH spot price |
| `xch_token_price_24h_change_percent` | 24h change |

## Chia RPC mTLS

Chia's RPC requires mutual TLS — client cert + key from the user. The exporter uses the default paths under:

```
%USERPROFILE%\.chia\mainnet\config\ssl\
├── full_node\private_full_node.{crt,key}
├── wallet\private_wallet.{crt,key}
├── harvester\private_harvester.{crt,key}
└── farmer\private_farmer.{crt,key}
```

Adjust `CHIA_SSL_DIR` in `chia-exporter.py` if your Chia profile lives elsewhere.

## Economics (reality check, May 2026)

At current XCH price (~$2-3) and netspace size, earnings are small:
- 1 TB plots ≈ 0.05-0.10 XCH/month ≈ **$0.10-0.30/month**
- 11 TB plots ≈ ~$1-3/month gross, often loss after German electricity
- Makes more sense as a learning project or airdrop hopium

## License

MIT — see `LICENSE`.

## Credits

- [Chia Network](https://www.chia.net)
- [CoinGecko API](https://www.coingecko.com/api)
- [Prometheus](https://prometheus.io) + [Grafana](https://grafana.com)
