#!/usr/bin/env python3
import argparse
import datetime as dt
import http.server
import importlib
import json
import os
import pkgutil
import socketserver
import sys
import urllib.error
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)


def discover_iplog_helpers():
    found = {}
    pkg_dir = os.path.join(ROOT, "iplog")
    if not os.path.isdir(pkg_dir):
        return found
    for _, modname, _ in pkgutil.walk_packages([pkg_dir], prefix="iplog."):
        try:
            mod = importlib.import_module(modname)
        except Exception:
            continue
        for attr in dir(mod):
            if attr.startswith("_"):
                continue
            val = getattr(mod, attr)
            if callable(val) and any(k in attr.lower() for k in ("ip", "log", "hook", "webhook", "finger", "geo", "parse", "fmt", "format", "send", "dispatch")):
                found[f"{modname}.{attr}"] = val
    return found


def post_webhook(webhook_url, record):
    if not webhook_url:
        return False, "no webhook"
    payload = {
        "content": f"`[{record['ts']}]` **IP:** `{record['ip']}` · **Path:** `{record['path']}`",
        "embeds": [{
            "title": "Captured Hit",
            "fields": [
                {"name": "IP", "value": record["ip"], "inline": True},
                {"name": "Method", "value": record["method"], "inline": True},
                {"name": "Path", "value": record["path"][:1024], "inline": False},
                {"name": "User-Agent", "value": record["ua"][:1024], "inline": False},
                {"name": "Referer", "value": record["referer"][:1024], "inline": False},
            ],
            "timestamp": record["ts"],
        }],
    }
    req = urllib.request.Request(
        webhook_url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "User-Agent": "ip-logger-cli/1.0"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return True, f"http {resp.status}"
    except urllib.error.HTTPError as e:
        return False, f"http {e.code}"
    except Exception as e:
        return False, str(e)


def make_handler(webhook_url, redirect_url, log_file, helpers):
    class LoggerHandler(http.server.BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            return

        def _client_ip(self):
            for hdr in ("X-Forwarded-For", "X-Real-IP", "CF-Connecting-IP"):
                val = self.headers.get(hdr)
                if val:
                    return val.split(",")[0].strip()
            return self.client_address[0] if self.client_address else "0.0.0.0"

        def _handle(self, method):
            parsed = urllib.parse.urlparse(self.path)
            qs = urllib.parse.parse_qs(parsed.query)
            fp = {
                k: qs[k][0]
                for k in ("tz", "lang", "res", "plat", "cores", "mem", "fp")
                if k in qs and qs[k]
            }
            rec = {
                "ts": dt.datetime.now(dt.timezone.utc).isoformat(),
                "ip": self._client_ip(),
                "method": method,
                "path": self.path,
                "ua": self.headers.get("User-Agent", "unknown"),
                "referer": self.headers.get("Referer", ""),
                "accept_lang": self.headers.get("Accept-Language", ""),
                "fingerprint": fp,
            }
            line = json.dumps(rec, ensure_ascii=False)
            print(f"[{rec['ts']}] {rec['ip']} {rec['method']} {rec['path']} ua={rec['ua']!r}" + (f" fp={fp}" if fp else ""), flush=True)
            if log_file:
                with open(log_file, "a", encoding="utf-8") as fh:
                    fh.write(line + "\n")
            if webhook_url:
                ok, status = post_webhook(webhook_url, rec)
                if not ok:
                    print(f"  webhook warn: {status}", file=sys.stderr, flush=True)

            if parsed.path == "/collect" and fp:
                self.send_response(204)
                self.end_headers()
                return

            if redirect_url:
                self.send_response(302)
                self.send_header("Location", redirect_url)
                self.end_headers()
            else:
                body = (
                    "<!doctype html><html><head><meta charset='utf-8'><title>ok</title></head>"
                    "<body><script>"
                    "try{const p=new URLSearchParams({tz:Intl.DateTimeFormat().resolvedOptions().timeZone||'',"
                    "lang:navigator.language||'',res:screen.width+'x'+screen.height,"
                    "plat:navigator.platform||'',cores:navigator.hardwareConcurrency||'',"
                    "mem:navigator.deviceMemory||''});"
                    "navigator.sendBeacon('/collect?'+p.toString());}catch(e){}"
                    "</script>ok</body></html>"
                ).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        def do_GET(self):
            self._handle("GET")

        def do_POST(self):
            length = int(self.headers.get("Content-Length", "0") or "0")
            if length > 0:
                self.rfile.read(min(length, 65536))
            self._handle("POST")

    return LoggerHandler


class ReusableTCPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    allow_reuse_address = True
    daemon_threads = True


def main():
    p = argparse.ArgumentParser(prog="iplog_cli.py", description="Non-TUI IP logger")
    p.add_argument("args", nargs="*", help="[webhook_url] [redirect_url]")
    p.add_argument("--host", default="0.0.0.0")
    p.add_argument("--port", type=int, default=5000)
    p.add_argument("--webhook", default="")
    p.add_argument("--redirect", default="")
    p.add_argument("--log-file", default="hits.jsonl")
    p.add_argument("--inspect-pkg", action="store_true")
    ns, unk = p.parse_known_args()

    helpers = discover_iplog_helpers()
    if ns.inspect_pkg:
        for k in sorted(helpers):
            print(k)
        return 0

    pos = ns.args + [u for u in unk if not u.startswith("-")]
    webhook = ns.webhook
    redirect = ns.redirect
    if len(pos) >= 1 and not webhook:
        if pos[0].startswith("http"):
            webhook = pos[0]
            if len(pos) >= 2 and not redirect:
                redirect = pos[1]
        elif not redirect:
            redirect = pos[0]

    print(f"listening on http://{ns.host}:{ns.port} | webhook={'yes' if webhook else 'no'} | redirect={redirect or 'none'} | log={ns.log_file}", flush=True)
    handler = make_handler(webhook, redirect, ns.log_file, helpers)
    with ReusableTCPServer((ns.host, ns.port), handler) as srv:
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            print("\nstopped", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
