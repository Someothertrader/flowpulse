"""Market data engine for FlowPulse (zero external dependencies).

Computes:
  - EMAs (8, 21, 50, 200) & Weinstein Stage 1–4 classification
  - DailyStats HUD: ADR%, %Chg, Range, ATR(14), rVol(20), RSI(14), RSI(200), Sector%
  - Sector & Thematic ETF returns + Dollar-Volume Money Flow Proxies across 1D / 1W / 1M / YTD
  - Market Breadth (NH/NL, Adv/Dec, Stage 1–4, >50 EMA, >200 EMA)
  - Momentum Breadth (Up/Down from Open, Up/Down on Volume, Up/Down 4%)
  - Hottest Themes ranking + peer-group leader heat
  - William O'Neil ^IXIC Follow-Through Day (FTD) engine (with Day 1 undercut rule & distribution days)
  - Inflation Heat (1–10) & Hawkish/Neutral/Dovish Macro Regime
  - Live Fed Rate Odds from Polymarket Gamma API & Kalshi public API v2
"""

import concurrent.futures
import datetime
import json
import math
import random
import time
import urllib.parse
import urllib.request

from config import (
    BREADTH_ETFS,
    COMMODITIES_UNIVERSE,
    FTD_UNIVERSE,
    INDEX_UNIVERSE,
    MAJOR_OPT_ETFS,
    METRICS_UNIVERSE,
    OPTIONS_SCAN_SYMBOLS,
    SECTOR_ETFS,
    SP500_SYMBOLS,
    STOCK_UNIVERSE,
    THEMATIC_ETFS,
    all_symbols,
    meta_map,
    tv_symbol_map,
    us_equity_etf_symbols,
)
import alpaca_client
import db

USER_AGENT = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"


# ---------------------------------------------------------------------------
# Technical Indicators
# ---------------------------------------------------------------------------

def ema_series(values, period):
    if not values:
        return []
    k = 2.0 / (period + 1.0)
    out = [values[0]]
    for v in values[1:]:
        out.append(v * k + out[-1] * (1.0 - k))
    return out


def last_ema(values, period):
    if len(values) < max(2, min(period, 5)):
        return None
    return round(ema_series(values, period)[-1], 4)


def rsi_last(closes, period=14):
    if len(closes) < period + 1:
        return None
    gains = []
    losses = []
    for i in range(1, len(closes)):
        diff = closes[i] - closes[i - 1]
        gains.append(max(diff, 0.0))
        losses.append(max(-diff, 0.0))
    avg_g = sum(gains[:period]) / period
    avg_l = sum(losses[:period]) / period
    for i in range(period, len(gains)):
        avg_g = (avg_g * (period - 1) + gains[i]) / period
        avg_l = (avg_l * (period - 1) + losses[i]) / period
    if avg_l == 0:
        return 100.0
    rs = avg_g / avg_l
    return round(100.0 - (100.0 / (1.0 + rs)), 2)


def atr_last(bars, period=14):
    if len(bars) < period + 1:
        return None
    trs = []
    for i in range(1, len(bars)):
        h, l, pc = bars[i]["high"], bars[i]["low"], bars[i - 1]["close"]
        trs.append(max(h - l, abs(h - pc), abs(l - pc)))
    if len(trs) < period:
        return None
    atr = sum(trs[:period]) / period
    for tr in trs[period:]:
        atr = (atr * (period - 1) + tr) / period
    return round(atr, 2)


def adr_pct_last(bars, period=20):
    window = bars[-period:]
    if not window:
        return None
    ratios = []
    for b in window:
        if b["low"] > 0:
            ratios.append((b["high"] / b["low"] - 1.0) * 100.0)
    return round(sum(ratios) / len(ratios), 2) if ratios else None


def pct_change(bars, lookback):
    if len(bars) < lookback + 1:
        return None
    prev = bars[-lookback - 1]["close"]
    curr = bars[-1]["close"]
    if not prev:
        return None
    return round((curr / prev - 1.0) * 100.0, 2)


def ytd_pct_change(bars):
    if len(bars) < 2:
        return None
    last_year = bars[-1]["dt"][:4]
    prev_year_bars = [b for b in bars if b["dt"][:4] < last_year]
    base = prev_year_bars[-1]["close"] if prev_year_bars else bars[0]["close"]
    if not base:
        return None
    return round((bars[-1]["close"] / base - 1.0) * 100.0, 2)


def money_flow_proxy_m(bars, window):
    """Dollar-volume money flow proxy in $M using Close Location Value (CLV).

    True ETF share creation/redemption net flows are published T+1 by issuers.
    """
    if not bars:
        return 0.0
    sub = bars[-window:] if window else bars
    total = 0.0
    for b in sub:
        hl = b["high"] - b["low"]
        clv = ((b["close"] - b["low"]) - (b["high"] - b["close"])) / hl if hl > 0 else 0.0
        total += clv * b["close"] * b["volume"]
    return round(total / 1_000_000.0, 1)


def ytd_bars(bars):
    if not bars:
        return []
    last_year = bars[-1]["dt"][:4]
    return [b for b in bars if b["dt"][:4] == last_year]


def classify_stage(closes, ema8, ema21, ema50, ema200):
    """Weinstein Stage 1–4 classifier aligned with Felipe's EMA rules."""
    if not closes or ema50 is None:
        return 1
    price = closes[-1]
    e200 = ema200 if ema200 is not None else ema50
    e50_series = ema_series(closes, 50)
    slope_50 = (e50_series[-1] / e50_series[max(0, len(e50_series) - 11)] - 1.0) * 100.0 if len(e50_series) > 10 else 0.0

    # Stage 2: Advancing — above 50 & 200 EMA, rising or constructive short-term MAs
    if price > ema50 and price >= e200 and slope_50 >= -0.6:
        return 2
    # Stage 4: Declining — clearly below 50 & 200 EMA with falling 50
    if price < ema50 and price < e200 and slope_50 <= -0.5:
        return 4
    # Stage 3: Topping — losing 50 while still near/above 200 (or extended chop after run)
    if price >= e200 * 0.96 and (price < ema50 or (ema8 is not None and ema21 is not None and ema8 < ema21 and slope_50 < 1.2)):
        return 3
    # Stage 1: Base / Equilibrium — flat slope around rising/flat 200
    if abs(slope_50) < 1.5 and abs(price / e200 - 1.0) < 0.07:
        return 1
    return 4 if price < ema50 else 2


def compute_metrics(symbol, bars, sector_chg_map=None, custom_row=None):
    if not bars:
        return None
    closes = [b["close"] for b in bars]
    last = bars[-1]
    prev = bars[-2] if len(bars) >= 2 else last
    e8 = last_ema(closes, 8)
    e21 = last_ema(closes, 21)
    e50 = last_ema(closes, 50)
    e200 = last_ema(closes, 200) if len(closes) >= 120 else None
    vols = [b["volume"] for b in bars[:-1][-20:]]
    avg_vol = sum(vols) / len(vols) if vols else 0.0
    rvol = round(last["volume"] / avg_vol, 2) if avg_vol > 0 else 1.0

    chg_1d = round((last["close"] / prev["close"] - 1.0) * 100.0, 2) if prev["close"] else 0.0
    chg_dollar = round(last["close"] - prev["close"], 2)
    chg_open = round((last["close"] / last["open"] - 1.0) * 100.0, 2) if last["open"] else 0.0
    rng = round(last["high"] - last["low"], 2)

    meta = meta_map().get(symbol.upper(), {})
    sector_sym = meta.get("sector") or (symbol if symbol in {x["symbol"] for x in SECTOR_ETFS} else None)
    sector_chg = sector_chg_map.get(sector_sym) if (sector_chg_map and sector_sym) else None

    stage = classify_stage(closes, e8, e21, e50, e200)
    if custom_row and custom_row.get("stage"):
        st_txt = str(custom_row["stage"])
        for digit in ("1", "2", "3", "4"):
            if digit in st_txt:
                stage = int(digit)
                break

    high_252 = max(b["high"] for b in bars[-252:])
    low_252 = min(b["low"] for b in bars[-252:])
    near_nh = last["high"] >= high_252 * 0.992
    near_nl = last["low"] <= low_252 * 1.008

    ytd_b = ytd_bars(bars)
    imported_flow = custom_row.get("net_flow_m") if (custom_row and custom_row.get("net_flow_m") is not None) else None

    # Distance to 200 EMA & 50 EMA
    dist_50 = round((last["close"] / e50 - 1.0) * 100.0, 2) if e50 else None
    dist_200 = round((last["close"] / e200 - 1.0) * 100.0, 2) if e200 else None

    # Oversold 3+ down days flag
    down_streak = 0
    for i in range(len(bars) - 1, 0, -1):
        if bars[i]["close"] < bars[i - 1]["close"]:
            down_streak += 1
        else:
            break

    return {
        "symbol": symbol.upper(),
        "tv": (custom_row.get("tv_symbol") if custom_row else None) or meta.get("tv") or symbol.upper(),
        "name": (custom_row.get("name") if custom_row else None) or meta.get("name") or symbol.upper(),
        "short": meta.get("short") or symbol.upper().lstrip("^"),
        "theme": (custom_row.get("theme") if custom_row else None) or meta.get("theme") or "",
        "style": meta.get("style") or "",
        "sector": sector_sym or "",
        "price": round(last["close"], 2),
        "chg_dollar": chg_dollar,
        "chg_1d": chg_1d,
        "chg_1w": pct_change(bars, 5) or 0.0,
        "chg_1m": pct_change(bars, 21) or 0.0,
        "chg_ytd": ytd_pct_change(bars) or 0.0,
        "chg_open": chg_open,
        "range_val": rng,
        "adr_pct": adr_pct_last(bars, 20),
        "atr_14": atr_last(bars, 14),
        "rvol": rvol,
        "volume": round(last["volume"], 0),
        "dollar_vol_m": round((last["close"] * max(avg_vol, last["volume"])) / 1_000_000.0, 1),
        "rsi_14": rsi_last(closes, 14),
        "rsi_200": rsi_last(closes, min(200, max(30, len(closes) - 5))) if len(closes) >= 40 else None,
        "sector_chg_1d": sector_chg,
        "ema8": round(e8, 2) if e8 else None,
        "ema21": round(e21, 2) if e21 else None,
        "ema50": round(e50, 2) if e50 else None,
        "ema200": round(e200, 2) if e200 else None,
        "above_8": bool(e8 and last["close"] >= e8),
        "above_21": bool(e21 and last["close"] >= e21),
        "above_50": bool(e50 and last["close"] >= e50),
        "above_200": bool(e200 and last["close"] >= e200),
        "dist_50_pct": dist_50,
        "dist_200_pct": dist_200,
        "stage": stage,
        "near_nh": near_nh,
        "near_nl": near_nl,
        "down_streak": down_streak,
        "flow_1d_m": imported_flow if imported_flow is not None else money_flow_proxy_m(bars, 1),
        "flow_1w_m": money_flow_proxy_m(bars, 5),
        "flow_1m_m": money_flow_proxy_m(bars, 21),
        "flow_ytd_m": money_flow_proxy_m(ytd_b, 0),
        "flow_source": "imported" if imported_flow is not None else "proxy",
        "rs_rating": custom_row.get("rs_rating") if custom_row else None,
        "as_rating": custom_row.get("as_rating") if custom_row else None,
        "spark": [round(b["close"], 2) for b in bars[-22:]],
        "as_of": last["dt"],
    }


