"""TradingView watchlist & Deepvue CSV/TSV parser and exporter."""

import csv
import io
import re

HEADER_ALIASES = {
    "symbol": ["symbol", "ticker", "sym", "code"],
    "name": ["name", "company", "description", "security"],
    "theme": ["theme", "group", "sector", "industry", "subtheme", "category"],
    "rs_rating": ["rs", "rs rating", "rs_rating", "dv rs", "relative strength", "rsrank"],
    "as_rating": ["as", "as rating", "as_rating", "a/d", "ad", "acc/dist", "dv as"],
    "stage": ["stage", "trend", "status", "setup"],
    "chg_1d": ["chg%", "chg %", "% chg", "change%", "change %", "1d%", "1d %", "perf day", "chg_1d"],
    "rvol": ["rvol", "rel vol", "relative volume", "vol ratio", "rvol20"],
    "price": ["price", "last", "close", "px"],
    "net_flow_m": ["net flow", "net flow ($m)", "flow ($m)", "flow_m", "etf flow", "net_flow_m", "inflow ($m)"],
    "notes": ["notes", "note", "comment", "comments", "catalyst"],
}


def clean_symbol(raw):
    if not raw:
        return ""
    s = str(raw).strip().upper().lstrip("$")
    if ":" in s:
        s = s.split(":")[-1].strip()
    return re.sub(r"[^A-Z0-9.\-^]", "", s)


def extract_tv_symbol(raw):
    if not raw:
        return ""
    s = str(raw).strip().upper().lstrip("$")
    if ":" in s and not s.startswith("###"):
        ex, sym = s.split(":", 1)
        sym = re.sub(r"[^A-Z0-9.\-^]", "", sym)
        return f"{ex}:{sym}" if sym else ""
    return ""


def _parse_float(val):
    if val is None:
        return None
    s = str(val).strip()
    if not s or s.lower() in {"-", "--", "n/a", "na", "null", "none"}:
        return None
    s = s.replace(",", "").replace("$", "").replace("%", "").replace("+", "").replace("x", "").replace("X", "")
    mult = 1.0
    if s.endswith(("B", "b")):
        mult = 1000.0
        s = s[:-1]
    elif s.endswith(("M", "m")):
        s = s[:-1]
    try:
        return round(float(s) * mult, 3)
    except ValueError:
        return None


def _match_header(header):
    norm = re.sub(r"\s+", " ", header.strip().lower().replace("_", " "))
    for field, aliases in HEADER_ALIASES.items():
        if norm in aliases:
            return field
    for field, aliases in HEADER_ALIASES.items():
        for alias in aliases:
            if alias in norm and len(alias) >= 4:
                return field
    return None


def parse_import_text(text, default_category="thematic"):
    """Parse TradingView exported watchlist (.txt with ###Section headers),
    CSV/TSV from Deepvue, or plain comma/newline ticker lists.
    """
    text = (text or "").strip()
    if not text:
        return [], "empty"

    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    first = lines[0]

    # 1. Try tabular CSV / TSV / semicolon with headers
    delimiter = "\t" if "\t" in first else (";" if ";" in first else ("," if "," in first else None))
    if delimiter and len(lines) >= 2 and not first.startswith("###") and ":" not in first.split(delimiter)[0]:
        reader = csv.reader(io.StringIO(text), delimiter=delimiter)
        raw_rows = [r for r in reader if any(c.strip() for c in r)]
        if len(raw_rows) >= 2:
            mapped = [_match_header(h) for h in raw_rows[0]]
            if "symbol" in mapped:
                parsed = []
                for r in raw_rows[1:]:
                    item = {"category": default_category}
                    for idx, field in enumerate(mapped):
                        if not field or idx >= len(r):
                            continue
                        val = r[idx].strip()
                        if field == "symbol":
                            item["symbol"] = clean_symbol(val)
                            tv = extract_tv_symbol(val)
                            if tv:
                                item["tv_symbol"] = tv
                        elif field in {"rs_rating", "chg_1d", "rvol", "price", "net_flow_m"}:
                            item[field] = _parse_float(val)
                        else:
                            item[field] = val
                    if item.get("symbol"):
                        parsed.append(item)
                if parsed:
                    return _dedupe(parsed), "csv" if delimiter == "," else "tsv"

    # 2. TradingView watchlist format (supports ###THEME SECTION headers & EXCHANGE:SYMBOL)
    current_theme = None
    parsed = []
    ignore = {"AND", "THE", "FOR", "TOP", "ETF", "ETFS", "LONG", "SHORT", "BUY", "SELL", "RS", "AS", "RVOL", "USD", "LIST"}
    for line in lines:
        if line.startswith("###"):
            current_theme = line.lstrip("#").strip().title() or None
            continue
        tokens = re.split(r"[\s,;]+", line)
        for tok in tokens:
            if not tok:
                continue
            sym = clean_symbol(tok)
            if not sym or sym in ignore or len(sym) > 8 or not re.match(r"^[A-Z][A-Z0-9.\-^]*$", sym):
                continue
            item = {"symbol": sym, "category": default_category}
            tv = extract_tv_symbol(tok)
            if tv:
                item["tv_symbol"] = tv
            if current_theme:
                item["theme"] = current_theme
            parsed.append(item)

    return _dedupe(parsed), "tradingview_list"


def _dedupe(rows):
    seen = {}
    for r in rows:
        sym = r.get("symbol")
        if sym:
            seen[sym] = r
    return list(seen.values())


def format_watchlist_export(symbols, target="tradingview", tv_map=None):
    tv_map = tv_map or {}
    clean = []
    seen = set()
    for s in symbols:
        sym = clean_symbol(s)
        if not sym or sym in seen:
            continue
        seen.add(sym)
        if target == "tradingview":
            clean.append(tv_map.get(sym, sym))
        else:
            clean.append(sym)
    return ", ".join(clean)
