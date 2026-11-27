import datetime as dt, http.server as hs, json, os, socketserver as ss, sys, threading as th, urllib.parse as up
from iplog.net.lookup import lookup, rdns
from iplog.webhook import hook
_IO_LOCK = th.Lock()
_FHS = {}
def _wlog(lf, line):
    if not lf: return
    with _IO_LOCK:
        fh = _FHS.get(lf)
        if fh is None:
            d = os.path.dirname(lf)
            if d: os.makedirs(d, exist_ok=True)
            fh = open(lf, "a", encoding="utf-8", buffering=1); _FHS[lf] = fh
        fh.write(line + "\n")
def handler_cls(wh, red, lf, do_lk=True, tun_holder=None):
    class H(hs.BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        def log_message(self, fmt, *a): return
        def _ip(self):
            for h in ("CF-Connecting-IP", "True-Client-IP", "X-Forwarded-For", "X-Real-IP"):
                v = self.headers.get(h)
                if v: return v.split(",")[0].strip()
            return self.client_address[0] if self.client_address else "0.0.0.0"
        def _run(self, m):
            pr = up.urlparse(self.path); qs = up.parse_qs(pr.query)
            fp = {k: qs[k][0] for k in ("tz", "lang", "res", "plat", "cores", "mem", "fp") if k in qs and qs[k]}
            iv = self._ip(); g = lookup(iv) if do_lk else {"ip": iv, "rdns": rdns(iv)}
            cfm = {k: self.headers.get(h, "") for k, h in (("cf_ray", "CF-Ray"), ("cf_ipcountry", "CF-IPCountry"), ("cf_visitor", "CF-Visitor")) if self.headers.get(h)}
            turl = tun_holder.get("url", "") if tun_holder else ""
            rec = {"ts": dt.datetime.now(dt.timezone.utc).isoformat(), "ip": iv, "method": m, "path": self.path, "ua": self.headers.get("User-Agent", "unknown"), "referer": self.headers.get("Referer", ""), "accept_lang": self.headers.get("Accept-Language", ""), "cf_headers": cfm, "tunnel_url": turl, "geo": g, "fingerprint": fp}
            loc = ", ".join(x for x in (g.get("city"), g.get("region"), g.get("country")) if x) or ("local" if g.get("private") else "?")
            asn = g.get("asn") or g.get("org") or "?"; rn = g.get("rdns") or "-"
            line = json.dumps(rec, ensure_ascii=False)
            with _IO_LOCK: print(f"[{rec['ts']}] {iv} ({loc} | {asn} | rdns={rn}) {m} {self.path} ua={rec['ua']!r}" + (f" fp={fp}" if fp else ""), flush=True)
            _wlog(lf, line)
            if wh: hook(wh, rec)
            if pr.path == "/collect" and fp:
                self.send_response(204); self.send_header("Content-Length", "0"); self.end_headers(); return
            if red:
                self.send_response(302); self.send_header("Location", red); self.send_header("Content-Length", "0"); self.end_headers()
            else:
                b = ("<!doctype html><html><head><meta charset='utf-8'><title>ok</title></head><body><script>try{const p=new URLSearchParams({tz:Intl.DateTimeFormat().resolvedOptions().timeZone||'',lang:navigator.language||'',res:screen.width+'x'+screen.height,plat:navigator.platform||'',cores:navigator.hardwareConcurrency||'',mem:navigator.deviceMemory||''});navigator.sendBeacon('/collect?'+p.toString());}catch(e){}</script>ok</body></html>").encode("utf-8")
                self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
        def do_GET(self): self._run("GET")
        def do_POST(self):
            ln = int(self.headers.get("Content-Length", "0") or "0")
            if ln > 0: self.rfile.read(min(ln, 65536))
            self._run("POST")
    return H
class Srv(ss.ThreadingMixIn, hs.HTTPServer):
    allow_reuse_address = True; daemon_threads = True; request_queue_size = 256