# ---------------------------------------------------------------------------
# William O'Neil ^IXIC Follow-Through Day (FTD) Engine
# ---------------------------------------------------------------------------

def evaluate_ftd(symbol, bars):
    """Implements Felipe's exact Obsidian FTD rules for ^IXIC (and SPY/QQQ secondary checks).

    Rules:
      1. Look for Day 1: first green day after a pullback OR red undercut day closing above prior low.
      2. Wait for Day 4+.
      3. FTD Trigger: gain >= +1.25% on higher volume than prior day.
      4. Day 1 low CANNOT be breached (invalidation rule).
      5. Track Distribution Days: >= -0.20% drop on higher volume than prior day (trailing 25 sessions).
    """
    if not bars or len(bars) < 30:
        return {"symbol": symbol, "status": "INSUFFICIENT_DATA", "is_green": False, "checklist": [], "recent_bars": []}

    closes = [b["close"] for b in bars]
    e8 = ema_series(closes, 8)[-1]
    e21 = ema_series(closes, 21)[-1]
    e50 = ema_series(closes, 50)[-1] if len(closes) >= 50 else None
    e200 = ema_series(closes, 200)[-1] if len(closes) >= 200 else None

    # Find recent swing high & pullback inside trailing 45 sessions
    window = bars[-45:]
    peak_idx = max(range(len(window) - 1), key=lambda i: window[i]["high"])
    peak_price = window[peak_idx]["high"]
    after_peak = window[peak_idx:]
    trough_rel = min(range(len(after_peak)), key=lambda i: after_peak[i]["low"])
    trough_idx = peak_idx + trough_rel
    trough_bar = window[trough_idx]
    drawdown_from_peak = round((trough_bar["low"] / peak_price - 1.0) * 100.0, 2) if peak_price else 0.0

    # Identify Day 1 using green-day OR undercut rule around trough.
    # O'Neil rule: the protected low is the TROUGH low (never broken), not an elevated gap-up candle low.
    day1_idx = trough_idx
    day1_reason = "Green close off low"
    for j in range(trough_idx, len(window)):
        b = window[j]
        prev = window[j - 1] if j > 0 else b
        is_green = b["close"] > prev["close"]
        # Undercut rule: makes new low vs prior day but closes above prior day's low
        is_undercut = (b["low"] < prev["low"]) and (b["close"] > prev["low"])
        if is_green:
            day1_idx = j
            day1_reason = "First green close after pullback"
            break
        if is_undercut:
            day1_idx = j
            day1_reason = "Undercut rule (new low, closed above prior low)"
            break

    day1_bar = window[day1_idx]
    day1_low = min(trough_bar["low"], day1_bar["low"])
    rally_bars = window[day1_idx:]
    day_count = len(rally_bars)

    # Check if Day 1 low was violated on any day after Day 1
    low_intact = True
    broken_date = None
    for b in rally_bars[1:]:
        if b["low"] < day1_low:
            low_intact = False
            broken_date = b["dt"]
            break

    # Check for FTD trigger on Day 4+ (>= 1.25% gain on higher volume)
    ftd_hit = False
    ftd_date = None
    ftd_gain = None
    ftd_vol_ratio = None
    ftd_day_num = None
    for idx in range(3, len(rally_bars)):  # index 3 = Day 4
        b = rally_bars[idx]
        prev = rally_bars[idx - 1]
        gain = (b["close"] / prev["close"] - 1.0) * 100.0 if prev["close"] else 0.0
        vol_higher = b["volume"] > prev["volume"]
        if gain >= 1.25 and vol_higher and low_intact:
            ftd_hit = True
            ftd_date = b["dt"]
            ftd_gain = round(gain, 2)
            ftd_vol_ratio = round(b["volume"] / prev["volume"], 2) if prev["volume"] else 1.0
            ftd_day_num = idx + 1
            break

    # Trailing 25-session Distribution Days (-0.2% or worse on higher volume)
    dist_days = []
    dist_window = bars[-26:]
    for i in range(1, len(dist_window)):
        b = dist_window[i]
        prev = dist_window[i - 1]
        chg = (b["close"] / prev["close"] - 1.0) * 100.0 if prev["close"] else 0.0
        if chg <= -0.20 and b["volume"] > prev["volume"]:
            dist_days.append({"dt": b["dt"], "chg": round(chg, 2), "vol_ratio": round(b["volume"] / prev["volume"], 2) if prev["volume"] else 1.0})

    post_ftd_dist = [d for d in dist_days if ftd_date and d["dt"] > ftd_date]
    last_close = bars[-1]["close"]
    above_8_21 = last_close > e8 and last_close > e21
    above_50_200 = bool((e50 is None or last_close > e50) and (e200 is None or last_close > e200))

    last_bar = bars[-1]
    prev_bar = bars[-2]
    today_gain = round((last_bar["close"] / prev_bar["close"] - 1.0) * 100.0, 2) if prev_bar["close"] else 0.0
    today_vol_ratio = round(last_bar["volume"] / prev_bar["volume"], 2) if prev_bar["volume"] else 1.0

    # Active pullback context? (If market is already at highs, still show full checklist transparently)
    in_pullback_or_rally = drawdown_from_peak <= -2.5 or day_count <= 20

    checklist = [
        {
            "id": "day1",
            "label": "Day 1 Established (Green Close or Undercut Rule)",
            "passed": day1_bar is not None,
            "detail": f"{day1_bar['dt']} · {day1_reason} · Low {day1_low:,.2f}",
        },
        {
            "id": "low_intact",
            "label": "Day 1 Low Intact (Not Breached)",
            "passed": low_intact,
            "detail": f"Protected above {day1_low:,.2f}" if low_intact else f"Invalidated on {broken_date} (broke {day1_low:,.2f})",
        },
        {
            "id": "day4_plus",
            "label": "Rally Attempt Reached Day 4+",
            "passed": day_count >= 4 and low_intact,
            "detail": f"Currently Day {day_count} of rally attempt",
        },
        {
            "id": "gain_125",
            "label": "Index Gain >= +1.25% on FTD / Today",
            "passed": ftd_hit or (day_count >= 4 and today_gain >= 1.25),
            "detail": f"FTD day +{ftd_gain:.2f}% ({ftd_date})" if ftd_hit else f"Latest session: {today_gain:+.2f}%",
        },
        {
            "id": "higher_vol",
            "label": "Volume Higher Than Prior Session",
            "passed": ftd_hit or (day_count >= 4 and today_vol_ratio > 1.0),
            "detail": f"FTD vol {ftd_vol_ratio:.2f}x prior day" if ftd_hit else f"Latest vol ratio: {today_vol_ratio:.2f}x",
        },
        {
            "id": "ema_reclaim",
            "label": "8 & 21 EMA Reclaimed (Short-Term Trend)",
            "passed": above_8_21,
            "detail": f"Close {last_close:,.2f} vs 8 EMA {e8:,.2f} / 21 EMA {e21:,.2f}",
        },
        {
            "id": "dist_clean",
            "label": "Low Distribution Days (< 5 in 25d & Clean Post-FTD)",
            "passed": len(dist_days) < 5 and len(post_ftd_dist) <= 1,
            "detail": f"{len(dist_days)} in last 25d · {len(post_ftd_dist)} post-FTD",
        },
    ]

    core_ftd_green = bool(ftd_hit and low_intact)
    if core_ftd_green and len(post_ftd_dist) <= 1:
        status = "CONFIRMED_FTD"
        status_label = f"FTD Confirmed ({ftd_date})"
    elif core_ftd_green:
        status = "FTD_UNDER_PRESSURE"
        status_label = f"FTD Confirmed ({ftd_date}) · {len(post_ftd_dist)} Dist Days"
    elif not low_intact:
        status = "INVALIDATED"
        status_label = "Rally Attempt Failed"
    elif day_count >= 4:
        status = "WINDOW_OPEN"
        status_label = f"Day {day_count} · Watching for FTD"
    else:
        status = "RALLY_ATTEMPT"
        status_label = f"Day {day_count} · Waiting for Day 4"

    return {
        "symbol": symbol,
        "status": status,
        "status_label": status_label,
        "is_green": core_ftd_green,
        "price": round(last_close, 2),
        "chg_1d": today_gain,
        "vol_ratio": today_vol_ratio,
        "drawdown_from_peak_pct": drawdown_from_peak,
        "peak_price": round(peak_price, 2),
        "peak_date": window[peak_idx]["dt"],
        "day1_date": day1_bar["dt"],
        "day1_low": round(day1_low, 2),
        "day1_reason": day1_reason,
        "day_count": day_count,
        "low_intact": low_intact,
        "ftd_hit": ftd_hit,
        "ftd_date": ftd_date,
        "ftd_day_num": ftd_day_num,
        "ftd_gain": ftd_gain,
        "ftd_vol_ratio": ftd_vol_ratio,
        "dist_count_25d": len(dist_days),
        "post_ftd_dist_count": len(post_ftd_dist),
        "dist_days": dist_days[-8:],
        "above_8_21": above_8_21,
        "above_50_200": above_50_200,
        "ema8": round(e8, 2),
        "ema21": round(e21, 2),
        "ema50": round(e50, 2) if e50 else None,
        "ema200": round(e200, 2) if e200 else None,
        "in_pullback_or_rally": in_pullback_or_rally,
        "checklist": checklist,
        "recent_bars": [
            {
                "dt": b["dt"],
                "open": round(b["open"], 2),
                "high": round(b["high"], 2),
                "low": round(b["low"], 2),
                "close": round(b["close"], 2),
                "volume": round(b["volume"], 0),
                "is_day1": b["dt"] == day1_bar["dt"],
                "is_ftd": ftd_date == b["dt"],
            }
            for b in bars[-28:]
        ],
    }


# ---------------------------------------------------------------------------
# Breadth & Momentum Breadth
# ---------------------------------------------------------------------------

