# Chia Farming Monitor

**🇩🇪 Deutsch** · [🇬🇧 English](README.en.md)

Prometheus-Exporter + Grafana-Dashboard für eine [Chia](https://www.chia.net) Farming-Node auf Windows. Scraped die lokalen Chia-RPC-Endpoints (full_node, wallet, harvester, farmer) via mTLS und zeigt Plot-Anzahl, Wallet-Balance, Sync-Status, Pool-Punkte + XCH-Token-Preis.

## Komponenten

```
Chia GUI App
├── Full Node (Port 8555 RPC, mTLS) ──┐
├── Wallet    (Port 9256 RPC, mTLS)   │
├── Harvester (Port 8560 RPC, mTLS)   ├──► chia-exporter.py (:9662) ─┐
└── Farmer    (Port 8559 RPC, mTLS)   │                              ├──► Prometheus ──► Grafana
                                                                      │
CoinGecko ─► chia-price-exporter.py (:9663) ────────────────────────┘
```

| Service              | Port | Quelle                                              |
| -------------------- | ---- | --------------------------------------------------- |
| Chia Node Exporter   | 9662 | dieses Repo (`exporters/chia-exporter.py`)          |
| Chia Price Exporter  | 9663 | dieses Repo (`exporters/chia-price-exporter.py`)    |

## Was im Dashboard zu sehen ist

- 🟢 **Status-Banner** — alle 4 Subsysteme up
- 🌾 **Plots** + **Plot-Storage** + Pool-Anbindung + Win-Chance/Tag
- 💰 **Wallet XCH** + Wert in USD/EUR + Pending Balance
- 🔄 **Sync-Fortschritt** (Initial-Sync 4-12h)
- 📊 Block-Höhe (lokal vs Netz), Peers, Netspace, Difficulty
- 📈 **Verläufe** — Plots-Wachstum, Wallet, Sync, XCH-Preis

## Installation

### Voraussetzungen
- Windows 10/11, Python 3.10+
- Chia GUI installiert + Wallet erstellt
- Bestehende Prometheus + Grafana Installation

### Setup

```powershell
git clone https://github.com/<USER>/chia-farming-monitor.git
cd chia-farming-monitor
.\scripts\start-chia.bat
```

Test:
```powershell
curl http://localhost:9662/metrics    # Node-Daten
curl http://localhost:9663/metrics    # Token-Preise
```

### Prometheus

`prometheus/scrape-snippet.yml` an `scrape_configs:` in deiner bestehenden `prometheus.yml` anhängen:

```powershell
curl -X POST http://localhost:9090/-/reload
```

### Grafana

1. Grafana → ➕ → Import → Upload JSON → `grafana/dashboard.json`
2. Prometheus-Datasource auswählen → Import
3. URL: http://localhost:3000/d/chia-monitor

## Metriken-Namespace

| Metric | Beschreibung |
|---|---|
| `chia_full_node_up` / `_wallet_up` / `_harvester_up` / `_farmer_up` | Subsystem-Erreichbarkeit |
| `chia_full_node_synced` | 1 = full sync |
| `chia_full_node_progress_height` / `_tip_height` / `_peak_height` | Sync-Position |
| `chia_full_node_peer_count` | Verbundene Peers |
| `chia_full_node_netspace_bytes` | Netzwerk-Gesamt-Netspace |
| `chia_full_node_difficulty` | Aktuelle Schwierigkeit |
| `chia_full_node_mempool_size` | Pending Transaktionen |
| `chia_wallet_synced` / `_syncing` | Wallet-Sync-Status |
| `chia_wallet_balance_mojos` / `_balance_xch` | Confirmed Balance |
| `chia_wallet_pending_balance_mojos` | Unconfirmed Balance |
| `chia_harvester_plot_count` | Plot-Anzahl |
| `chia_harvester_plot_size_bytes` | Total Plot-Speicher |
| `chia_harvester_plots_no_key` / `_plots_failed` | Problem-Plots |
| `chia_farmer_pool_count` / `_pool_points` / `_pool_difficulty` | Pool-Stats |
| `chia_farmer_eligible_plots_avg` | Ø eligible plots pro signage point |
| `xch_token_price_usd` / `_eur` | XCH-Spot-Preis |
| `xch_token_price_24h_change_percent` | 24h-Change |

## Chia RPC mTLS

Chia's RPC erfordert mutual TLS — Client-Cert + -Key vom User. Der Exporter nutzt die Standard-Pfade unter:

```
%USERPROFILE%\.chia\mainnet\config\ssl\
├── full_node\private_full_node.{crt,key}
├── wallet\private_wallet.{crt,key}
├── harvester\private_harvester.{crt,key}
└── farmer\private_farmer.{crt,key}
```

Wenn dein Chia-Profil woanders ist, passe `CHIA_SSL_DIR` in `chia-exporter.py` an.

## Wirtschaftlichkeit (Realismus, Stand Mai 2026)

Bei aktuellem XCH-Preis (~$2-3) und Netspace-Größe sind die Earnings sehr klein:
- 1 TB Plots ≈ 0.05-0.10 XCH/Monat ≈ **$0.10-0.30/Monat**
- 11 TB Plots ≈ ~$1-3/Monat brutto, abzüglich Strom oft Verlust in DE
- Sinn macht es eher als Lern-Projekt oder Airdrop-Hoffnung

## Lizenz

MIT — siehe `LICENSE`.

## Credits

- [Chia Network](https://www.chia.net)
- [CoinGecko API](https://www.coingecko.com/api)
- [Prometheus](https://prometheus.io) + [Grafana](https://grafana.com)
