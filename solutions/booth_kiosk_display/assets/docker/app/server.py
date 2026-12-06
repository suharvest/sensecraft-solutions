#!/usr/bin/env python3
"""Lightweight exhibition kiosk server for Seeed Studio Edge AI showcase.

Serves the split-screen dashboard (index.html) at / and kiosk assets/APIs
under /_kiosk/*, while dynamically reverse-proxying /recamera/* and all
root-absolute reCamera Pro / device paths (/static/*, /api/*, /ws/*, etc.)
to the configured device URL (HTTP + HTTPS + WebSocket).
"""

from __future__ import annotations

import argparse
import hashlib
import html as html_lib
import http.client
import json
import re
import select
import socket
import ssl
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
VENDOR_DIR = BASE_DIR / "vendor"
if VENDOR_DIR.exists() and str(VENDOR_DIR) not in sys.path:
    sys.path.insert(0, str(VENDOR_DIR))

try:
    import qrcode
    import qrcode.image.svg
except Exception:
    qrcode = None

CONFIG_PATH = BASE_DIR / "config.json"
ASSETS_DIR = BASE_DIR / "assets"
SCENARIOS_PATH = ASSETS_DIR / "scenarios.json"
DEFAULT_SCENARIOS_PATH = ASSETS_DIR / "scenarios.default.json"
CATALOG_PATH = ASSETS_DIR / "catalog.json"
QR_DIR = ASSETS_DIR / "qr"
CACHE_DIR = ASSETS_DIR / "cache"

DEFAULT_CONFIG = {
    "recamera_url": "https://192.168.3.74",
    "recamera_path": "/",
    "rotate_seconds": 12,
    "utm_source": "booth_kiosk",
    "utm_campaign": "exhibition_2026",
    "catalog_url": "https://files.seeedstudio.com/Solution/landpage_asset/booth-kiosk/catalog.json",
}
CONFIG_LOCK = threading.Lock()
SCENARIO_LOCK = threading.Lock()

HOP_BY_HOP_HEADERS = {
    "connection",
    "keep-alive",
    "proxy-authenticate",
    "proxy-authorization",
    "te",
    "trailers",
    "transfer-encoding",
    "upgrade",
    "x-frame-options",
    "content-security-policy",
    "content-security-policy-report-only",
}


def normalize_url(raw: str) -> str:
    val = (raw or "").strip().rstrip("/")
    if not val:
        return ""
    if not val.startswith(("http://", "https://")):
        val = "http://" + val
    return val


def normalize_path(raw: str) -> str:
    val = (raw or "").strip()
    if not val:
        return "/"
    if not val.startswith("/"):
        val = "/" + val
    return val


def load_config() -> dict:
    with CONFIG_LOCK:
        if CONFIG_PATH.exists():
            try:
                data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
                cfg = dict(DEFAULT_CONFIG)
                cfg.update(data)
                cfg["recamera_url"] = normalize_url(str(cfg.get("recamera_url", "")))
                cfg["recamera_path"] = normalize_path(str(cfg.get("recamera_path", "/")))
                cfg["rotate_seconds"] = max(3, min(120, int(cfg.get("rotate_seconds", 12))))
                cfg["utm_source"] = str(cfg.get("utm_source", "booth_kiosk") or "booth_kiosk").strip()
                cfg["utm_campaign"] = str(cfg.get("utm_campaign", "exhibition_2026") or "exhibition_2026").strip()
                cfg["catalog_url"] = str(cfg.get("catalog_url", "") or "").strip()
                return cfg
            except Exception:
                pass
        return dict(DEFAULT_CONFIG)


def save_config(data: dict) -> dict:
    cfg = load_config()
    if "recamera_url" in data:
        cfg["recamera_url"] = normalize_url(str(data["recamera_url"]))
    if "recamera_path" in data:
        cfg["recamera_path"] = normalize_path(str(data["recamera_path"]))
    if "rotate_seconds" in data:
        cfg["rotate_seconds"] = max(3, min(120, int(data["rotate_seconds"])))
    if "utm_source" in data:
        cfg["utm_source"] = str(data["utm_source"] or "booth_kiosk").strip()
    if "utm_campaign" in data:
        cfg["utm_campaign"] = str(data["utm_campaign"] or "exhibition_2026").strip()
    if "catalog_url" in data:
        cfg["catalog_url"] = str(data["catalog_url"] or "").strip()
    with CONFIG_LOCK:
        CONFIG_PATH.write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if "utm_source" in data or "utm_campaign" in data:
        _rebuild_existing_qrs(cfg)
    return cfg