def compute_breadth_item(bars, symbol=None):
    """Lightweight breadth stats matching compute_metrics' exact EMA & 52W formulas."""
    if not bars or len(bars) < 2:
        return None
    closes = [b["close"] for b in bars]
    last = bars[-1]
    prev = bars[-2]
    if prev["close"] <= 0 or last["open"] <= 0:
        return None
    chg_1d = (last["close"] / prev["close"] - 1.0) * 100.0
    chg_open = (last["close"] / last["open"] - 1.0) * 100.0
    avg_vol = sum(b["volume"] for b in bars[-21:-1]) / max(1, len(bars[-21:-1]))
    rvol = (last["volume"] / avg_vol) if avg_vol > 0 else 1.0
    dollar_vol = last["close"] * max(avg_vol, last["volume"])
    e50 = last_ema(closes, 50)
    e200 = last_ema(closes, 200)
    dist_50 = ((last["close"] / e50) - 1.0) * 100.0 if e50 else 0.0
    dist_200 = ((last["close"] / e200) - 1.0) * 100.0 if e200 else 0.0
    # Strict true 52-week breakout highs/lows (vs prior 251 sessions, matching Deepvue's definition)
    prior_window = bars[-252:-1] if len(bars) >= 2 else bars[-252:]
    high_252 = max(b["high"] for b in prior_window)
    low_252 = min(b["low"] for b in prior_window)
    return {
        "symbol": (symbol or "").upper(),
        "chg_1d": chg_1d,
        "chg_open": chg_open,
        "rvol": rvol,
        "dollar_vol": dollar_vol,
        "dist_50": dist_50,
        "dist_200": dist_200,
        "above_50": bool(e50 and last["close"] >= e50),
        "above_200": bool(e200 and last["close"] >= e200),
        "near_nh": last["high"] > high_252,
        "near_nl": last["low"] < low_252,
    }


def compute_breadth(stock_metrics, override=None, universe_label=None):
    total = len(stock_metrics) or 1
    stages = {1: 0, 2: 0, 3: 0, 4: 0}
    nh = nl = adv = dec = up_open = down_open = up_vol = down_vol = up_4 = down_4 = above_50 = above_200 = 0
    for m in stock_metrics:
        st = m.get("stage", 1)
        stages[st if st in stages else 1] += 1
        if m.get("near_nh"):
            nh += 1
        if m.get("near_nl"):
            nl += 1
        if m.get("chg_1d", 0) >= 0:
            adv += 1
        else:
            dec += 1
        if m.get("chg_open", 0) >= 0:
            up_open += 1
        else:
            down_open += 1
        if m.get("rvol", 1) >= 1.05:
            if m.get("chg_1d", 0) >= 0:
                up_vol += 1
            else:
                down_vol += 1
        if m.get("chg_1d", 0) >= 4.0:
            up_4 += 1
        elif m.get("chg_1d", 0) <= -4.0:
            down_4 += 1
        if m.get("above_50"):
            above_50 += 1
        if m.get("above_200"):
            above_200 += 1

    def pct(a, b):
        return round((a / (a + b)) * 100.0) if (a + b) > 0 else 50

    def _top5(items, key_fn, val_fn):
        valid = [x for x in items if x.get("symbol")]
        valid.sort(key=key_fn, reverse=True)
        return [{"symbol": x["symbol"], "val": round(val_fn(x), 2)} for x in valid[:5]]

    samples = {
        "ema50": {
            "pos_lbl": "Above 50 EMA",
            "neg_lbl": "Below 50 EMA",
            "pos": _top5([m for m in stock_metrics if m.get("above_50")], lambda x: x.get("dollar_vol", 0), lambda x: x.get("dist_50", 0)),
            "neg": _top5([m for m in stock_metrics if not m.get("above_50")], lambda x: x.get("dollar_vol", 0), lambda x: x.get("dist_50", 0)),
        },
        "ema200": {
            "pos_lbl": "Above 200 EMA",
            "neg_lbl": "Below 200 EMA",
            "pos": _top5([m for m in stock_metrics if m.get("above_200")], lambda x: x.get("dollar_vol", 0), lambda x: x.get("dist_200", 0)),
            "neg": _top5([m for m in stock_metrics if not m.get("above_200")], lambda x: x.get("dollar_vol", 0), lambda x: x.get("dist_200", 0)),
        },
        "adv": {
            "pos_lbl": "Top Advancers",
            "neg_lbl": "Top Decliners",
            "pos": _top5([m for m in stock_metrics if m.get("chg_1d", 0) >= 0], lambda x: x.get("chg_1d", 0), lambda x: x.get("chg_1d", 0)),
            "neg": _top5([m for m in stock_metrics if m.get("chg_1d", 0) < 0], lambda x: -x.get("chg_1d", 0), lambda x: x.get("chg_1d", 0)),
        },
        "open": {
            "pos_lbl": "Up From Open",
            "neg_lbl": "Down From Open",
            "pos": _top5([m for m in stock_metrics if m.get("chg_open", 0) >= 0], lambda x: x.get("chg_open", 0), lambda x: x.get("chg_open", 0)),
            "neg": _top5([m for m in stock_metrics if m.get("chg_open", 0) < 0], lambda x: -x.get("chg_open", 0), lambda x: x.get("chg_open", 0)),
        },
        "vol": {
            "pos_lbl": "Up on Vol",
            "neg_lbl": "Down on Vol",
            "pos": _top5([m for m in stock_metrics if m.get("rvol", 1) >= 1.05 and m.get("chg_1d", 0) >= 0], lambda x: x.get("dollar_vol", 0), lambda x: x.get("chg_1d", 0)),
            "neg": _top5([m for m in stock_metrics if m.get("rvol", 1) >= 1.05 and m.get("chg_1d", 0) < 0], lambda x: x.get("dollar_vol", 0), lambda x: x.get("chg_1d", 0)),
        },
        "m4": {
            "pos_lbl": "+4% Movers",
            "neg_lbl": "-4% Movers",
            "pos": _top5([m for m in stock_metrics if m.get("chg_1d", 0) >= 4.0], lambda x: x.get("chg_1d", 0), lambda x: x.get("chg_1d", 0)),
            "neg": _top5([m for m in stock_metrics if m.get("chg_1d", 0) <= -4.0], lambda x: -x.get("chg_1d", 0), lambda x: x.get("chg_1d", 0)),
        },
        "nhnl": {
            "pos_lbl": "52W Highs",
            "neg_lbl": "52W Lows",
            "pos": _top5([m for m in stock_metrics if m.get("near_nh")], lambda x: x.get("dollar_vol", 0), lambda x: x.get("chg_1d", 0)),
            "neg": _top5([m for m in stock_metrics if m.get("near_nl")], lambda x: x.get("dollar_vol", 0), lambda x: x.get("chg_1d", 0)),
        },
    }

    out = {
        "source": "universe",
        "universe_label": universe_label,
        "universe_size": len(stock_metrics),
        "samples": samples,
        "nh": nh,
        "nl": nl,
        "nh_pct": pct(nh, nl),
        "adv": adv,
        "dec": dec,
        "adv_pct": pct(adv, dec),
        "above_50_count": above_50,
        "above_50_pct": round((above_50 / total) * 100.0, 1),
        "above_200_count": above_200,
        "above_200_pct": round((above_200 / total) * 100.0, 1),
        "stages": {
            "s1": {"count": stages[1], "pct": round(stages[1] / total * 100.0)},
            "s2": {"count": stages[2], "pct": round(stages[2] / total * 100.0)},
            "s3": {"count": stages[3], "pct": round(stages[3] / total * 100.0)},
            "s4": {"count": stages[4], "pct": round(stages[4] / total * 100.0)},
        },
        "up_open": up_open,
        "down_open": down_open,
        "up_open_pct": pct(up_open, down_open),
        "up_vol": up_vol,
        "down_vol": down_vol,
        "up_vol_pct": pct(up_vol, down_vol),
        "up_4": up_4,
        "down_4": down_4,
        "up_4_pct": pct(up_4, down_4),
    }

    if isinstance(override, dict) and override.get("enabled"):
        out["source"] = "imported"
        for k in ("nh", "nl", "adv", "dec", "up_open", "down_open", "up_vol", "down_vol", "up_4", "down_4", "above_50_pct", "above_200_pct"):
            if override.get(k) is not None:
                out[k] = override[k]
        out["nh_pct"] = pct(out["nh"], out["nl"])
        out["adv_pct"] = pct(out["adv"], out["dec"])
        out["up_open_pct"] = pct(out["up_open"], out["down_open"])
        out["up_vol_pct"] = pct(out["up_vol"], out["down_vol"])
        out["up_4_pct"] = pct(out["up_4"], out["down_4"])
        if override.get("s1") is not None:
            s_tot = sum(int(override.get(x) or 0) for x in ("s1", "s2", "s3", "s4")) or 1
            for k in ("s1", "s2", "s3", "s4"):
                c = int(override.get(k) or 0)
                out["stages"][k] = {"count": c, "pct": round(c / s_tot * 100.0)}
    return out


# ---------------------------------------------------------------------------
# Inflation Heat (1–10) & Regime + Live Polymarket / Kalshi Odds
# ---------------------------------------------------------------------------

def _fetch_bls_series(series_id):
    """Fetch official monthly US inflation series from BLS Public API v1 (zero key, <1s!)."""
    url = f"https://api.bls.gov/publicAPI/v1/timeseries/data/{urllib.parse.quote(series_id)}"
    data = _http_get_json(url, timeout=8)
    raw = (data.get("Results") or {}).get("series") or []
    if not raw:
        return []
    out = []
    for d in raw[0].get("data") or []:
        per = d.get("period") or ""
        val = d.get("value")
        if not per.startswith("M") or per == "M13" or not val or val == "-":
            continue
        try:
            ym = f"{d['year']}-{per[1:]}"
            out.append((ym, float(val)))
        except (ValueError, KeyError):
            continue
    out.sort(key=lambda x: x[0])
    return out


def fetch_auto_inflation_config():
    """Auto-calculate official CPI YoY, Core CPI YoY, and CPI MoM from BLS (zero key!),
    with FRED CSV fallback for PCE / Core PCE.
    """
    cfg = db.get_inflation_config()
    got_any = False
    latest_dt = ""

    def _yoy_by_ym(rows):
        by_ym = dict(rows)
        last_ym, last_v = rows[-1]
        yr, mo = last_ym.split("-")
        prev_ym = f"{int(yr) - 1}-{mo}"
        if prev_ym in by_ym and by_ym[prev_ym] > 0:
            return round((last_v / by_ym[prev_ym] - 1.0) * 100.0, 2)
        return None

    def _mom(rows):
        if len(rows) >= 2 and rows[-2][1] > 0:
            return round((rows[-1][1] / rows[-2][1] - 1.0) * 100.0, 2)
        return None

    # 1. Official BLS CPI & Core CPI (fast, reliable, zero key!)
    try:
        cpi_rows = _fetch_bls_series("CUSR0000SA0")
        if cpi_rows:
            yoy = _yoy_by_ym(cpi_rows)
            mom = _mom(cpi_rows)
            if yoy is not None:
                cfg["cpi_yoy"] = yoy
                got_any = True
            if mom is not None:
                cfg["cpi_mom"] = mom
            latest_dt = max(latest_dt, cpi_rows[-1][0])
    except Exception:
        pass

    try:
        core_rows = _fetch_bls_series("CUSR0000SA0L1E")
        if core_rows:
            yoy = _yoy_by_ym(core_rows)
            if yoy is not None:
                cfg["core_cpi_yoy"] = yoy
                got_any = True
            latest_dt = max(latest_dt, core_rows[-1][0])
    except Exception:
        pass

    # 2. Try FRED CSV quickly (short timeout) for PCE / Core PCE; otherwise estimate cleanly off CPI/Core CPI gap
    pce_live = False
    for key, sid in (("pce_yoy", "PCEPI"), ("core_pce_yoy", "PCEPILFE")):
        try:
            url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}"
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=4) as resp:
                txt = resp.read().decode("utf-8", errors="ignore").strip()
            rows = []
            for ln in txt.splitlines()[1:]:
                parts = ln.split(",")
                if len(parts) >= 2 and parts[1] not in ("", "."):
                    try:
                        rows.append((parts[0][:7], float(parts[1])))
                    except ValueError:
                        continue
            if rows:
                yoy = _yoy_by_ym(rows)
                if yoy is not None:
                    cfg[key] = yoy
                    pce_live = True
                    got_any = True
        except Exception:
            continue

    if not pce_live and got_any:
        # Transparently keep PCE tracks roughly 0.25–0.35% below CPI when FRED CSV times out
        cfg["pce_yoy"] = round(max(0.0, float(cfg["cpi_yoy"]) - 0.30), 2)
        cfg["core_pce_yoy"] = round(max(0.0, float(cfg["core_cpi_yoy"]) - 0.35), 2)

    if not got_any:
        return None

    cfg["as_of"] = f"BLS Live ({latest_dt})" + (" + FRED PCE" if pce_live else " · PCE est.")
    cfg["source"] = "live"
    cfg["notes"] = "Auto-pulled from official US BLS CPI/Core CPI API (updates automatically on refresh)."
    db.set_setting("inflation_config", cfg)
    return cfg


