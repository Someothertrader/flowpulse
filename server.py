#!/usr/bin/env python3
"""Zero-dependency HTTP server for FlowPulse with 15-minute live auto-refresh scheduler."""

import base64
import hmac
import json
import mimetypes
import os
import queue
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import alpaca_client
from config import (
    AUTO_REFRESH_MINUTES,
    FINNHUB_API_KEY,
    FLOWPULSE_PASSWORD,
    FLOWPULSE_USERNAME,
    FRED_API_KEY,
    HOST,
    PORT,
    STATIC_DIR,
    WEBHOOK_SECRET,
    tv_symbol_map,
)
import db
import market_data
import tv_bridge

_sse_clients = []
_sse_lock = threading.Lock()
_scheduler_state = {
    "enabled": False,
    "interval_sec": max(60, AUTO_REFRESH_MINUTES * 60),
    "next_refresh_at": None,
    "last_result": None,
}
_sched_lock = threading.Lock()


def broadcast_event(event_type, payload):
    msg = f"event: {event_type}\ndata: {json.dumps(payload)}\n\n".encode("utf-8")
    with _sse_lock:
        dead = []
        for q in _sse_clients:
            try:
                q.put_nowait(msg)
            except queue.Full:
                dead.append(q)
        for q in dead:
            if q in _sse_clients:
                _sse_clients.remove(q)


def _scheduler_loop():
    while True:
        time.sleep(10)
        with _sched_lock:
            enabled = _scheduler_state["enabled"]
            nxt = _scheduler_state["next_refresh_at"]
            interval = _scheduler_state["interval_sec"]
        if not enabled or not nxt or time.time() < nxt:
            continue
        try:
            res = market_data.refresh_live_data()
            with _sched_lock:
                _scheduler_state["last_result"] = res
                _scheduler_state["next_refresh_at"] = time.time() + interval
            broadcast_event("refresh", {"refresh": res, "next_refresh_at": _scheduler_state["next_refresh_at"]})
        except Exception as exc:
            with _sched_lock:
                _scheduler_state["next_refresh_at"] = time.time() + interval
                _scheduler_state["last_result"] = {"error": str(exc)}


def _json_bytes(obj):
    return json.dumps(obj).encode("utf-8")


class FlowPulseHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        print(f"[flowpulse] {self.address_string()} - {fmt % args}")

    def _send_json(self, code, data):
        body = _json_bytes(data)
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _send_text(self, code, text, content_type="text/plain; charset=utf-8", filename=None):
        body = text.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        if filename:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self):
        length = int(self.headers.get("Content-Length") or "0")
        if length <= 0:
            return {}
        raw = self.rfile.read(min(length, 5 * 1024 * 1024))
        return json.loads(raw.decode("utf-8"))

    def _payload_with_sched(self):
        p = market_data.build_dashboard_payload()
        with _sched_lock:
            p["auto_refresh"] = {
                "enabled": _scheduler_state["enabled"],
                "interval_min": round(_scheduler_state["interval_sec"] / 60),
                "next_refresh_at": _scheduler_state["next_refresh_at"],
                "alpaca_configured": alpaca_client.is_configured(),
            }
        return p

    def _check_auth(self):
        """Enforce HTTP Basic Auth only when FLOWPULSE_PASSWORD is set (e.g. on cloud VM)."""
        if not FLOWPULSE_PASSWORD:
            return True
        hdr = self.headers.get("Authorization") or ""
        if hdr.startswith("Basic "):
            try:
                raw = base64.b64decode(hdr[6:].strip()).decode("utf-8")
                user, pwd = raw.split(":", 1)
                if hmac.compare_digest(user, FLOWPULSE_USERNAME) and hmac.compare_digest(pwd, FLOWPULSE_PASSWORD):
                    return True
            except Exception:
                pass
        body = b"Authentication required."
        self.send_response(401)
        self.send_header("WWW-Authenticate", 'Basic realm="FlowPulse"')
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
        return False

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)

        if path == "/health":
            return self._send_json(200, {"status": "ok"})

        if not self._check_auth():
            return

        if path == "/api/dashboard":
            return self._send_json(200, self._payload_with_sched())

        if path == "/api/bars":
            raw_sym = (qs.get("symbol") or [""])[0].strip().upper()
            # Map TradingView-prefixed symbols (e.g. NASDAQ:ONEQ, TVC:VIX) back to DB symbols
            tv_rev = {v.upper(): k.upper() for k, v in market_data.tv_symbol_map().items()}
            sym = tv_rev.get(raw_sym, raw_sym.split(":", 1)[-1] if ":" in raw_sym else raw_sym)
            bars = db.get_bars(sym, limit=420)
            closes = [b["close"] for b in bars]
            e8 = market_data.ema_series(closes, 8) if closes else []
            e21 = market_data.ema_series(closes, 21) if closes else []
            e50 = market_data.ema_series(closes, 50) if closes else []
            e200 = market_data.ema_series(closes, 200) if closes else []
            out = []
            for i, b in enumerate(bars):
                out.append({
                    **b,
                    "ema8": round(e8[i], 2) if i < len(e8) else None,
                    "ema21": round(e21[i], 2) if i < len(e21) else None,
                    "ema50": round(e50[i], 2) if i < len(e50) else None,
                    "ema200": round(e200[i], 2) if i >= 50 and i < len(e200) else None,
                })
            return self._send_json(200, {"symbol": sym, "tv_symbol": raw_sym, "bars": out[-260:]})

        if path == "/api/events":
            q = queue.Queue(maxsize=32)
            with _sse_lock:
                _sse_clients.append(q)
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Connection", "keep-alive")
            self.end_headers()
            try:
                self.wfile.write(b"event: hello\ndata: {\"ok\": true}\n\n")
                self.wfile.flush()
                while True:
                    try:
                        msg = q.get(timeout=20)
                        self.wfile.write(msg)
                    except queue.Empty:
                        self.wfile.write(b": keepalive\n\n")
                    self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError, OSError):
                pass
            finally:
                with _sse_lock:
                    if q in _sse_clients:
                        _sse_clients.remove(q)
            return

        if path == "/api/export/watchlist":
            scope = (qs.get("scope") or ["thematics"])[0].lower()
            target = (qs.get("target") or ["tradingview"])[0].lower()
            payload = market_data.build_dashboard_payload()
            if scope == "sectors":
                syms = [x["symbol"] for x in payload["sectors"]]
            elif scope == "hottest":
                syms = [x["symbol"] for x in payload["hottest_themes"][:8]]
            elif scope == "movers":
                syms = [x["symbol"] for x in payload["movers"][:25]]
            else:
                syms = [x["symbol"] for x in payload["thematics"]]
            txt = tv_bridge.format_watchlist_export(syms, target=target, tv_map=tv_symbol_map())
            return self._send_text(200, txt, "text/plain; charset=utf-8", f"flowpulse_{scope}_{target}.txt")

        if path == "/api/integrations":
            with _sched_lock:
                sched = dict(_scheduler_state)
            return self._send_json(
                200,
                {
                    "webhook_endpoint": f"http://{HOST}:{PORT}/api/webhook/tradingview",
                    "webhook_secret_hint": (WEBHOOK_SECRET[:4] + "***") if len(WEBHOOK_SECRET) > 4 else "***",
                    "alpaca_configured": alpaca_client.is_configured(),
                    "finnhub_configured": bool(FINNHUB_API_KEY),
                    "fred_configured": bool(FRED_API_KEY),
                    "auto_refresh_enabled": sched["enabled"],
                    "auto_refresh_minutes": round(sched["interval_sec"] / 60),
                    "custom_tickers": list(db.get_custom_tickers().values()),
                    "breadth_override": db.get_setting("breadth_override") or {},
                    "inflation_config": db.get_inflation_config(),
                },
            )

        rel = "index.html" if path == "/" else path.lstrip("/")
        safe_path = os.path.normpath(os.path.join(STATIC_DIR, rel))
        if not safe_path.startswith(os.path.abspath(STATIC_DIR)):
            return self._send_json(403, {"error": "forbidden"})
        if not os.path.isfile(safe_path):
            safe_path = os.path.join(STATIC_DIR, "index.html")
        mime, _ = mimetypes.guess_type(safe_path)
        if safe_path.endswith(".js"):
            mime = "application/javascript; charset=utf-8"
        elif safe_path.endswith(".webmanifest"):
            mime = "application/manifest+json; charset=utf-8"
        elif safe_path.endswith(".svg"):
            mime = "image/svg+xml"
        with open(safe_path, "rb") as f:
            body = f.read()
        self.send_response(200)
        self.send_header("Content-Type", mime or "application/octet-stream")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path != "/api/webhook/tradingview" and not self._check_auth():
            return

        try:
            body = self._read_json()
        except Exception:
            return self._send_json(400, {"error": "invalid_json"})

        if path == "/api/refresh":
            result = market_data.refresh_live_data()
            with _sched_lock:
                if _scheduler_state["enabled"]:
                    _scheduler_state["next_refresh_at"] = time.time() + _scheduler_state["interval_sec"]
            payload = self._payload_with_sched()
            broadcast_event("refresh", {"refresh": result})
            return self._send_json(200, {"refresh": result, "dashboard": payload})

        if path == "/api/auto-refresh":
            enabled = bool(body.get("enabled", False))
            interval_min = int(body.get("interval_min") or AUTO_REFRESH_MINUTES)
            with _sched_lock:
                _scheduler_state["enabled"] = enabled
                _scheduler_state["interval_sec"] = max(60, interval_min * 60)
                _scheduler_state["next_refresh_at"] = (time.time() + _scheduler_state["interval_sec"]) if enabled else None
            db.set_setting("auto_refresh_enabled", enabled)
            return self._send_json(200, {"ok": True, "dashboard": self._payload_with_sched()})

        if path == "/api/import":
            text = body.get("text") or ""
            category = body.get("category") or "thematic"
            rows, fmt = tv_bridge.parse_import_text(text, default_category=category)
            count = db.upsert_custom_tickers(rows, source=fmt, default_category=category)
            return self._send_json(200, {"imported": count, "format": fmt, "dashboard": self._payload_with_sched()})

        if path == "/api/breadth":
            db.set_setting("breadth_override", body)
            return self._send_json(200, {"ok": True, "dashboard": self._payload_with_sched()})

        if path == "/api/inflation":
            cfg = db.get_inflation_config()
            for k in ("as_of", "cpi_yoy", "core_cpi_yoy", "cpi_mom", "pce_yoy", "core_pce_yoy", "fed_target", "notes"):
                if k in body and body[k] not in (None, ""):
                    cfg[k] = body[k] if k in ("as_of", "notes") else float(body[k])
            cfg["source"] = "manual"
            db.set_setting("inflation_config", cfg)
            return self._send_json(200, {"ok": True, "dashboard": self._payload_with_sched()})

        if path == "/api/catalysts":
            if not body.get("dt") or not body.get("title"):
                return self._send_json(400, {"error": "dt_and_title_required"})
            cid = db.add_catalyst(body)
            return self._send_json(200, {"ok": True, "id": cid, "dashboard": self._payload_with_sched()})

        if path.startswith("/api/catalysts/delete/"):
            cid = path.rsplit("/", 1)[-1]
            db.delete_catalyst(cid)
            return self._send_json(200, {"ok": True, "dashboard": self._payload_with_sched()})

        if path == "/api/webhook/tradingview":
            require_secret = os.environ.get("TRADINGVIEW_REQUIRE_SECRET", "false").lower() == "true"
            if require_secret and body.get("secret") != WEBHOOK_SECRET:
                return self._send_json(401, {"error": "invalid_secret"})
            alert = db.add_tv_alert(body)
            broadcast_event("alert", alert)
            return self._send_json(200, {"ok": True, "alert": alert})

        return self._send_json(404, {"error": "not_found"})


def main():
    db.init_db()
    seeded = market_data.seed_demo_snapshot_if_empty()
    market_data.seed_demo_catalysts_if_empty()
    market_data.seed_demo_options_flow_if_empty()
    if seeded:
        print("[flowpulse] Seeded demo snapshot.")

    # Auto-enable 15m live refresh automatically once Alpaca key is present (or if toggled on in UI)
    saved_auto = db.get_setting("auto_refresh_enabled")
    if saved_auto is True or (saved_auto is None and alpaca_client.is_configured()):
        with _sched_lock:
            _scheduler_state["enabled"] = True
            _scheduler_state["next_refresh_at"] = time.time() + _scheduler_state["interval_sec"]

    t = threading.Thread(target=_scheduler_loop, daemon=True)
    t.start()

    server = ThreadingHTTPServer((HOST, PORT), FlowPulseHandler)
    print(f"[flowpulse] Listening on http://{HOST}:{PORT} (auto-refresh={_scheduler_state['enabled']}, interval={AUTO_REFRESH_MINUTES}m)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[flowpulse] Shutting down.")
        server.server_close()


if __name__ == "__main__":
    main()