def _rebuild_existing_qrs(cfg: dict) -> None:
    if not SCENARIOS_PATH.exists():
        return
    with SCENARIO_LOCK:
        try:
            items = json.loads(SCENARIOS_PATH.read_text(encoding="utf-8"))
        except Exception:
            return
        changed = False
        for item in items:
            slug = item.get("slug") or ""
            base = (item.get("utm_url") or "").split("?")[0]
            if not slug or not base:
                continue
            new_utm = (
                f"{base}?utm_source={urllib.parse.quote(cfg['utm_source'])}"
                f"&utm_medium=booth_kiosk&utm_campaign={urllib.parse.quote(cfg['utm_campaign'])}"
                f"&utm_content={urllib.parse.quote(slug)}"
            )
            if new_utm != item.get("utm_url"):
                item["utm_url"] = new_utm
                qr = _generate_qr_svg(new_utm, slug)
                if qr:
                    item["qr_img"] = qr
                changed = True
        if changed:
            SCENARIOS_PATH.write_text(json.dumps(items, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def probe_url(url: str, path: str = "/", timeout: float = 2.5) -> dict:
    target = normalize_url(url)
    if not target:
        return {"ok": False, "url": "", "error": "Empty URL"}
    ep = normalize_path(path)
    full = target + ("" if ep == "/" else ep)
    t0 = time.monotonic()
    ctx = ssl._create_unverified_context()
    req = urllib.request.Request(full, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
            ms = int((time.monotonic() - t0) * 1000)
            return {"ok": True, "url": full, "status": resp.status, "latency_ms": ms}
    except urllib.error.HTTPError as e:
        ms = int((time.monotonic() - t0) * 1000)
        return {"ok": True, "url": full, "status": e.code, "latency_ms": ms}
    except Exception as e:
        ms = int((time.monotonic() - t0) * 1000)
        return {"ok": False, "url": full, "error": str(e), "latency_ms": ms}


def _generate_qr_svg(url: str, slug: str) -> str:
    QR_DIR.mkdir(parents=True, exist_ok=True)
    safe = re.sub(r"[^a-zA-Z0-9_-]+", "-", slug).strip("-") or "qr"
    out_file = QR_DIR / f"{safe}.svg"
    if qrcode is not None:
        img = qrcode.make(
            url,
            image_factory=qrcode.image.svg.SvgPathImage,
            border=1,
            box_size=8,
        )
        img.save(str(out_file))
        return f"/_kiosk/assets/qr/{safe}.svg"
    return ""


def _cache_remote_image(url: str, slug: str, tag: str) -> str:
    if not url or not url.startswith(("http://", "https://")):
        return url
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    slug_dir = CACHE_DIR / re.sub(r"[^a-zA-Z0-9_-]+", "-", slug).strip("-")
    slug_dir.mkdir(parents=True, exist_ok=True)
    ext = Path(urllib.parse.urlparse(url).path).suffix.lower()
    if ext not in (".png", ".jpg", ".jpeg", ".webp", ".svg", ".gif"):
        ext = ".jpg"
    digest = hashlib.md5(url.encode("utf-8")).hexdigest()[:8]
    fname = f"{tag}-{digest}{ext}"
    fpath = slug_dir / fname
    if not fpath.exists():
        try:
            req = urllib.request.Request(
                url,
                headers={
                    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
                    "Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
                    "Referer": "https://www.seeedstudio.com/",
                },
            )
            ctx = ssl._create_unverified_context()
            with urllib.request.urlopen(req, timeout=8, context=ctx) as resp:
                fpath.write_bytes(resp.read())
        except Exception:
            return url
    return f"/_kiosk/assets/cache/{slug_dir.name}/{fname}"


def _extract_slug_from_input(raw: str) -> str:
    s = (raw or "").strip()
    if not s:
        return ""
    if s.startswith(("http://", "https://")):
        p = urllib.parse.urlparse(s).path.strip("/")
        if p:
            return p.split("/")[-1]
    return s.strip("/").split("/")[-1]


_LAST_CATALOG_SYNC = 0.0


def sync_catalog(url_override: str = "", timeout: float = 5.0) -> dict:
    global _LAST_CATALOG_SYNC
    url = (url_override or load_config().get("catalog_url", "")).strip()
    if not url:
        return {"ok": False, "error": "catalog_url is not configured", "count": len(_load_catalog())}
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    ctx = ssl._create_unverified_context()
    with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
        raw = resp.read().decode("utf-8")
    items = json.loads(raw)
    if not isinstance(items, list) or not items or not isinstance(items[0], dict) or "slug" not in items[0]:
        raise ValueError("Invalid catalog JSON format")
    CATALOG_PATH.write_text(json.dumps(items, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    _LAST_CATALOG_SYNC = time.monotonic()
    return {"ok": True, "count": len(items), "url": url}


def _load_catalog() -> list[dict]:
    global _LAST_CATALOG_SYNC
    cfg = load_config()
    if cfg.get("catalog_url") and (time.monotonic() - _LAST_CATALOG_SYNC) > 300:
        try:
            sync_catalog(cfg["catalog_url"], timeout=2.5)
        except Exception:
            _LAST_CATALOG_SYNC = time.monotonic()
    if not CATALOG_PATH.exists():
        return []
    try:
        return json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    except Exception:
        return []


def _find_in_catalog(slug: str) -> dict | None:
    if not slug:
        return None
    norm = slug.lower().strip()
    alts = {norm, norm.replace("_", "-"), norm.replace("-", "_")}
    for item in _load_catalog():
        if item.get("slug", "").lower() in alts:
            return item
    return None


def _scrape_fallback_url(url: str, slug: str) -> dict:
    title = slug.replace("-", " ").replace("_", " ").title() or url
    desc = url
    hero = ""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        ctx = ssl._create_unverified_context()
        with urllib.request.urlopen(req, timeout=6, context=ctx) as resp:
            body = resp.read(200_000).decode("utf-8", errors="ignore")
        m_title = re.search(r"<title[^>]*>(.*?)</title>", body, re.I | re.S)
        if m_title:
            title = html_lib.unescape(re.sub(r"\s+", " ", m_title.group(1))).strip()[:90]
        m_desc = re.search(r'<meta[^>]+name=["\']description["\'][^>]+content=["\']([^"\']+)', body, re.I)
        if m_desc:
            desc = html_lib.unescape(m_desc.group(1)).strip()[:240]
        m_og = re.search(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)', body, re.I)
        if m_og:
            hero = _cache_remote_image(m_og.group(1), slug, "hero")
    except Exception:
        pass
    lang_obj = {
        "title": title,
        "tagline": "Custom Solution Link",
        "desc": desc,
        "hero_img": hero,
        "arch_img": hero,
        "where_cards": [],
        "hw_cards": [],
    }
    return {"slug": slug, "arch": slug, "en": lang_obj, "zh": dict(lang_obj)}


def add_scenario_by_input(url_or_slug: str) -> dict:
    raw = (url_or_slug or "").strip()
    if not raw:
        raise ValueError("Empty URL or slug")
    cfg = load_config()
    slug = _extract_slug_from_input(raw)
    matched = _find_in_catalog(slug)

    if matched:
        entry = json.loads(json.dumps(matched))
        base_url = raw.split("?")[0] if raw.startswith(("http://", "https://")) else entry.get("official_url", f"https://www.seeedstudio.com/solutions/{entry['slug']}")
        s_slug = entry["slug"]
        for lang in ("en", "zh"):
            lo = entry.get(lang) or {}
            if lo.get("hero_img"):
                lo["hero_img"] = _cache_remote_image(lo["hero_img"], s_slug, "hero")
            if lo.get("arch_img"):
                lo["arch_img"] = _cache_remote_image(lo["arch_img"], s_slug, f"arch-{lang}")
            for i, wc in enumerate(lo.get("where_cards") or []):
                if wc.get("img"):
                    wc["img"] = _cache_remote_image(wc["img"], s_slug, f"scene-{i+1}")
            for i, hc in enumerate(lo.get("hw_cards") or []):
                if hc.get("img"):
                    hc["img"] = _cache_remote_image(hc["img"], s_slug, f"hw-{i+1}")
        entry.setdefault("arch", s_slug)
    else:
        if not raw.startswith(("http://", "https://")):
            raise ValueError(f"Slug '{raw}' not found in catalog.json (pass a full http(s):// URL for custom pages)")
        s_slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", slug).strip("-") or "custom"
        base_url = raw.split("?")[0]
        entry = _scrape_fallback_url(raw, s_slug)

    utm_url = (
        f"{base_url}?utm_source={urllib.parse.quote(cfg['utm_source'])}"
        f"&utm_medium=booth_kiosk&utm_campaign={urllib.parse.quote(cfg['utm_campaign'])}"
        f"&utm_content={urllib.parse.quote(entry['slug'])}"
    )
    entry["utm_url"] = utm_url
    entry["qr_img"] = _generate_qr_svg(utm_url, entry["slug"])

    with SCENARIO_LOCK:
        current = json.loads(SCENARIOS_PATH.read_text(encoding="utf-8")) if SCENARIOS_PATH.exists() else []
        current = [x for x in current if x.get("slug") != entry["slug"]]
        current.append(entry)
        SCENARIOS_PATH.write_text(json.dumps(current, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return entry


class KioskHandler(SimpleHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(BASE_DIR), **kwargs)

    def log_message(self, format: str, *args) -> None:
        pass

    def end_headers(self) -> None:
        p = urllib.parse.urlparse(self.path).path
        if p in ("/", "/index.html", "/assets/scenarios.json"):
            self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def _send_json(self, payload: dict, status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _read_body(self) -> bytes:
        length = int(self.headers.get("Content-Length", "0") or 0)
        return self.rfile.read(length) if length > 0 else b""

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        p = parsed.path
        if p in ("/", "/index.html"):
            self.path = "/index.html"
            super().do_GET()
            return
        if p == "/_kiosk/config":
            self._send_json({"ok": True, "config": load_config()})
            return
        if p == "/_kiosk/probe":
            qs = urllib.parse.parse_qs(parsed.query)
            cfg = load_config()
            url = qs.get("url", [cfg["recamera_url"]])[0]
            ep = qs.get("path", [cfg["recamera_path"]])[0]
            self._send_json(probe_url(url, ep))
            return
        if p == "/_kiosk/catalog":
            items = [
                {
                    "slug": x["slug"],
                    "kind": x.get("kind", "scenario"),
                    "official_url": x.get("official_url", ""),
                    "title_en": (x.get("en") or {}).get("title", x["slug"]),
                    "title_zh": (x.get("zh") or {}).get("title", x["slug"]),
                }
                for x in _load_catalog()
            ]
            self._send_json({"ok": True, "items": items})
            return
        if p.startswith("/_kiosk/"):
            self.path = p[len("/_kiosk"):]
            super().do_GET()
            return
        self._proxy_recamera("GET")

    def do_POST(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        p = parsed.path
        if p == "/_kiosk/config":
            try:
                raw = self._read_body().decode("utf-8")
                data = json.loads(raw) if raw else {}
                cfg = save_config(data)
                self._send_json({"ok": True, "config": cfg})
            except Exception as e:
                self._send_json({"ok": False, "error": str(e)}, status=400)
            return
        if p == "/_kiosk/catalog/sync":
            try:
                data = json.loads(self._read_body().decode("utf-8") or "{}")
                res = sync_catalog(data.get("catalog_url", ""))
                self._send_json(res, status=200 if res.get("ok") else 400)
            except Exception as e:
                self._send_json({"ok": False, "error": str(e)}, status=400)
            return
        if p == "/_kiosk/scenarios/add":
            try:
                data = json.loads(self._read_body().decode("utf-8") or "{}")
                entry = add_scenario_by_input(data.get("url_or_slug", ""))
                self._send_json({"ok": True, "item": entry})
            except Exception as e:
                self._send_json({"ok": False, "error": str(e)}, status=400)
            return
        if p == "/_kiosk/scenarios/save":
            try:
                data = json.loads(self._read_body().decode("utf-8") or "{}")
                with SCENARIO_LOCK:
                    if data.get("reset") and DEFAULT_SCENARIOS_PATH.exists():
                        SCENARIOS_PATH.write_text(DEFAULT_SCENARIOS_PATH.read_text(encoding="utf-8"), encoding="utf-8")
                    elif isinstance(data.get("slugs"), list):
                        current = json.loads(SCENARIOS_PATH.read_text(encoding="utf-8")) if SCENARIOS_PATH.exists() else []
                        by_slug = {x.get("slug"): x for x in current}
                        reordered = [by_slug[s] for s in data["slugs"] if s in by_slug]
                        SCENARIOS_PATH.write_text(json.dumps(reordered, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
                items = json.loads(SCENARIOS_PATH.read_text(encoding="utf-8"))
                self._send_json({"ok": True, "count": len(items)})
            except Exception as e:
                self._send_json({"ok": False, "error": str(e)}, status=400)
            return
        self._proxy_recamera("POST")

    def do_PUT(self) -> None:
        self._proxy_recamera("PUT")

    def do_DELETE(self) -> None:
        self._proxy_recamera("DELETE")

    def do_PATCH(self) -> None:
        self._proxy_recamera("PATCH")

    def _proxy_recamera(self, method: str) -> None:
        cfg = load_config()
        target_base = cfg.get("recamera_url", "")
        if not target_base:
            self._send_json({"ok": False, "error": "Device URL is not configured"}, status=503)
            return

        parsed_target = urllib.parse.urlparse(target_base)
        host = parsed_target.hostname
        use_tls = parsed_target.scheme == "https"
        port = parsed_target.port or (443 if use_tls else 80)

        if self.path == "/recamera" or self.path.startswith("/recamera/"):
            sub_path = self.path[len("/recamera"):] or "/"
        else:
            sub_path = self.path or "/"
        if not sub_path.startswith("/"):
            sub_path = "/" + sub_path

        if self.headers.get("Upgrade", "").lower() == "websocket":
            self._tunnel_websocket(host, port, sub_path, use_tls)
            return

        body = self._read_body() if method in ("POST", "PUT", "PATCH") else None
        fwd_headers = {}
        for k, v in self.headers.items():
            kl = k.lower()
            if kl in HOP_BY_HOP_HEADERS or kl == "host" or kl == "accept-encoding":
                continue
            fwd_headers[k] = v
        fwd_headers["Host"] = parsed_target.netloc

        if use_tls:
            conn = http.client.HTTPSConnection(host, port, timeout=10, context=ssl._create_unverified_context())
        else:
            conn = http.client.HTTPConnection(host, port, timeout=10)
        try:
            conn.request(method, sub_path, body=body, headers=fwd_headers)
            resp = conn.getresponse()
            data = resp.read()
            self.send_response(resp.status)
            for k, v in resp.getheaders():
                kl = k.lower()
                if kl in HOP_BY_HOP_HEADERS or kl == "content-length":
                    continue
                if kl == "location" and v.startswith(target_base):
                    v = "/recamera" + v[len(target_base):]
                self.send_header(k, v)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        except Exception as e:
            err_html = (
                "<!doctype html><html><body style='margin:0;background:#0f172a;color:#94a3b8;"
                "font-family:system-ui,sans-serif;display:flex;align-items:center;justify-content:center;"
                "height:100vh;text-align:center;padding:24px;'>"
                f"<div><h2 style='color:#e2e8f0;margin:0 0 8px;'>Device Unreachable</h2>"
                f"<p style='margin:0 0 6px;'>Target: <code>{target_base}</code></p>"
                f"<p style='font-size:13px;color:#64748b;'>{e}</p></div></body></html>"
            ).encode("utf-8")
            self.send_response(502)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(err_html)))
            self.end_headers()
            self.wfile.write(err_html)
        finally:
            conn.close()

    def _tunnel_websocket(self, host: str, port: int, sub_path: str, use_tls: bool) -> None:
        upstream = None
        try:
            raw_sock = socket.create_connection((host, port), timeout=8)
            if use_tls:
                ctx = ssl._create_unverified_context()
                upstream = ctx.wrap_socket(raw_sock, server_hostname=host)
            else:
                upstream = raw_sock
            req_lines = [f"{self.command} {sub_path} HTTP/1.1", f"Host: {host}:{port}"]
            for k, v in self.headers.items():
                kl = k.lower()
                if kl not in ("host", "origin"):
                    req_lines.append(f"{k}: {v}")
            req_lines.append(f"Origin: {'https' if use_tls else 'http'}://{host}:{port}")
            raw_req = ("\r\n".join(req_lines) + "\r\n\r\n").encode("latin-1")
            upstream.sendall(raw_req)

            client_sock = self.connection
            sockets = [client_sock, upstream]
            while True:
                readable, _, exceptional = select.select(sockets, [], sockets, 60)
                if exceptional:
                    break
                if not readable:
                    continue
                for s in readable:
                    chunk = s.recv(65536)
                    if not chunk:
                        return
                    dst = upstream if s is client_sock else client_sock
                    dst.sendall(chunk)
        except Exception:
            pass
        finally:
            if upstream:
                try:
                    upstream.close()
                except Exception:
                    pass


def main() -> None:
    parser = argparse.ArgumentParser(description="Exhibition Booth Dual-Pane Kiosk Server")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8088)
    args = parser.parse_args()

    if not CONFIG_PATH.exists():
        save_config(DEFAULT_CONFIG)

    server = ThreadingHTTPServer((args.host, args.port), KioskHandler)
    print(f"Serving Exhibition Booth Kiosk on http://{args.host}:{args.port}")
    server.serve_forever()


if __name__ == "__main__":
    main()