def compute_inflation_heat(cfg):
    target = float(cfg.get("fed_target", 2.0) or 2.0)
    cpi = float(cfg.get("cpi_yoy", 2.7))
    core_cpi = float(cfg.get("core_cpi_yoy", 3.1))
    pce = float(cfg.get("pce_yoy", 2.4))
    core_pce = float(cfg.get("core_pce_yoy", 2.7))
    cpi_mom = float(cfg.get("cpi_mom", 0.2))

    # Weighted blend vs Fed 2.0% target (heavily anchored on YoY level; MoM nudges modestly ±0.8)
    avg_yoy = 0.30 * cpi + 0.30 * core_cpi + 0.20 * pce + 0.20 * core_pce
    gap = avg_yoy - target
    mom_nudge = max(-0.8, min(0.8, (cpi_mom - 0.17) * 2.0))
    raw = 2.0 + gap * 4.2 + mom_nudge
    score = max(1, min(10, round(raw)))

    if score <= 3:
        label = "Cool"
    elif score <= 5:
        label = "Contained"
    elif score <= 7:
        label = "Warm"
    else:
        label = "Hot"

    return {
        "score": score,
        "label": label,
        "avg_yoy": round(avg_yoy, 2),
        "target": target,
        "gap_bps": round(gap * 100),
        "inputs": cfg,
    }


def _http_get_json(url, timeout=8):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_polymarket_fed_odds():
    """Use Polymarket's public-search API to get the exact NEXT mutually exclusive FOMC decision."""
    try:
        data = _http_get_json("https://gamma-api.polymarket.com/public-search?q=fed+decision", timeout=8)
        evs = data.get("events") or []
        candidates = []
        for ev in evs:
            if ev.get("closed"):
                continue
            title = (ev.get("title") or "").lower()
            if "fed decision in" not in title:
                continue
            outcomes = []
            for m in ev.get("markets") or []:
                label = m.get("groupItemTitle") or m.get("question") or ""
                raw_prices = m.get("outcomePrices") or "[]"
                try:
                    prices = json.loads(raw_prices) if isinstance(raw_prices, str) else raw_prices
                    prob = round(float(prices[0]) * 100.0, 1) if prices else None
                except (ValueError, TypeError, IndexError):
                    prob = None
                if label and prob is not None:
                    outcomes.append({"label": label, "prob": prob})
            tot_prob = sum(o["prob"] for o in outcomes)
            # Reject non-mutually-exclusive markets (like "hit before" summing to 200%)
            if outcomes and 80.0 <= tot_prob <= 120.0:
                candidates.append((ev.get("endDate") or "9999", ev, outcomes))
        if not candidates:
            return None
        candidates.sort(key=lambda x: x[0])
        _, ev, outcomes = candidates[0]
        return {
            "source": "Polymarket",
            "event_title": ev.get("title"),
            "end_date": (ev.get("endDate") or "")[:10],
            "outcomes": sorted(outcomes, key=lambda x: -x["prob"])[:6],
            "live": True,
            "fetched_at": time.time(),
        }
    except Exception:
        return None


def fetch_kalshi_fed_odds():
    try:
        ev_data = _http_get_json("https://external-api.kalshi.com/trade-api/v2/events?series_ticker=KXFEDDECISION&status=open", timeout=8)
        events = ev_data.get("events") or []
        if not events:
            return None
        ev = sorted(events, key=lambda e: e.get("strike_date") or e.get("event_ticker") or "")[0]
        ticker = ev.get("event_ticker")
        mkt_data = _http_get_json(f"https://external-api.kalshi.com/trade-api/v2/markets?event_ticker={urllib.parse.quote(ticker)}", timeout=8)
        outcomes = []
        for m in mkt_data.get("markets") or []:
            label = m.get("yes_sub_title") or m.get("subtitle") or m.get("title") or m.get("ticker")
            ask = m.get("yes_ask_dollars")
            bid = m.get("yes_bid_dollars")
            last_p = m.get("last_price_dollars")
            prob = None
            try:
                if ask is not None and bid is not None and float(ask) > 0:
                    prob = round(((float(ask) + float(bid)) / 2.0) * 100.0, 1)
                elif last_p is not None:
                    prob = round(float(last_p) * 100.0, 1)
            except (ValueError, TypeError):
                prob = None
            if prob is not None:
                outcomes.append({"label": label, "prob": prob})
        if not outcomes:
            return None
        return {
            "source": "Kalshi",
            "event_title": ev.get("title") or ticker,
            "end_date": (ev.get("strike_date") or "")[:10],
            "outcomes": sorted(outcomes, key=lambda x: -x["prob"])[:6],
            "live": True,
            "fetched_at": time.time(),
        }
    except Exception:
        return None


def demo_rate_odds():
    return {
        "polymarket": {
            "source": "Polymarket",
            "event_title": "Next FOMC Rate Decision (Demo Snapshot)",
            "end_date": "2027-01-28",
            "live": False,
            "outcomes": [
                {"label": "No Change (Hold)", "prob": 64.0},
                {"label": "25 bps Cut", "prob": 22.0},
                {"label": "25 bps Hike", "prob": 12.0},
                {"label": "50+ bps Cut", "prob": 2.0},
            ],
        },
        "kalshi": {
            "source": "Kalshi",
            "event_title": "KXFEDDECISION Next Meeting (Demo Snapshot)",
            "end_date": "2027-01-28",
            "live": False,
            "outcomes": [
                {"label": "Hold Target Rate", "prob": 62.5},
                {"label": "Cut 25 bps", "prob": 24.0},
                {"label": "Hike 25 bps", "prob": 11.5},
                {"label": "Hike 50+ bps", "prob": 2.0},
            ],
        },
    }


def _extract_bucket_odds(odds_obj):
    hike = cut = hold = 0.0
    if not odds_obj:
        return {"hike": 0.0, "hold": 0.0, "cut": 0.0}
    for o in odds_obj.get("outcomes") or []:
        lbl = (o.get("label") or "").lower()
        p = float(o.get("prob") or 0.0)
        if "hike" in lbl or "increase" in lbl or "raise" in lbl or "↑" in lbl:
            hike += p
        elif "cut" in lbl or "decrease" in lbl or "lower" in lbl or "↓" in lbl:
            cut += p
        elif "no change" in lbl or "maintain" in lbl or "hold" in lbl or "unchanged" in lbl:
            hold += p
    tot = hike + hold + cut
    if tot <= 0:
        return {"hike": 0.0, "hold": 0.0, "cut": 0.0}
    # Normalize strictly to 100.0%
    return {
        "hike": round((hike / tot) * 100.0, 1),
        "hold": round((hold / tot) * 100.0, 1),
        "cut": round((cut / tot) * 100.0, 1),
    }


def compute_regime(macro_map, inflation, rate_odds, breadth):
    poly = rate_odds.get("polymarket") or {}
    kalshi = rate_odds.get("kalshi") or {}
    bp = _extract_bucket_odds(poly)
    bk = _extract_bucket_odds(kalshi)
    valid_sources = [x for x in (bp, bk) if (x["hike"] + x["hold"] + x["cut"]) > 0]
    denom = len(valid_sources) or 1
    avg_hike = sum(x["hike"] for x in valid_sources) / denom
    avg_hold = sum(x["hold"] for x in valid_sources) / denom
    avg_cut = sum(x["cut"] for x in valid_sources) / denom
    norm = avg_hike + avg_hold + avg_cut or 1.0
    avg_hike = round((avg_hike / norm) * 100.0, 1)
    avg_hold = round((avg_hold / norm) * 100.0, 1)
    avg_cut = round(max(0.0, 100.0 - avg_hike - avg_hold), 1)
    dom_label, dom_pct = max(
        [("Hike", avg_hike), ("Hold", avg_hold), ("Cut", avg_cut)],
        key=lambda kv: kv[1],
    )

    vix = (macro_map.get("^VIX") or {}).get("price") or 17.0
    vix3m = (macro_map.get("^VIX3M") or {}).get("price") or 19.0
    vix_ratio = round(vix / vix3m, 2) if vix3m else 0.90
    hyg = (macro_map.get("HYG") or {}).get("chg_1m") or 0.0
    lqd = (macro_map.get("LQD") or {}).get("chg_1m") or 0.0
    tnx = (macro_map.get("^TNX") or {}).get("price") or 4.25

    # Hawkish (-100) vs Dovish (+100) score
    inf_score = inflation["score"]
    hawk_pts = (inf_score - 5.0) * 14.0 + (avg_hike - avg_cut) * 0.8 + max(0.0, (tnx - 4.0) * 18.0)
    hawk_score = max(0, min(100, round(50 + hawk_pts)))  # >60 Hawkish, <40 Dovish
    if hawk_score >= 65:
        stance = "Hawkish"
    elif hawk_score >= 55:
        stance = "Leaning Hawkish"
    elif hawk_score <= 35:
        stance = "Dovish"
    elif hawk_score <= 45:
        stance = "Leaning Dovish"
    else:
        stance = "Neutral"

    # Market Risk Score (0–100)
    risk_score = 50
    risk_score += max(-18, min(18, (breadth["above_50_pct"] - 50) * 0.5))
    risk_score += max(-12, min(12, (breadth["adv_pct"] - 50) * 0.35))
    risk_score += 10 if vix_ratio < 0.92 else (-14 if vix_ratio > 1.0 else 0)
    risk_score += 8 if (hyg - lqd) > 0.2 else (-8 if (hyg - lqd) < -0.3 else 0)
    risk_score = max(0, min(100, round(risk_score)))
    risk_label = "Risk-On" if risk_score >= 65 else ("Selective" if risk_score >= 45 else "Defensive")

    return {
        "stance": stance,
        "hawk_score": hawk_score,  # 0 = ultra dovish, 100 = ultra hawkish
        "risk_score": risk_score,
        "risk_label": risk_label,
        "odds_summary": {
            "hike": avg_hike,
            "hold": avg_hold,
            "cut": avg_cut,
            "dominant_label": dom_label,
            "dominant_pct": dom_pct,
        },
        "vix_ratio": vix_ratio,
        "vix_state": "Contango" if vix_ratio < 0.96 else ("Flat" if vix_ratio <= 1.02 else "Backwardation"),
        "credit_spread_1m": round(hyg - lqd, 2),
        "inflation": inflation,
        "rate_odds": rate_odds,
    }


