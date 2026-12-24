"""SQLite persistence layer for FlowPulse."""

import json
import sqlite3
import threading
import time
from config import DB_PATH, DEFAULT_INFLATION_CONFIG

_lock = threading.Lock()


def _connect():
    conn = sqlite3.connect(DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with _lock:
        conn = _connect()
        try:
            conn.executescript(
                """
                PRAGMA journal_mode=WAL;

                CREATE TABLE IF NOT EXISTS bars (
                    symbol TEXT NOT NULL,
                    dt TEXT NOT NULL,
                    open REAL NOT NULL,
                    high REAL NOT NULL,
                    low REAL NOT NULL,
                    close REAL NOT NULL,
                    volume REAL NOT NULL,
                    PRIMARY KEY (symbol, dt)
                );

                CREATE TABLE IF NOT EXISTS custom_tickers (
                    symbol TEXT PRIMARY KEY,
                    name TEXT,
                    theme TEXT,
                    category TEXT DEFAULT 'thematic',
                    tv_symbol TEXT,
                    rs_rating REAL,
                    as_rating TEXT,
                    stage TEXT,
                    chg_1d REAL,
                    rvol REAL,
                    price REAL,
                    net_flow_m REAL,
                    notes TEXT,
                    source TEXT DEFAULT 'import',
                    updated_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS tv_alerts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    symbol TEXT NOT NULL,
                    action TEXT,
                    signal TEXT,
                    price REAL,
                    timeframe TEXT,
                    message TEXT,
                    received_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value_json TEXT NOT NULL,
                    updated_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS catalysts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    dt TEXT NOT NULL,
                    time_et TEXT,
                    kind TEXT NOT NULL,
                    title TEXT NOT NULL,
                    symbol TEXT,
                    impact TEXT DEFAULT 'medium',
                    detail TEXT,
                    source TEXT DEFAULT 'demo',
                    created_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS options_flow (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    symbol TEXT NOT NULL,
                    contract TEXT NOT NULL,
                    opt_type TEXT NOT NULL,
                    strike REAL NOT NULL,
                    expiry TEXT NOT NULL,
                    price REAL NOT NULL,
                    volume INTEGER NOT NULL,
                    open_interest INTEGER NOT NULL,
                    vol_oi REAL NOT NULL,
                    premium REAL NOT NULL,
                    spot_price REAL,
                    otm_pct REAL,
                    sentiment TEXT,
                    side_note TEXT,
                    is_whale INTEGER DEFAULT 0,
                    seen_at TEXT,
                    source TEXT DEFAULT 'demo',
                    created_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS etf_flow_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ts REAL NOT NULL,
                    label_et TEXT NOT NULL,
                    symbol TEXT NOT NULL,
                    call_prem REAL NOT NULL,
                    put_prem REAL NOT NULL,
                    net_prem REAL NOT NULL,
                    call_vol INTEGER NOT NULL,
                    put_vol INTEGER NOT NULL,
                    vol_cp_ratio REAL NOT NULL,
                    contracts_scanned INTEGER NOT NULL,
                    spot REAL DEFAULT 0
                );
                CREATE INDEX IF NOT EXISTS idx_etf_flow_sym_ts ON etf_flow_history(symbol, ts);
                """
            )
            conn.commit()
        finally:
            conn.close()


def save_bars(symbol, rows):
    if not rows:
        return
    with _lock:
        conn = _connect()
        try:
            conn.executemany(
                """
                INSERT INTO bars (symbol, dt, open, high, low, close, volume)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(symbol, dt) DO UPDATE SET
                    open=excluded.open,
                    high=excluded.high,
                    low=excluded.low,
                    close=excluded.close,
                    volume=excluded.volume
                """,
                [
                    (
                        symbol.upper(),
                        r["dt"],
                        float(r["open"]),
                        float(r["high"]),
                        float(r["low"]),
                        float(r["close"]),
                        float(r["volume"]),
                    )
                    for r in rows
                ],
            )
            conn.commit()
        finally:
            conn.close()


def get_bars(symbol, limit=300):
    conn = _connect()
    try:
        rows = conn.execute(
            """
            SELECT dt, open, high, low, close, volume
            FROM bars
            WHERE symbol = ?
            ORDER BY dt ASC
            """,
            (symbol.upper(),),
        ).fetchall()
        out = [dict(r) for r in rows]
        return out[-limit:] if limit else out
    finally:
        conn.close()


def get_all_bars_map():
    conn = _connect()
    try:
        rows = conn.execute(
            "SELECT symbol, dt, open, high, low, close, volume FROM bars ORDER BY symbol ASC, dt ASC"
        ).fetchall()
        out = {}
        for r in rows:
            sym = r["symbol"]
            out.setdefault(sym, []).append(
                {
                    "dt": r["dt"],
                    "open": r["open"],
                    "high": r["high"],
                    "low": r["low"],
                    "close": r["close"],
                    "volume": r["volume"],
                }
            )
        return out
    finally:
        conn.close()


def upsert_custom_tickers(rows, source="import", default_category="thematic"):
    if not rows:
        return 0
    now = time.time()
    with _lock:
        conn = _connect()
        try:
            for r in rows:
                sym = (r.get("symbol") or "").upper().strip()
                if not sym:
                    continue
                conn.execute(
                    """
                    INSERT INTO custom_tickers (
                        symbol, name, theme, category, tv_symbol,
                        rs_rating, as_rating, stage, chg_1d, rvol, price,
                        net_flow_m, notes, source, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(symbol) DO UPDATE SET
                        name = COALESCE(NULLIF(excluded.name, ''), custom_tickers.name),
                        theme = COALESCE(NULLIF(excluded.theme, ''), custom_tickers.theme),
                        category = COALESCE(NULLIF(excluded.category, ''), custom_tickers.category),
                        tv_symbol = COALESCE(NULLIF(excluded.tv_symbol, ''), custom_tickers.tv_symbol),
                        rs_rating = COALESCE(excluded.rs_rating, custom_tickers.rs_rating),
                        as_rating = COALESCE(NULLIF(excluded.as_rating, ''), custom_tickers.as_rating),
                        stage = COALESCE(NULLIF(excluded.stage, ''), custom_tickers.stage),
                        chg_1d = COALESCE(excluded.chg_1d, custom_tickers.chg_1d),
                        rvol = COALESCE(excluded.rvol, custom_tickers.rvol),
                        price = COALESCE(excluded.price, custom_tickers.price),
                        net_flow_m = COALESCE(excluded.net_flow_m, custom_tickers.net_flow_m),
                        notes = COALESCE(NULLIF(excluded.notes, ''), custom_tickers.notes),
                        source = excluded.source,
                        updated_at = excluded.updated_at
                    """,
                    (
                        sym,
                        r.get("name"),
                        r.get("theme"),
                        r.get("category") or default_category,
                        r.get("tv_symbol"),
                        r.get("rs_rating"),
                        r.get("as_rating"),
                        r.get("stage"),
                        r.get("chg_1d"),
                        r.get("rvol"),
                        r.get("price"),
                        r.get("net_flow_m"),
                        r.get("notes"),
                        source,
                        now,
                    ),
                )
            conn.commit()
            return len(rows)
        finally:
            conn.close()


def get_custom_tickers():
    conn = _connect()
    try:
        rows = conn.execute("SELECT * FROM custom_tickers ORDER BY updated_at DESC").fetchall()
        return {r["symbol"]: dict(r) for r in rows}
    finally:
        conn.close()


def delete_custom_ticker(symbol):
    with _lock:
        conn = _connect()
        try:
            conn.execute("DELETE FROM custom_tickers WHERE symbol = ?", (symbol.upper(),))
            conn.commit()
        finally:
            conn.close()


def add_tv_alert(payload):
    now = time.time()
    with _lock:
        conn = _connect()
        try:
            cur = conn.execute(
                """
                INSERT INTO tv_alerts (symbol, action, signal, price, timeframe, message, received_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    (payload.get("symbol") or "UNKNOWN").upper(),
                    payload.get("action") or "alert",
                    payload.get("signal") or "",
                    payload.get("price"),
                    payload.get("timeframe") or "",
                    payload.get("message") or "",
                    now,
                ),
            )
            conn.commit()
            return {
                "id": cur.lastrowid,
                "symbol": (payload.get("symbol") or "UNKNOWN").upper(),
                "action": payload.get("action") or "alert",
                "signal": payload.get("signal") or "",
                "price": payload.get("price"),
                "timeframe": payload.get("timeframe") or "",
                "message": payload.get("message") or "",
                "received_at": now,
            }
        finally:
            conn.close()


def list_tv_alerts(limit=40):
    conn = _connect()
    try:
        rows = conn.execute(
            "SELECT * FROM tv_alerts ORDER BY received_at DESC LIMIT ?", (int(limit),)
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def set_setting(key, value):
    now = time.time()
    with _lock:
        conn = _connect()
        try:
            conn.execute(
                """
                INSERT INTO settings (key, value_json, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET
                    value_json=excluded.value_json,
                    updated_at=excluded.updated_at
                """,
                (key, json.dumps(value), now),
            )
            conn.commit()
        finally:
            conn.close()


def get_setting(key, default=None):
    conn = _connect()
    try:
        row = conn.execute("SELECT value_json FROM settings WHERE key = ?", (key,)).fetchone()
        if not row:
            return default
        return json.loads(row["value_json"])
    finally:
        conn.close()


def get_inflation_config():
    saved = get_setting("inflation_config")
    if isinstance(saved, dict):
        merged = dict(DEFAULT_INFLATION_CONFIG)
        merged.update(saved)
        return merged
    return dict(DEFAULT_INFLATION_CONFIG)


def list_catalysts(start_dt=None, end_dt=None):
    conn = _connect()
    try:
        if start_dt and end_dt:
            rows = conn.execute(
                "SELECT * FROM catalysts WHERE dt >= ? AND dt <= ? ORDER BY dt ASC, kind DESC, time_et ASC",
                (start_dt, end_dt),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM catalysts ORDER BY dt ASC, kind DESC, time_et ASC"
            ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def replace_catalysts_by_source(source, rows):
    now = time.time()
    with _lock:
        conn = _connect()
        try:
            conn.execute("DELETE FROM catalysts WHERE source = ?", (source,))
            if rows:
                conn.executemany(
                    """
                    INSERT INTO catalysts (dt, time_et, kind, title, symbol, impact, detail, source, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    [
                        (
                            r["dt"],
                            r.get("time_et") or "",
                            r.get("kind") or "macro",
                            r["title"],
                            (r.get("symbol") or "").upper() or None,
                            r.get("impact") or "medium",
                            r.get("detail") or "",
                            source,
                            now,
                        )
                        for r in rows
                    ],
                )
            conn.commit()
        finally:
            conn.close()


def add_catalyst(row):
    now = time.time()
    with _lock:
        conn = _connect()
        try:
            cur = conn.execute(
                """
                INSERT INTO catalysts (dt, time_et, kind, title, symbol, impact, detail, source, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, 'custom', ?)
                """,
                (
                    row["dt"],
                    row.get("time_et") or "TBD",
                    row.get("kind") or "event",
                    row["title"],
                    (row.get("symbol") or "").upper() or None,
                    row.get("impact") or "medium",
                    row.get("detail") or "",
                    now,
                ),
            )
            conn.commit()
            return cur.lastrowid
        finally:
            conn.close()


def delete_catalyst(item_id):
    with _lock:
        conn = _connect()
        try:
            conn.execute("DELETE FROM catalysts WHERE id = ?", (int(item_id),))
            conn.commit()
        finally:
            conn.close()


def replace_options_flow(source, rows):
    now = time.time()
    with _lock:
        conn = _connect()
        try:
            conn.execute("DELETE FROM options_flow WHERE source = ?", (source,))
            if rows:
                conn.executemany(
                    """
                    INSERT INTO options_flow (
                        symbol, contract, opt_type, strike, expiry, price,
                        volume, open_interest, vol_oi, premium, spot_price,
                        otm_pct, sentiment, side_note, is_whale, seen_at, source, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    [
                        (
                            r["symbol"].upper(),
                            r["contract"],
                            r["opt_type"],
                            float(r["strike"]),
                            r["expiry"],
                            float(r["price"]),
                            int(r["volume"]),
                            int(r["open_interest"]),
                            float(r["vol_oi"]),
                            float(r["premium"]),
                            float(r.get("spot_price") or 0),
                            float(r.get("otm_pct") or 0),
                            r.get("sentiment") or "Neutral",
                            r.get("side_note") or "",
                            1 if r.get("is_whale") else 0,
                            r.get("seen_at") or "",
                            source,
                            now,
                        )
                        for r in rows
                    ],
                )
            conn.commit()
        finally:
            conn.close()


def list_options_flow(limit=80):
    conn = _connect()
    try:
        rows = conn.execute(
            "SELECT * FROM options_flow ORDER BY premium DESC LIMIT ?", (int(limit),)
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def append_etf_flow_history(entries):
    """Append full-chain ETF Call/Put snapshot points (1 per refresh cycle)."""
    if not entries:
        return
    import datetime
    now = time.time()
    dt_et = datetime.datetime.utcnow() - datetime.timedelta(hours=5)
    label_et = dt_et.strftime("%m/%d %H:%M")
    with _lock:
        conn = _connect()
        try:
            # Skip duplicate inserts within the same 10-minute window for identical totals
            for e in entries:
                sym = str(e.get("symbol") or "").upper()
                if not sym:
                    continue
                last = conn.execute(
                    "SELECT ts, call_prem, put_prem FROM etf_flow_history WHERE symbol = ? ORDER BY ts DESC LIMIT 1",
                    (sym,),
                ).fetchone()
                c_p = float(e.get("call_prem") or 0)
                p_p = float(e.get("put_prem") or 0)
                if last and (now - float(last["ts"])) < 600 and abs(float(last["call_prem"]) - c_p) < 1 and abs(float(last["put_prem"]) - p_p) < 1:
                    continue
                conn.execute(
                    """
                    INSERT INTO etf_flow_history (
                        ts, label_et, symbol, call_prem, put_prem, net_prem,
                        call_vol, put_vol, vol_cp_ratio, contracts_scanned, spot
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        now,
                        label_et,
                        sym,
                        c_p,
                        p_p,
                        c_p - p_p,
                        int(e.get("call_vol") or 0),
                        int(e.get("put_vol") or 0),
                        float(e.get("vol_cp_ratio") or 0),
                        int(e.get("contracts_scanned") or 0),
                        float(e.get("spot") or 0),
                    ),
                )
            conn.commit()
        finally:
            conn.close()


def get_etf_flow_history(symbols=None, limit=48):
    conn = _connect()
    try:
        out = {}
        syms = [s.upper() for s in (symbols or [])]
        if not syms:
            syms = [r[0] for r in conn.execute("SELECT DISTINCT symbol FROM etf_flow_history").fetchall()]
        for sym in syms:
            rows = conn.execute(
                "SELECT ts, label_et, call_prem, put_prem, net_prem, call_vol, put_vol, vol_cp_ratio, contracts_scanned, spot FROM etf_flow_history WHERE symbol = ? ORDER BY ts DESC LIMIT ?",
                (sym, int(limit)),
            ).fetchall()
            out[sym] = [dict(r) for r in reversed(rows)]
        return out
    finally:
        conn.close()
