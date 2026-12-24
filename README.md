# FlowPulse — Market Flow, Breadth & Regime Terminal

A sleek, monochrome (black & white) daily market-scouting and flow web app (PWA-ready for mobile) built with zero external Python dependencies.

## Features (7 Tabs)
1. **Pulse** — Live index ribbon (`SPY`, `QQQ`, `IWM`, `IXIC · ONEQ`, `EWY`), **S&P 500 (`503` stocks)** Market Breadth (`>50 EMA`, `>200 EMA`, New Highs/Lows, Adv/Dec, From Open, On Volume, 4% Movers), Equal-Weight checks (`RSP`, `QQQE`), and Theme Rotation (`1D / 1W / 1M / YTD`, `Gainers ↓ / Losers ↑`).
2. **Flows** — **13 Sector ETFs** and **18 Thematic ETFs** ranked by **`% Change`** (`1D / 1W / 1M / YTD`, ascending/descending) with verified top US-listed holdings underneath.
3. **Themes** — Hottest Themes spotlight ranking top leadership groups with up to 5 liquid single-stock holdings highlighted per theme.
4. **Options** — Bullflow / Unusual Whales–style terminal backed by Alpaca OPRA (`>15m` delayed):
   - **Full-Chain Major ETF Strip** (`SPY`, `QQQ`, `IWM`, `SMH`, `CIBR`, `ATM ±15%`, `0–60 DTE`) showing both **Contract Vol C/P** and **Dollar `$` C/P**
   - **Intraday Net Flow Curve** (auto-logged every 15 minutes in SQLite)
   - **`Flow Tape`** (`SWEEP` / `SPLIT` / `BLOCK` clustering), **`Hot Contracts`** (repeat hits), and **`Ticker Pulse`**
   - DTE (`0–7d` / `8–45d` / `46d+`), `Sweeps`, `OTM`, `Calls`/`Puts`, `\$500K+`, and `\$1M+ Whale` filters + 3-state sortable `Purchased (ET)` & `Flow $` + `Copy OCC / Verify ↗`
5. **Catalysts** — *Catalysts for the Week Ahead*: high-impact red-folder macro (`USD`, `BOJ`, major central banks via ForexFactory), notable earnings (`BMO`/`AMC`), and corporate stock / Fed bond buybacks.
6. **Regime** — Auto `Hawkish / Neutral / Dovish` stance, **US BLS** CPI/Core CPI `1–10` heat score, live normalized **Polymarket + Kalshi** FOMC odds, macro metrics (`DXY`, `HYG`, `TLT`, `US10Y`, `VIX`, `VIX3M`), and commodities/crypto (`BTC`, `ETH`, `ZEC`, `GOLD`, `SILVER`, `USOIL`, `NQ=F`).
7. **FTD** — William O'Neil **`ONEQ`** (`^IXIC` 1:1 proxy) Follow-Through Day checklist (green when confirmed) with embedded black-and-white TradingView chart.

## Quick Start (Local)

```bash
cp .env.example .env
# Add your free ALPACA_API_KEY and ALPACA_SECRET_KEY in .env
python3 server.py
```

Open **`http://127.0.0.1:8090`**. FlowPulse auto-refreshes every **15 minutes**.

> **Note:** GitHub hosts the source code (anyone with the link can browse or clone it). To run FlowPulse as a live 24/7 website, deploy it to a cloud host such as a Google Cloud Always Free `e2-micro` VM (`deploy/setup_gcp_vm.sh`), Railway, or Render. Set `FLOWPULSE_PASSWORD` in `.env` whenever exposing it publicly.

## Security
- Never commit `.env`, `flowpulse.db*`, or backup `.zip` files (all excluded via `.gitignore`).
- API keys are loaded strictly server-side from environment variables and are never sent to the browser.