# ---------------------------------------------------------------------------
# Yahoo Finance Live Fetcher + Realistic Demo Snapshot Generator
# ---------------------------------------------------------------------------

def fetch_stooq_bars(symbol):
    """Fallback daily OHLCV CSV from Stooq (free, no auth, rarely rate-limited)."""
    stooq_map = {
        "^IXIC": "^ndq",
        "^VIX": "^vix",
        "^TNX": "^tnx",
        "BTC-USD": "btc.v",
    }
    sym_u = symbol.upper()
    if sym_u in stooq_map:
        sq = stooq_map[sym_u]
    elif sym_u.startswith("^"):
        return []
    else:
        sq = f"{sym_u.lower().replace('-', '.')}.us"
    url = f"https://stooq.com/q/d/l/?s={urllib.parse.quote(sq)}&i=d"
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=10) as resp:
        text = resp.read().decode("utf-8", errors="ignore").strip()
    lines = text.splitlines()
    if len(lines) < 5 or "Date,Open" not in lines[0]:
        return []
    rows = []
    for ln in lines[1:]:
        parts = ln.split(",")
        if len(parts) < 5:
            continue
        dt, o, h, l, c = parts[0], parts[1], parts[2], parts[3], parts[4]
        v = parts[5] if len(parts) > 5 else "0"
        if "N/D" in (o, h, l, c) or not dt:
            continue
        try:
            rows.append({"dt": dt, "open": float(o), "high": float(h), "low": float(l), "close": float(c), "volume": float(v or 0)})
        except ValueError:
            continue
    return rows[-275:]


def fetch_yahoo_bars(symbol, range_str="1y"):
    """Fetch daily OHLCV bars from Yahoo Finance v8 (fast for indices, futures, FX & crypto)."""
    enc = urllib.parse.quote(symbol)
    for host in ("query1.finance.yahoo.com", "query2.finance.yahoo.com"):
        try:
            url = f"https://{host}/v8/finance/chart/{enc}?range={range_str}&interval=1d&includePrePost=false"
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=8) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            res = (data.get("chart") or {}).get("result") or []
            if not res:
                continue
            r0 = res[0]
            ts = r0.get("timestamp") or []
            q = ((r0.get("indicators") or {}).get("quote") or [{}])[0]
            opens = q.get("open") or []
            highs = q.get("high") or []
            lows = q.get("low") or []
            closes = q.get("close") or []
            vols = q.get("volume") or []
            rows = []
            for i, t in enumerate(ts):
                try:
                    o, h, l, c = opens[i], highs[i], lows[i], closes[i]
                    v = vols[i] if i < len(vols) and vols[i] is not None else 0
                    if None in (o, h, l, c):
                        continue
                    dt = datetime.datetime.utcfromtimestamp(t).strftime("%Y-%m-%d")
                    rows.append({"dt": dt, "open": float(o), "high": float(h), "low": float(l), "close": float(c), "volume": float(v)})
                except (IndexError, TypeError):
                    continue
            if rows:
                return rows
        except Exception:
            continue
    # Final fallback: Stooq daily CSV
    try:
        sq_rows = fetch_stooq_bars(symbol)
        if sq_rows and len(sq_rows) >= 20:
            return sq_rows
    except Exception:
        pass
    return []


# ---------------------------------------------------------------------------
# Catalysts for the Week Ahead (Macro + Buybacks + Key Earnings)
# ---------------------------------------------------------------------------

def upcoming_week_dates():
    """Return Mon–Fri ISO dates for the upcoming trading week."""
    today = datetime.date.today()
    # If Saturday (5) or Sunday (6), jump to next Monday; otherwise current week's Monday
    if today.weekday() >= 5:
        monday = today + datetime.timedelta(days=(7 - today.weekday()))
    else:
        monday = today - datetime.timedelta(days=today.weekday())
    return [(monday + datetime.timedelta(days=i)).strftime("%Y-%m-%d") for i in range(5)]


def _parse_mkt_cap(txt):
    if not txt:
        return 0.0
    s = str(txt).strip().replace("$", "").replace(",", "")
    if not s or s == "N/A":
        return 0.0
    mult = 1.0
    if s.endswith("B"):
        mult, s = 1e9, s[:-1]
    elif s.endswith("M"):
        mult, s = 1e6, s[:-1]
    elif s.endswith("K"):
        mult, s = 1e3, s[:-1]
    try:
        return float(s) * mult
    except ValueError:
        return 0.0


def fetch_week_macro_calendar():
    """Pull RED-FOLDER (High impact) macro events from ForexFactory weekly JSON.

    Focused strictly on:
      - USD High impact (CPI, Core CPI, PCE, PPI, FOMC, GDP, NFP, ISM, Fed)
      - JPY BOJ / High-impact policy events
      - Major global high-impact central-bank rate decisions (EUR, GBP, CNY)
    """
    try:
        data = _http_get_json("https://nfs.faireconomy.media/ff_calendar_thisweek.json", timeout=8)
        rows = []
        for ev in data if isinstance(data, list) else []:
            ccy = (ev.get("country") or "").upper()
            impact_raw = (ev.get("impact") or "").lower()
            title = ev.get("title") or "Macro Event"
            tl = title.lower()

            if impact_raw != "high":
                continue

            is_usd = ccy == "USD"
            is_boj = ccy == "JPY" and ("boj" in tl or "bank of japan" in tl or "policy rate" in tl or "monetary policy" in tl)
            is_major_cb = ccy in ("EUR", "GBP", "CNY") and ("rate" in tl or "ecb" in tl or "boe" in tl or "pboc" in tl or "cpi" in tl or "monetary" in tl)
            if not (is_usd or is_boj or is_major_cb):
                continue

            dt_iso = (ev.get("date") or "")[:10]
            time_part = (ev.get("date") or "")[11:16]
            is_inflation = any(k in tl for k in ("cpi", "pce", "ppi", "inflation"))
            fcst = ev.get("forecast") or ""
            prev = ev.get("previous") or ""
            detail_bits = [f"{ccy} Red Folder"]
            if is_inflation:
                detail_bits.insert(0, "INFLATION")
            elif is_boj:
                detail_bits.insert(0, "BOJ")
            if fcst:
                detail_bits.append(f"Est {fcst}")
            if prev:
                detail_bits.append(f"Prev {prev}")

            rows.append({
                "dt": dt_iso,
                "time_et": f"{time_part} ET" if time_part else "TBD",
                "kind": "macro",
                "title": f"[{ccy}] {title}" if ccy != "USD" else title,
                "symbol": None,
                "impact": "high",
                "detail": " · ".join(detail_bits),
            })
        return rows
    except Exception:
        return []


def fetch_week_earnings_calendar(week_dates):
    """Pull top earnings per day from Nasdaq public calendar API."""
    priority_syms = {x["symbol"].upper() for x in STOCK_UNIVERSE}
    out = []
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "application/json, text/plain, */*",
        "Origin": "https://www.nasdaq.com",
        "Referer": "https://www.nasdaq.com/",
    }
    for dt in week_dates:
        try:
            url = f"https://api.nasdaq.com/api/calendar/earnings?date={dt}"
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=8) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
            raw_rows = ((payload.get("data") or {}).get("rows")) or []
            scored = []
            for r in raw_rows:
                sym = (r.get("symbol") or "").upper().strip()
                if not sym:
                    continue
                mcap = _parse_mkt_cap(r.get("marketCap"))
                in_univ = sym in priority_syms
                if not in_univ and mcap < 15_000_000_000:
                    continue
                t_raw = (r.get("time") or "").lower()
                t_lbl = "BMO" if "pre" in t_raw else ("AMC" if "after" in t_raw else "TBD")
                eps = r.get("epsForecast") or ""
                scored.append((
                    (1 if in_univ else 0, mcap),
                    {
                        "dt": dt,
                        "time_et": t_lbl,
                        "kind": "earnings",
                        "title": f"{sym} — {r.get('name') or sym}",
                        "symbol": sym,
                        "impact": "high" if (in_univ or mcap >= 80e9) else "medium",
                        "detail": f"EPS Est {eps}" if eps else "",
                    },
                ))
            scored.sort(key=lambda x: x[0], reverse=True)
            for _, item in scored[:6]:
                out.append(item)
        except Exception:
            continue
    return out


def seed_demo_catalysts_if_empty():
    if db.list_catalysts():
        return False
    wd = upcoming_week_dates()
    rows = [
        {"dt": wd[0], "time_et": "All Day", "kind": "buyback", "title": "Corporate Buyback Blackout Watch", "impact": "medium", "detail": "S&P 500 quiet-period taper into Q4 earnings"},
    ]
    db.replace_catalysts_by_source("demo", rows)
    return True


def build_week_catalysts_payload():
    wd = upcoming_week_dates()
    day_names = ["Mon", "Tue", "Wed", "Thu", "Fri"]
    all_rows = db.list_catalysts(wd[0], wd[-1])
    if not all_rows:
        all_rows = db.list_catalysts()
    has_live = any(r.get("source") == "live" for r in all_rows)
    days = []
    for i, dt in enumerate(wd):
        items = [r for r in all_rows if r.get("dt") == dt]
        d_obj = datetime.date.fromisoformat(dt)
        days.append({
            "dt": dt,
            "day_name": day_names[i],
            "display": d_obj.strftime("%b %d"),
            "items": items,
        })
    return {
        "week_start": wd[0],
        "week_end": wd[-1],
        "source": "live" if has_live else "demo",
        "days": days,
        "total": len(all_rows),
    }


