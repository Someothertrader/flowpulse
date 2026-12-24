"""Alpaca Markets free-tier client for batch US stocks/ETFs + 15m delayed OPRA options trade prints.

Reads keys strictly from server-side environment (.env).
Never exposes secrets to the browser.
"""

import datetime
import json
import re
import urllib.parse
import urllib.request

from config import ALPACA_API_KEY, ALPACA_SECRET_KEY

DATA_BASE = "https://data.alpaca.markets"
USER_AGENT = "FlowPulse/1.0"

# OPRA single-letter exchange codes (human readable)
OPRA_EXCHANGES = {
    "A": "AMEX", "B": "BOX", "C": "CBOE", "D": "EDGX", "E": "C2",
    "H": "GEM", "I": "ISE", "J": "MERX", "M": "MIAX", "N": "ARCA",
    "O": "OPRA", "P": "PEARL", "Q": "NSDQ", "S": "EMLD", "T": "BX",
    "W": "CBOE2", "X": "PHLX", "Z": "BATS",
}


def is_configured():
    return bool(ALPACA_API_KEY and ALPACA_SECRET_KEY)


def _alpaca_get(path, params=None, timeout=15):
    qs = f"?{urllib.parse.urlencode(params, doseq=True)}" if params else ""
    url = f"{DATA_BASE}{path}{qs}"
    req = urllib.request.Request(
        url,
        headers={
            "APCA-API-KEY-ID": ALPACA_API_KEY,
            "APCA-API-SECRET-KEY": ALPACA_SECRET_KEY,
            "Accept": "application/json",
            "User-Agent": USER_AGENT,
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_batch_daily_bars(symbols, days=400):
    """Fetch daily OHLCV bars for 100+ US stocks/ETFs in batched calls (feed=iex)."""
    if not is_configured() or not symbols:
        return {}
    start_dt = (datetime.date.today() - datetime.timedelta(days=days)).isoformat()
    out = {}
    chunk_size = 40
    for i in range(0, len(symbols), chunk_size):
        chunk = symbols[i : i + chunk_size]
        page_token = None
        for _ in range(10):
            params = {
                "symbols": ",".join(chunk),
                "timeframe": "1Day",
                "start": start_dt,
                "adjustment": "split",
                "feed": "iex",
                "limit": 10000,
            }
            if page_token:
                params["page_token"] = page_token
            data = _alpaca_get("/v2/stocks/bars", params=params)
            bars_by_sym = data.get("bars") or {}
            for sym, rows in bars_by_sym.items():
                dest = out.setdefault(sym.upper(), [])
                for b in rows:
                    dest.append({
                        "dt": (b.get("t") or "")[:10],
                        "open": float(b.get("o") or 0),
                        "high": float(b.get("h") or 0),
                        "low": float(b.get("l") or 0),
                        "close": float(b.get("c") or 0),
                        "volume": float(b.get("v") or 0),
                    })
            page_token = data.get("next_page_token")
            if not page_token:
                break
    return out


_OCC_RE = re.compile(r"^([A-Z]{1,6})(\d{2})(\d{2})(\d{2})([CP])(\d{8})$")


def parse_occ_symbol(occ):
    m = _OCC_RE.match((occ or "").strip().upper())
    if not m:
        return None
    root, yy, mm, dd, cp, strike_raw = m.groups()
    return {
        "underlying": root,
        "expiry": f"20{yy}-{mm}-{dd}",
        "opt_type": "CALL" if cp == "C" else "PUT",
        "strike": round(int(strike_raw) / 1000.0, 2),
    }


def _parse_utc_ts(iso_ts):
    if not iso_ts:
        return None
    try:
        clean = iso_ts.replace("Z", "+00:00")
        if "." in clean:
            head, tail = clean.split(".", 1)
            tz_idx = tail.find("+") if "+" in tail else tail.find("-")
            if tz_idx >= 0:
                clean = f"{head}.{tail[:tz_idx][:6]}{tail[tz_idx:]}"
        return datetime.datetime.fromisoformat(clean)
    except Exception:
        return None


def _to_et_str(iso_ts):
    """Convert UTC RFC3339 timestamp to EST (-05:00) purchase date/time string."""
    dt_utc = _parse_utc_ts(iso_ts)
    if not dt_utc:
        return (iso_ts[:16].replace("T", " ") + " UTC") if iso_ts else ""
    dt_et = dt_utc - datetime.timedelta(hours=5)
    return dt_et.strftime("%Y-%m-%d %H:%M ET")


def _cluster_opra_prints(tlist, min_cluster_prem=100_000, window_secs=2.0):
    """Cluster same-contract OPRA prints firing within <=2s into SWEEP, SPLIT, or BLOCK.

    - SWEEP: >=2 legs across >=2 distinct OPRA exchanges within 2s (classic institutional sweep)
    - SPLIT: >=2 legs on 1 exchange within 2s (split fill)
    - BLOCK: 1 standalone print >= min_cluster_prem
    """
    enriched = []
    for tr in tlist or []:
        dt = _parse_utc_ts(tr.get("t"))
        px = float(tr.get("p") or 0)
        sz = int(tr.get("s") or 0)
        if not dt or px <= 0 or sz <= 0:
            continue
        exch_code = (tr.get("x") or "").upper()
        exch = OPRA_EXCHANGES.get(exch_code, exch_code or "OPRA")
        enriched.append((dt.timestamp(), px, sz, exch, tr.get("t")))
    if not enriched:
        return []
    enriched.sort(key=lambda x: x[0])

    clusters = []
    cur = [enriched[0]]
    for item in enriched[1:]:
        if (item[0] - cur[-1][0]) <= window_secs and (item[0] - cur[0][0]) <= 3.0:
            cur.append(item)
        else:
            clusters.append(cur)
            cur = [item]
    clusters.append(cur)

    out = []
    for grp in clusters:
        tot_sz = sum(x[2] for x in grp)
        tot_prem = sum(x[1] * x[2] * 100.0 for x in grp)
        if tot_prem < min_cluster_prem:
            continue
        vwap = (tot_prem / (tot_sz * 100.0)) if tot_sz > 0 else grp[0][1]
        exchs = sorted({x[3] for x in grp})
        legs = len(grp)
        if legs >= 2 and len(exchs) >= 2:
            order_type = "SWEEP"
            note = f"SWEEP · {len(exchs)} exch · {legs} legs"
        elif legs >= 2:
            order_type = "SPLIT"
            note = f"SPLIT · {exchs[0]} · {legs} legs"
        else:
            order_type = "BLOCK"
            note = f"BLOCK · {exchs[0]}"
        out.append({
            "prem": tot_prem,
            "px": vwap,
            "sz": tot_sz,
            "t": grp[-1][4],
            "order_type": order_type,
            "exch_count": len(exchs),
            "leg_count": legs,
            "side_note": note,
        })
    out.sort(key=lambda x: -x["prem"])
    return out


def fetch_full_chain_etf_summary(etfs, spot_map=None):
    """Unbiased full-chain daily Call vs Put summary across ALL ATM±15%, 0–60 DTE contracts.

    Avoids sampling bias from summing only the top 3-4 whale prints per ETF.
    Computes both:
      - Contract Volume C/P ratio (unskewed by ITM option prices)
      - Dollar Premium C/P ratio (sum of dailyBar volume * vwap * 100)
    """
    if not is_configured() or not etfs:
        return []
    spot_map = spot_map or {}
    today_iso = datetime.date.today().isoformat()
    exp_max_iso = (datetime.date.today() + datetime.timedelta(days=60)).isoformat()
    results = []
    for sym in etfs:
        spot = float(spot_map.get(sym) or 0)
        sides = {}
        for t in ("call", "put"):
            page_token = None
            tot_vol = 0
            tot_prem = 0.0
            n_con = 0
            for _ in range(5):
                params = {
                    "feed": "indicative",
                    "type": t,
                    "expiration_date_gte": today_iso,
                    "expiration_date_lte": exp_max_iso,
                    "limit": 1000,
                }
                if spot > 0:
                    params["strike_price_gte"] = round(spot * 0.85, 2)
                    params["strike_price_lte"] = round(spot * 1.15, 2)
                if page_token:
                    params["page_token"] = page_token
                try:
                    snap = _alpaca_get(
                        f"/v1beta1/options/snapshots/{urllib.parse.quote(sym)}",
                        params=params,
                        timeout=12,
                    )
                except Exception:
                    break
                for info in (snap.get("snapshots") or {}).values():
                    n_con += 1
                    db = info.get("dailyBar") or {}
                    vol = int(db.get("v") or 0)
                    vw = float(db.get("vw") or db.get("c") or (info.get("latestTrade") or {}).get("p") or 0)
                    tot_vol += vol
                    tot_prem += vol * vw * 100.0
                page_token = snap.get("next_page_token")
                if not page_token:
                    break
            sides[t] = (n_con, tot_vol, tot_prem)

        c_n, c_vol, c_prem = sides["call"]
        p_n, p_vol, p_prem = sides["put"]
        tot_prem = c_prem + p_prem
        tot_vol = c_vol + p_vol
        results.append({
            "symbol": sym.upper(),
            "mode": "full_chain",
            "contracts_scanned": c_n + p_n,
            "call_vol": c_vol,
            "put_vol": p_vol,
            "vol_call_pct": round((c_vol / tot_vol) * 100.0) if tot_vol > 0 else 50,
            "vol_cp_ratio": round(c_vol / max(1, p_vol), 2) if p_vol > 0 else (9.9 if c_vol > 0 else 0.0),
            "call_prem": round(c_prem, 0),
            "put_prem": round(p_prem, 0),
            "total_prem": round(tot_prem, 0),
            "call_pct": round((c_prem / tot_prem) * 100.0) if tot_prem > 0 else 50,
            "cp_ratio": round(c_prem / max(1.0, p_prem), 2) if p_prem > 0 else (9.9 if c_prem > 0 else 0.0),
            "print_count": c_n + p_n,
            "spot": round(spot, 2),
            "updated_at": datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC"),
        })
    return results


def fetch_unusual_options_flow(underlyings, spot_map=None, min_print_premium=100_000, major_etfs=None):
    """Scan REAL individual historical OPRA trade prints (>15 min old) for big blocks.

    Uses /v1beta1/options/trades so every row is an ACTUAL single trade print with:
      - exact purchase date & timestamp (ET)
      - exact contract size & fill price
      - exact exchange code (CBOE, ISE, PHLX, etc.)
    Always scans major_etfs (SPY, QQQ, IWM, SMH, CIBR) first with extra contracts per ETF.
    """
    if not is_configured() or not underlyings:
        return []
    spot_map = spot_map or {}
    major_set = set(s.upper() for s in (major_etfs or ["SPY", "QQQ", "IWM", "SMH", "CIBR"]))
    # Guarantee major ETFs come first
    ordered = [s for s in underlyings if s.upper() in major_set] + [s for s in underlyings if s.upper() not in major_set]
    end_dt = datetime.datetime.utcnow() - datetime.timedelta(minutes=16)
    # Look back 5 calendar days so weekends still show Friday's real prints
    start_dt = end_dt - datetime.timedelta(days=5)
    start_iso = start_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    end_iso = end_dt.strftime("%Y-%m-%dT%H:%M:%SZ")

    today_iso = datetime.date.today().isoformat()
    exp_max_iso = (datetime.date.today() + datetime.timedelta(days=60)).isoformat()

    flagged = []
    for sym in ordered[:32]:
        is_major = sym.upper() in major_set
        spot = float(spot_map.get(sym) or 0)
        try:
            # Query CALLS and PUTS separately with ATM±15% + 0–60 DTE so alphabetical OCC order
            # (C before P, and deep ITM strikes first) never starves active ATM/OTM Puts!
            calls_c = []
            puts_c = []
            for opt_type_param, target_list in (("call", calls_c), ("put", puts_c)):
                try:
                    snap_params = {
                        "feed": "indicative",
                        "type": opt_type_param,
                        "expiration_date_gte": today_iso,
                        "expiration_date_lte": exp_max_iso,
                        "limit": 1000,
                    }
                    if spot > 0:
                        snap_params["strike_price_gte"] = round(spot * 0.85, 2)
                        snap_params["strike_price_lte"] = round(spot * 1.15, 2)
                    snap = _alpaca_get(
                        f"/v1beta1/options/snapshots/{urllib.parse.quote(sym)}",
                        params=snap_params,
                        timeout=12,
                    )
                    contracts = snap.get("snapshots") or {}
                    for occ, info in contracts.items():
                        parsed = parse_occ_symbol(occ)
                        if not parsed:
                            continue
                        lt = info.get("latestTrade") or {}
                        px = float(lt.get("p") or 0)
                        db = info.get("dailyBar") or {}
                        vol = int(db.get("v") or 0)
                        est_day_prem = px * vol * 100.0
                        if est_day_prem >= min_print_premium and vol >= 10:
                            target_list.append((est_day_prem, occ, parsed, vol))
                except Exception:
                    continue
            calls_c.sort(key=lambda x: -x[0])
            puts_c.sort(key=lambda x: -x[0])
            per_side_contracts = 4 if is_major else 3
            side_batches = [
                ("call", calls_c[:per_side_contracts]),
                ("put", puts_c[:per_side_contracts]),
            ]

            for _, picked in side_batches:
                top_occs = [c[1] for c in picked]
                vol_map = {c[1]: c[3] for c in picked}
                parsed_map = {c[1]: c[2] for c in picked}
                if not top_occs:
                    continue

                # Fetch CALL trades and PUT trades separately so busy Calls never crowd out Puts!
                # For major ETFs (SPY/QQQ/IWM/SMH/CIBR), fetch per contract so 1 busy 0DTE strike
                # never eats the limit=1000 budget and hides $9M blocks on another strike.
                by_occ = {}
                if is_major:
                    for occ_one in top_occs:
                        try:
                            td = _alpaca_get(
                                "/v1beta1/options/trades",
                                params={
                                    "symbols": occ_one,
                                    "start": start_iso,
                                    "end": end_iso,
                                    "limit": 1000,
                                    "sort": "desc",
                                },
                                timeout=10,
                            )
                            for k, v in (td.get("trades") or {}).items():
                                by_occ[k] = v
                        except Exception:
                            continue
                else:
                    trades_data = _alpaca_get(
                        "/v1beta1/options/trades",
                        params={
                            "symbols": ",".join(top_occs),
                            "start": start_iso,
                            "end": end_iso,
                            "limit": 1000,
                            "sort": "desc",
                        },
                        timeout=12,
                    )
                    by_occ = trades_data.get("trades") or {}

                # Use Sweep / Split / Block clustering on real OPRA fills!
                # Smaller floor for lower-volume ETFs like CIBR ($25K) so they still register.
                eff_floor = 25_000 if sym.upper() == "CIBR" else min_print_premium
                for occ, tlist in by_occ.items():
                    parsed = parsed_map.get(occ) or parse_occ_symbol(occ)
                    if not parsed or not tlist:
                        continue
                    clustered = _cluster_opra_prints(tlist, min_cluster_prem=eff_floor, window_secs=2.0)
                    for cl in clustered[: (4 if is_major else 3)]:
                        otm_pct = 0.0
                        if spot > 0:
                            otm_pct = (
                                ((parsed["strike"] / spot - 1.0) * 100.0)
                                if parsed["opt_type"] == "CALL"
                                else ((1.0 - parsed["strike"] / spot) * 100.0)
                            )
                        prem = cl["prem"]
                        px = cl["px"]
                        sz = cl["sz"]
                        flagged.append({
                            "symbol": sym,
                            "contract": occ,
                            "opt_type": parsed["opt_type"],
                            "strike": parsed["strike"],
                            "expiry": parsed["expiry"],
                            "price": round(px, 2),
                            "volume": sz,
                            "open_interest": vol_map.get(occ, sz),
                            "vol_oi": round((sz / max(1, vol_map.get(occ, sz))) * 100.0, 1),
                            "premium": round(prem, 0),
                            "spot_price": round(spot, 2),
                            "otm_pct": round(otm_pct, 1),
                            "sentiment": "Bullish" if parsed["opt_type"] == "CALL" else "Bearish",
                            "side_note": cl["side_note"],
                            "is_whale": prem >= 1_000_000,
                            "seen_at": _to_et_str(cl["t"]),
                            "source": "live",
                        })
        except Exception:
            continue

    flagged.sort(key=lambda x: -x["premium"])
    # Keep up to 200 rows so Sweeps, Splits & Blocks across ETFs + Stocks all stay rich!
    return flagged[:200]