def seed_demo_options_flow_if_empty():
    if db.list_options_flow():
        return False
    rows = [
        {"symbol": "CBRS", "contract": "CBRS270115C00140000", "opt_type": "CALL", "strike": 140.0, "expiry": "2027-01-15", "price": 10.60, "volume": 2010, "open_interest": 340, "vol_oi": 5.91, "premium": 2_130_600, "spot_price": 137.50, "otm_pct": 1.8, "sentiment": "Bullish", "side_note": "Demo Example", "is_whale": True, "seen_at": "12/16 14:12 ET"},
        {"symbol": "NVDA", "contract": "NVDA270115C00160000", "opt_type": "CALL", "strike": 160.0, "expiry": "2027-01-15", "price": 4.85, "volume": 3840, "open_interest": 1220, "vol_oi": 3.15, "premium": 1_862_400, "spot_price": 152.10, "otm_pct": 5.2, "sentiment": "Bullish", "side_note": "Demo Example", "is_whale": True, "seen_at": "12/18 15:20 ET"},
        {"symbol": "CRWD", "contract": "CRWD270122C00250000", "opt_type": "CALL", "strike": 250.0, "expiry": "2027-01-22", "price": 11.40, "volume": 1180, "open_interest": 290, "vol_oi": 4.07, "premium": 1_345_200, "spot_price": 236.99, "otm_pct": 5.5, "sentiment": "Bullish", "side_note": "Demo Example", "is_whale": True, "seen_at": "12/18 13:45 ET"},
        {"symbol": "PANW", "contract": "PANW270115C00420000", "opt_type": "CALL", "strike": 420.0, "expiry": "2027-01-15", "price": 9.20, "volume": 1120, "open_interest": 410, "vol_oi": 2.73, "premium": 1_030_400, "spot_price": 404.20, "otm_pct": 3.9, "sentiment": "Bullish", "side_note": "Demo Example", "is_whale": True, "seen_at": "12/18 11:30 ET"},
        {"symbol": "NBIS", "contract": "NBIS270115C00230000", "opt_type": "CALL", "strike": 230.0, "expiry": "2027-01-15", "price": 8.40, "volume": 950, "open_interest": 215, "vol_oi": 4.42, "premium": 798_000, "spot_price": 215.00, "otm_pct": 7.0, "sentiment": "Bullish", "side_note": "Demo Example", "is_whale": False, "seen_at": "12/18 14:05 ET"},
        {"symbol": "MU", "contract": "MU270108C00115000", "opt_type": "CALL", "strike": 115.0, "expiry": "2027-01-08", "price": 5.10, "volume": 1460, "open_interest": 530, "vol_oi": 2.75, "premium": 744_600, "spot_price": 109.80, "otm_pct": 4.7, "sentiment": "Bullish", "side_note": "Demo Example", "is_whale": False, "seen_at": "12/18 15:40 ET"},
        {"symbol": "QQQ", "contract": "QQQ261224P00660000", "opt_type": "PUT", "strike": 660.0, "expiry": "2026-12-24", "price": 3.45, "volume": 2100, "open_interest": 890, "vol_oi": 2.36, "premium": 724_500, "spot_price": 677.90, "otm_pct": 2.6, "sentiment": "Bearish", "side_note": "Demo Example", "is_whale": False, "seen_at": "12/18 14:55 ET"},
        {"symbol": "AAOI", "contract": "AAOI270115C00060000", "opt_type": "CALL", "strike": 60.0, "expiry": "2027-01-15", "price": 3.90, "volume": 1480, "open_interest": 380, "vol_oi": 3.89, "premium": 577_200, "spot_price": 54.40, "otm_pct": 10.3, "sentiment": "Bullish", "side_note": "Demo Example", "is_whale": False, "seen_at": "12/18 10:50 ET"},
        {"symbol": "AMD", "contract": "AMD270115P00145000", "opt_type": "PUT", "strike": 145.0, "expiry": "2027-01-15", "price": 4.20, "volume": 1150, "open_interest": 620, "vol_oi": 1.85, "premium": 483_000, "spot_price": 156.20, "otm_pct": 7.2, "sentiment": "Bearish", "side_note": "Demo Example", "is_whale": False, "seen_at": "12/18 12:20 ET"},
        {"symbol": "OKTA", "contract": "OKTA270115C00110000", "opt_type": "CALL", "strike": 110.0, "expiry": "2027-01-15", "price": 4.65, "volume": 880, "open_interest": 210, "vol_oi": 4.19, "premium": 409_200, "spot_price": 103.50, "otm_pct": 6.3, "sentiment": "Bullish", "side_note": "Demo Example", "is_whale": False, "seen_at": "12/18 13:15 ET"},
        {"symbol": "CRWV", "contract": "CRWV270115C00120000", "opt_type": "CALL", "strike": 120.0, "expiry": "2027-01-15", "price": 5.30, "volume": 690, "open_interest": 180, "vol_oi": 3.83, "premium": 365_700, "spot_price": 112.40, "otm_pct": 6.8, "sentiment": "Bullish", "side_note": "Demo Example", "is_whale": False, "seen_at": "12/18 11:10 ET"},
        {"symbol": "TSLA", "contract": "TSLA261231P00340000", "opt_type": "PUT", "strike": 340.0, "expiry": "2026-12-31", "price": 6.80, "volume": 490, "open_interest": 250, "vol_oi": 1.96, "premium": 333_200, "spot_price": 358.10, "otm_pct": 5.1, "sentiment": "Bearish", "side_note": "Demo Example", "is_whale": False, "seen_at": "12/18 15:02 ET"},
    ]
    db.replace_options_flow("demo", rows)
    return True


def build_options_payload():
    rows = db.list_options_flow(limit=250)
    today = datetime.date.today()
    sweep_count = 0
    split_count = 0
    hot_map = {}
    ticker_map = {}
    for r in rows:
        sn = str(r.get("side_note") or "").upper()
        if sn.startswith("SWEEP"):
            otype = "SWEEP"
            sweep_count += 1
        elif sn.startswith("SPLIT"):
            otype = "SPLIT"
            split_count += 1
        else:
            otype = "BLOCK"
        r["order_type"] = otype
        try:
            exp_d = datetime.date.fromisoformat(str(r.get("expiry") or "")[:10])
            r["dte"] = max(0, (exp_d - today).days)
        except Exception:
            r["dte"] = None

        # Aggregate Hot Contracts (repeat hits on identical OCC contract)
        occ = r.get("contract") or ""
        if occ:
            hc = hot_map.setdefault(occ, {
                "symbol": r["symbol"],
                "contract": occ,
                "opt_type": r["opt_type"],
                "strike": r["strike"],
                "expiry": r["expiry"],
                "dte": r["dte"],
                "spot_price": r.get("spot_price") or 0,
                "otm_pct": r.get("otm_pct") or 0,
                "total_prem": 0.0,
                "total_vol": 0,
                "hit_count": 0,
                "sweep_count": 0,
                "split_count": 0,
                "latest_seen": r.get("seen_at") or "",
                "is_whale": False,
            })
            hc["total_prem"] += float(r.get("premium") or 0)
            hc["total_vol"] += int(r.get("volume") or 0)
            hc["hit_count"] += 1
            if otype == "SWEEP":
                hc["sweep_count"] += 1
            elif otype == "SPLIT":
                hc["split_count"] += 1
            if (r.get("seen_at") or "") > hc["latest_seen"]:
                hc["latest_seen"] = r.get("seen_at") or ""
            hc["is_whale"] = hc["total_prem"] >= 1_000_000

        # Aggregate per-ticker flow pulse
        sym_k = r["symbol"]
        tp = ticker_map.setdefault(sym_k, {
            "symbol": sym_k,
            "call_prem": 0.0,
            "put_prem": 0.0,
            "print_count": 0,
            "sweep_count": 0,
            "whale_count": 0,
            "top_strike": "",
            "top_strike_prem": 0.0,
        })
        pr = float(r.get("premium") or 0)
        if r["opt_type"] == "CALL":
            tp["call_prem"] += pr
        else:
            tp["put_prem"] += pr
        tp["print_count"] += 1
        if otype == "SWEEP":
            tp["sweep_count"] += 1
        if r.get("is_whale") or pr >= 1_000_000:
            tp["whale_count"] += 1
        if pr > tp["top_strike_prem"]:
            tp["top_strike_prem"] = pr
            tp["top_strike"] = f"${int(r['strike']) if float(r['strike']).is_integer() else r['strike']}{'C' if r['opt_type'] == 'CALL' else 'P'} {str(r['expiry'])[5:]}"

    hot_contracts = sorted(hot_map.values(), key=lambda x: -x["total_prem"])
    for hc in hot_contracts:
        hc["avg_price"] = round(hc["total_prem"] / max(1, hc["total_vol"] * 100), 2)
        hc["total_prem"] = round(hc["total_prem"], 0)

    ticker_pulse = []
    for tp in ticker_map.values():
        tot_t = tp["call_prem"] + tp["put_prem"]
        tp["net_prem"] = round(tp["call_prem"] - tp["put_prem"], 0)
        tp["total_prem"] = round(tot_t, 0)
        tp["call_prem"] = round(tp["call_prem"], 0)
        tp["put_prem"] = round(tp["put_prem"], 0)
        tp["call_pct"] = round((tp["call_prem"] / tot_t) * 100.0) if tot_t > 0 else 50
        ticker_pulse.append(tp)
    ticker_pulse.sort(key=lambda x: -x["total_prem"])

    call_prem = sum(r["premium"] for r in rows if r["opt_type"] == "CALL")
    put_prem = sum(r["premium"] for r in rows if r["opt_type"] == "PUT")
    whales = [r for r in rows if r.get("is_whale")]
    by_sym = {}
    for r in rows:
        by_sym[r["symbol"]] = by_sym.get(r["symbol"], 0.0) + r["premium"]
    top_sym = max(by_sym.items(), key=lambda kv: kv[1])[0] if by_sym else "—"

    chain_saved = db.get_setting("major_etf_chain_flow") or []
    chain_by_sym = {x.get("symbol"): x for x in chain_saved if isinstance(x, dict) and x.get("symbol")}
    major_summary = []
    summary_mode = "full_chain" if chain_by_sym else "sampled_prints"
    for sym in MAJOR_OPT_ETFS:
        sub = [r for r in rows if r["symbol"] == sym]
        if sym in chain_by_sym:
            entry = dict(chain_by_sym[sym])
            entry["sampled_prints"] = len(sub)
            major_summary.append(entry)
        else:
            c_p = sum(r["premium"] for r in sub if r["opt_type"] == "CALL")
            p_p = sum(r["premium"] for r in sub if r["opt_type"] == "PUT")
            tot = c_p + p_p
            call_pct = round((c_p / tot) * 100.0) if tot > 0 else 50
            major_summary.append({
                "symbol": sym,
                "mode": "sampled_prints",
                "contracts_scanned": len(sub),
                "call_vol": sum(int(r.get("volume") or 0) for r in sub if r["opt_type"] == "CALL"),
                "put_vol": sum(int(r.get("volume") or 0) for r in sub if r["opt_type"] == "PUT"),
                "vol_call_pct": call_pct,
                "vol_cp_ratio": round(c_p / max(1.0, p_p), 2) if p_p > 0 else 0.0,
                "call_prem": round(c_p, 0),
                "put_prem": round(p_p, 0),
                "total_prem": round(tot, 0),
                "call_pct": call_pct,
                "cp_ratio": round(c_p / max(1.0, p_p), 2) if p_p > 0 else (9.9 if c_p > 0 else 0.0),
                "print_count": len(sub),
                "sampled_prints": len(sub),
            })

    src = "live" if any(r.get("source") == "live" for r in rows) else "demo"
    return {
        "source": src,
        "summary_mode": summary_mode,
        "alpaca_configured": alpaca_client.is_configured(),
        "major_etfs": MAJOR_OPT_ETFS,
        "major_summary": major_summary,
        "total_call_prem": round(call_prem, 0),
        "total_put_prem": round(put_prem, 0),
        "cp_ratio": round(call_prem / max(1.0, put_prem), 2),
        "whale_count": len(whales),
        "sweep_count": sweep_count,
        "split_count": split_count,
        "top_symbol": top_sym,
        "hot_contracts": hot_contracts,
        "ticker_pulse": ticker_pulse,
        "etf_history": db.get_etf_flow_history(MAJOR_OPT_ETFS, limit=48),
        "prints": rows,
    }


def refresh_live_data():
    custom = db.get_custom_tickers()
    syms = list(all_symbols())
    for s in custom.keys():
        if s not in syms:
            syms.append(s)

    fetched = 0
    errors = []
    source_used = "yahoo_stooq"

    # 1. Preferred: Alpaca free batch API for US stocks/ETFs (zero 429s, ~1s!)
    if alpaca_client.is_configured():
        try:
            eq_syms = sorted(set(us_equity_etf_symbols() + [s for s in custom.keys() if not s.startswith("^")]))
            alpaca_bars = alpaca_client.fetch_batch_daily_bars(eq_syms)
            for s, rows in alpaca_bars.items():
                if rows:
                    db.save_bars(s, rows)
                    fetched += 1
            # Fetch full S&P 500 constituents strictly for Market Breadth (full history once, 15d on refresh)
            if SP500_SYMBOLS:
                existing_counts = {}
                try:
                    existing_map = db.get_all_bars_map()
                    existing_counts = {s: len(v) for s, v in existing_map.items()}
                except Exception:
                    existing_counts = {}
                eq_set = set(eq_syms)
                sp_need_full = [s for s in SP500_SYMBOLS if s not in eq_set and existing_counts.get(s, 0) < 200]
                sp_need_inc = [s for s in SP500_SYMBOLS if s not in eq_set and existing_counts.get(s, 0) >= 200]
                if sp_need_full:
                    sp_full_bars = alpaca_client.fetch_batch_daily_bars(sp_need_full, days=400)
                    for s, rows in sp_full_bars.items():
                        if rows:
                            db.save_bars(s, rows)
                            fetched += 1
                if sp_need_inc:
                    sp_inc_bars = alpaca_client.fetch_batch_daily_bars(sp_need_inc, days=15)
                    for s, rows in sp_inc_bars.items():
                        if rows:
                            db.save_bars(s, rows)
                            fetched += 1
            source_used = "alpaca+yahoo"
        except Exception as exc:
            errors.append(f"alpaca: {exc}")

        # Always refresh non-US-equity symbols (^GSPC, ^VIX, ^VIX3M, ^TNX, DXY, Crypto, Futures)
        non_eq_syms = [s for s in syms if s.startswith("^") or "=" in s or "-USD" in s or ".NYB" in s]
        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
            fut_map = {ex.submit(fetch_yahoo_bars, s, "1y"): s for s in non_eq_syms}
            for fut in concurrent.futures.as_completed(fut_map):
                sym = fut_map[fut]
                try:
                    rows = fut.result()
                    if rows:
                        db.save_bars(sym, rows)
                        fetched += 1
                    else:
                        errors.append(f"{sym}: empty")
                except Exception as exc:
                    errors.append(f"{sym}: {exc}")

        # 15m delayed OPRA unusual options flow scan
        try:
            spot_map = {}
            for s in OPTIONS_SCAN_SYMBOLS:
                b = db.get_bars(s, limit=2)
                if b:
                    spot_map[s] = b[-1]["close"]
            chain_summary = alpaca_client.fetch_full_chain_etf_summary(MAJOR_OPT_ETFS, spot_map=spot_map)
            if chain_summary:
                db.set_setting("major_etf_chain_flow", chain_summary)
                db.append_etf_flow_history(chain_summary)
            opt_rows = alpaca_client.fetch_unusual_options_flow(OPTIONS_SCAN_SYMBOLS, spot_map=spot_map, major_etfs=MAJOR_OPT_ETFS)
            if opt_rows:
                db.replace_options_flow("live", opt_rows)
                db.replace_options_flow("demo", [])
        except Exception as exc:
            errors.append(f"options: {exc}")
    else:
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ex:
            fut_map = {ex.submit(fetch_yahoo_bars, s, "1y"): s for s in syms}
            for fut in concurrent.futures.as_completed(fut_map):
                sym = fut_map[fut]
                try:
                    rows = fut.result()
                    if rows:
                        db.save_bars(sym, rows)
                        fetched += 1
                except Exception as exc:
                    errors.append(f"{sym}: {exc}")

    # Live prediction market odds
    poly = fetch_polymarket_fed_odds()
    kalshi = fetch_kalshi_fed_odds()
    demo_odds = demo_rate_odds()
    odds = {
        "polymarket": poly or demo_odds["polymarket"],
        "kalshi": kalshi or demo_odds["kalshi"],
    }
    db.set_setting("rate_odds", odds)

    # Live weekly catalysts (merge macro + keep earnings/buybacks notes!)
    wd = upcoming_week_dates()
    macro_events = fetch_week_macro_calendar()
    earn_events = fetch_week_earnings_calendar(wd)
    live_cats = macro_events + earn_events
    if live_cats:
        db.replace_catalysts_by_source("live", live_cats)
        # Keep baseline earnings/buybacks ONLY on days that lack live earnings
        if not earn_events:
            existing_demo = [r for r in db.list_catalysts() if r.get("source") == "demo" and r.get("kind") in ("earnings", "buyback")]
            if not existing_demo:
                seed_demo_catalysts_if_empty()

    # Auto-pull latest CPI / Core CPI / PCE / Core PCE from public FRED CSV (zero key needed!)
    inf_live = False
    try:
        inf_cfg = fetch_auto_inflation_config()
        inf_live = bool(inf_cfg)
    except Exception:
        pass

    if fetched > 0:
        db.set_setting("data_mode", {"mode": "live", "source": source_used, "refreshed_at": time.time(), "fetched_count": fetched, "error_count": len(errors)})

    return {
        "fetched": fetched,
        "total": len(syms),
        "source": source_used,
        "errors": errors[:12],
        "polymarket_live": bool(poly),
        "kalshi_live": bool(kalshi),
        "inflation_live": inf_live,
        "catalysts_live": len(live_cats),
        "options_live": len([r for r in db.list_options_flow() if r.get("source") == "live"]),
    }


def seed_demo_snapshot_if_empty():
    if db.get_bars("SPY", limit=5):
        return False

    rng = random.Random(20261220)
    today = datetime.date(2026, 12, 18)
    dates = []
    d = today
    while len(dates) < 275:
        if d.weekday() < 5:
            dates.append(d.strftime("%Y-%m-%d"))
        d -= datetime.timedelta(days=1)
    dates.reverse()

    # Curated drifts so the demo snapshot showcases realistic sector rotation & a live FTD watch on ^IXIC
    profile = {
        "SPY": (650, 0.0005, 0.009, 68_000_000),
        "QQQ": (595, 0.0006, 0.012, 48_000_000),
        "IWM": (245, 0.0003, 0.013, 31_000_000),
        "^IXIC": (19800, 0.00055, 0.012, 6_200_000_000),
        "EWY": (78, 0.0004, 0.015, 6_500_000),
        "^VIX": (17.5, -0.0003, 0.055, 1),
        "^VIX3M": (19.6, -0.0001, 0.032, 1),
        "HYG": (79.5, 0.0001, 0.004, 24_000_000),
        "LQD": (110.2, 0.00005, 0.0045, 18_000_000),
        "RSP": (182, 0.00025, 0.009, 9_500_000),
        "TLT": (91, -0.0001, 0.009, 32_000_000),
        "^TNX": (4.22, 0.0001, 0.012, 1),
        "UUP": (29.1, 0.00008, 0.005, 3_500_000),
        "DX-Y.NYB": (106.2, 0.00008, 0.0045, 1),
        "GC=F": (2710, 0.00045, 0.011, 180_000),
        "SI=F": (31.5, 0.0005, 0.022, 95_000),
        "CL=F": (70.4, 0.0002, 0.021, 310_000),
        "NQ=F": (21900, 0.0006, 0.013, 520_000),
        "ETH-USD": (3350, 0.0007, 0.032, 16_000_000_000),
        "ZEC-USD": (64.0, 0.0014, 0.042, 420_000_000),
        "^GSPC": (6020, 0.0005, 0.009, 3_800_000_000),
        "EEM": (44.0, 0.0003, 0.012, 24_000_000),
        "QQQE": (94.0, 0.0004, 0.011, 1_400_000),
        "GLD": (258, 0.0004, 0.009, 10_000_000),
        "BTC-USD": (92000, 0.0009, 0.028, 36_000_000_000),
        # Felipe's exact 18 Thematic ETFs
        "CIBR": (66, 0.0014, 0.016, 4_200_000),
        "SMH": (268, 0.0012, 0.021, 9_500_000),
        "NCLD": (42, 0.0016, 0.022, 2_800_000),
        "DRAM": (54, 0.0013, 0.021, 1_900_000),
        "LYTE": (38, 0.0015, 0.023, 2_100_000),
        "MAGS": (56, 0.0011, 0.015, 5_800_000),
        "NASA": (34, 0.0012, 0.019, 1_600_000),
        "NLR": (96, 0.0009, 0.022, 2_400_000),
        "SKYY": (118, 0.0010, 0.016, 1_800_000),
        "GNOM": (14, -0.0003, 0.020, 750_000),
        "SOXL": (34, 0.0021, 0.052, 68_000_000),
        "SOXS": (21, -0.0022, 0.052, 42_000_000),
        "WGMI": (28, 0.0018, 0.036, 5_100_000),
        "IGV": (98, 0.0010, 0.016, 6_400_000),
        "XOP": (136, 0.0005, 0.019, 3_800_000),
        "XRT": (81, 0.0004, 0.014, 4_200_000),
        "KRE": (63, 0.0005, 0.016, 9_500_000),
        "QTUM": (82, 0.0008, 0.026, 950_000),
        "XBI": (96, -0.0002, 0.018, 7_200_000),
        "GDX": (41, 0.0005, 0.020, 16_000_000),
        "BOTZ": (34, 0.0006, 0.015, 1_100_000),
        "KWEB": (32, -0.0003, 0.022, 19_000_000),
    }

    theme_bias = {
        "Cybersecurity": 0.0015,
        "Semiconductors": 0.0011,
        "Neo-Cloud & AI Servers": 0.0014,
        "Photonics & Optical": 0.0012,
        "Bitcoin Miners": 0.0016,
        "Memory & Storage": 0.0009,
        "Software & Cloud": 0.0009,
        "Nuclear & AI Power": 0.0006,
        "Aerospace & Defense": 0.0008,
        "Digital Assets": 0.0010,
        "Solar Energy": -0.0009,
        "China Internet": -0.0005,
        "Biotechnology": -0.0002,
    }

    m_map = meta_map()
    for sym in all_symbols():
        meta = m_map.get(sym.upper(), {})
        if sym in profile:
            start, drift, vol, base_v = profile[sym]
        else:
            t_b = theme_bias.get(meta.get("theme", ""), 0.00025)
            start = rng.uniform(22, 390)
            drift = t_b + rng.uniform(-0.0009, 0.0009)
            vol = rng.uniform(0.014, 0.036)
            base_v = rng.uniform(2_000_000, 32_000_000)

        p = start
        rows = []
        n = len(dates)
        for idx, dt in enumerate(dates):
            shock = rng.gauss(drift, vol)
            # Carve a realistic pullback + Day 1 undercut + Day 5 FTD on ^IXIC / QQQ / SPY
            if sym in ("^IXIC", "^GSPC", "QQQ", "SPY"):
                if n - 18 <= idx <= n - 7:
                    shock = -abs(rng.gauss(0.006, 0.004))
                elif idx == n - 6:
                    # Day 1 green reversal
                    shock = abs(rng.gauss(0.008, 0.002))
                elif n - 5 <= idx <= n - 2:
                    shock = rng.gauss(0.004, 0.003)
                elif idx == n - 1:
                    # Day 6 FTD trigger! >= +1.25% on higher volume
                    shock = 0.0185 if sym == "^IXIC" else (0.0157 if sym == "QQQ" else 0.0132)
            elif sym == "CIBR" and idx == n - 1:
                shock = 0.0488
            elif sym == "WGMI" and idx == n - 1:
                shock = 0.0570
            elif sym == "NCLD" and idx == n - 1:
                shock = 0.0412
            elif sym == "LYTE" and idx == n - 1:
                shock = 0.0365
            elif sym == "DRAM" and idx == n - 1:
                shock = 0.0324
            elif sym == "SOXL" and idx == n - 1:
                shock = 0.0685
            elif sym == "SOXS" and idx == n - 1:
                shock = -0.0692
            elif sym == "IGV" and idx == n - 1:
                shock = 0.0319
            elif sym == "NASA" and idx == n - 1:
                shock = 0.0245
            elif sym == "SMH" and idx == n - 1:
                shock = 0.0232
            elif sym == "GNOM" and idx == n - 1:
                shock = -0.0184
            elif sym == "CBRS" and idx == n - 1:
                shock = 0.0796

            o = p * (1.0 + rng.gauss(0, vol * 0.25))
            c = max(1.0, p * (1.0 + shock))
            h = max(o, c) * (1.0 + abs(rng.gauss(0, vol * 0.35)))
            l = min(o, c) * (1.0 - abs(rng.gauss(0, vol * 0.35)))
            v_mult = 1.48 if (sym in ("^IXIC", "QQQ", "SPY", "CIBR", "WGMI", "AIQ") and idx == n - 1) else max(0.45, rng.gauss(1.0, 0.28))
            if sym in ("^IXIC", "QQQ", "SPY") and idx == n - 2:
                v_mult = 0.88
            rows.append({
                "dt": dt,
                "open": round(o, 2),
                "high": round(h, 2),
                "low": round(l, 2),
                "close": round(c, 2),
                "volume": round(base_v * v_mult, 0),
            })
            p = c
        db.save_bars(sym, rows)

    db.set_setting("rate_odds", demo_rate_odds())
    db.set_setting("data_mode", {"mode": "demo", "refreshed_at": time.time(), "fetched_count": len(all_symbols()), "error_count": 0})
    return True


# ---------------------------------------------------------------------------
# Unified Dashboard Payload
# ---------------------------------------------------------------------------

def build_dashboard_payload():
    bars_map = db.get_all_bars_map()
    custom = db.get_custom_tickers()

    # Compute sector 1D changes first so stocks inherit Sector%
    sector_chg_map = {}
    sectors = []
    for item in SECTOR_ETFS:
        sym = item["symbol"]
        m = compute_metrics(sym, bars_map.get(sym, []), custom_row=custom.get(sym))
        if m:
            m["leaders"] = item["leaders"]
            sector_chg_map[sym] = m["chg_1d"]
            sectors.append(m)

    indices = []
    for item in FTD_UNIVERSE + INDEX_UNIVERSE:
        sym = item["symbol"]
        m = compute_metrics(sym, bars_map.get(sym, []), sector_chg_map=sector_chg_map, custom_row=custom.get(sym))
        if m:
            indices.append(m)

    breadth_etfs = []
    for item in BREADTH_ETFS:
        sym = item["symbol"]
        m = compute_metrics(sym, bars_map.get(sym, []), sector_chg_map=sector_chg_map, custom_row=custom.get(sym))
        if m:
            breadth_etfs.append(m)

    macro = []
    macro_map = {}
    for item in METRICS_UNIVERSE:
        sym = item["symbol"]
        m = compute_metrics(sym, bars_map.get(sym, []), sector_chg_map=sector_chg_map, custom_row=custom.get(sym))
        if m:
            m["group"] = item["group"]
            macro.append(m)
            macro_map[sym] = m

    commodities = []
    for item in COMMODITIES_UNIVERSE:
        sym = item["symbol"]
        m = compute_metrics(sym, bars_map.get(sym, []), sector_chg_map=sector_chg_map, custom_row=custom.get(sym))
        if m:
            m["group"] = item["group"]
            commodities.append(m)

    # Stock universe + any custom tickers not already in stock universe
    stock_metrics = []
    stock_map = {}
    seen_stocks = set()
    for item in STOCK_UNIVERSE:
        sym = item["symbol"]
        seen_stocks.add(sym)
        m = compute_metrics(sym, bars_map.get(sym, []), sector_chg_map=sector_chg_map, custom_row=custom.get(sym))
        if m:
            stock_metrics.append(m)
            stock_map[sym] = m

    custom_only_thematics = []
    for sym, crow in custom.items():
        if sym in seen_stocks or sym in {x["symbol"] for x in SECTOR_ETFS + THEMATIC_ETFS + INDEX_UNIVERSE + FTD_UNIVERSE + BREADTH_ETFS + METRICS_UNIVERSE + COMMODITIES_UNIVERSE}:
            continue
        m = compute_metrics(sym, bars_map.get(sym, []), sector_chg_map=sector_chg_map, custom_row=crow)
        if m:
            stock_metrics.append(m)
            stock_map[sym] = m
            if crow.get("category") == "thematic":
                custom_only_thematics.append(m)

    # Thematic ETFs + Hottest Themes peer-group heat
    thematics = []
    for item in THEMATIC_ETFS:
        sym = item["symbol"]
        m = compute_metrics(sym, bars_map.get(sym, []), sector_chg_map=sector_chg_map, custom_row=custom.get(sym))
        if not m:
            continue
        peers = []
        stage2_peers = 0
        for p_sym in item["leaders"]:
            pm = stock_map.get(p_sym) or compute_metrics(p_sym, bars_map.get(p_sym, []), sector_chg_map=sector_chg_map, custom_row=custom.get(p_sym))
            if pm:
                if pm.get("stage") == 2:
                    stage2_peers += 1
                peers.append({
                    "symbol": pm["symbol"],
                    "tv": pm["tv"],
                    "price": pm["price"],
                    "chg_1d": pm["chg_1d"],
                    "chg_1w": pm["chg_1w"],
                    "rvol": pm["rvol"],
                    "dollar_vol_m": pm.get("dollar_vol_m") or 0.0,
                    "adr_pct": pm["adr_pct"],
                    "above_200": pm["above_200"],
                    "rs_rating": pm.get("rs_rating"),
                })
        # Rank Top 5 by liquidity + best-acting performance today/week
        peers.sort(key=lambda p: (p["chg_1d"] * 1.4 + p["chg_1w"] * 0.45 + min(3.0, math.log10(max(1.0, p["dollar_vol_m"])))), reverse=True)
        peers = peers[:5]
        for idx_p, p in enumerate(peers):
            p["is_best"] = idx_p == 0
        avg_leader_1d = round(sum(p["chg_1d"] for p in peers) / len(peers), 2) if peers else m["chg_1d"]
        # Composite theme heat score (ranks hottest themes right now)
        heat_score = round(
            m["chg_1d"] * 3.0 + m["chg_1w"] * 1.4 + m["chg_1m"] * 0.45 + avg_leader_1d * 2.0 + (stage2_peers / max(1, len(peers))) * 18.0,
            1,
        )
        m["theme_label"] = item["theme"]
        m["thesis"] = item["thesis"]
        m["leaders"] = peers
        m["stage2_ratio"] = f"{stage2_peers}/{len(peers)}"
        m["stage2_pct"] = round((stage2_peers / len(peers)) * 100.0) if peers else 0
        m["heat_score"] = heat_score
        m["is_custom"] = False
        thematics.append(m)

    for cm in custom_only_thematics:
        cm["theme_label"] = cm.get("theme") or "Custom TradingView"
        cm["thesis"] = "Imported from your TradingView watchlist / Deepvue CSV."
        cm["leaders"] = []
        cm["stage2_ratio"] = "—"
        cm["stage2_pct"] = 100 if cm.get("stage") == 2 else 0
        cm["heat_score"] = round(cm["chg_1d"] * 3.0 + cm["chg_1w"] * 1.5, 1)
        cm["is_custom"] = True
        thematics.append(cm)

    sectors.sort(key=lambda x: -x["chg_1d"])
    thematics.sort(key=lambda x: -x["chg_1d"])
    hottest_themes = sorted(thematics, key=lambda x: -x["heat_score"])

    sp500_breadth_items = []
    if SP500_SYMBOLS:
        for s in SP500_SYMBOLS:
            item_b = compute_breadth_item(bars_map.get(s), symbol=s)
            if item_b:
                sp500_breadth_items.append(item_b)
    if len(sp500_breadth_items) >= 350:
        breadth = compute_breadth(sp500_breadth_items, override=db.get_setting("breadth_override"), universe_label="S&P 500")
    else:
        breadth = compute_breadth(stock_metrics, override=db.get_setting("breadth_override"), universe_label="Watchlist")
    inflation = compute_inflation_heat(db.get_inflation_config())
    rate_odds = db.get_setting("rate_odds") or demo_rate_odds()
    regime = compute_regime(macro_map, inflation, rate_odds, breadth)

    ftd = {
        "primary": evaluate_ftd("ONEQ", bars_map.get("ONEQ", [])),
        "secondary": [],
    }

    movers = sorted(stock_metrics, key=lambda x: -abs(x["chg_1d"]))
    data_mode = db.get_setting("data_mode") or {"mode": "demo", "refreshed_at": time.time()}

    return {
        "data_mode": data_mode,
        "indices": indices,
        "breadth_etfs": breadth_etfs,
        "macro": macro,
        "commodities": commodities,
        "sectors": sectors,
        "thematics": thematics,
        "hottest_themes": hottest_themes[:12],
        "breadth": breadth,
        "regime": regime,
        "ftd": ftd,
        "catalysts": build_week_catalysts_payload(),
        "options_flow": build_options_payload(),
        "movers": movers,
        "alerts": db.list_tv_alerts(limit=30),
        "custom_count": len(custom),
        "tv_map": tv_symbol_map(),
    }
