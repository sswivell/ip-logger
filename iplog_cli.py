#!/usr/bin/env python3
import argparse as ap, collections as cl, datetime as dt, http.server as hs, importlib as il, ipaddress as ipa, json, os, pkgutil as pu, re, shutil as sh, socket as sk, socketserver as ss, ssl, subprocess as sp, sys, threading as th, urllib.error as ue, urllib.parse as up, urllib.request as ur
ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path: sys.path.insert(0, ROOT)
_GC = {}
def disc():
    f, d = {}, os.path.join(ROOT, "iplog")
    if not os.path.isdir(d): return f
    for _, m, _ in pu.walk_packages([d], prefix="iplog."):
        try: mod = il.import_module(m)
        except Exception: continue
        for a in dir(mod):
            if not a.startswith("_"):
                v = getattr(mod, a)
                if callable(v) and any(k in a.lower() for k in ("ip", "log", "hook", "webhook", "finger", "geo", "parse", "fmt", "format", "send", "dispatch", "lookup")): f[f"{m}.{a}"] = v
    return f
def get_txt(u, t=5):
    req = ur.Request(u, headers={"User-Agent": "ip-logger-cli/1.0", "Accept": "application/json,text/plain,*/*"})
    with ur.urlopen(req, timeout=t) as r: return r.status, r.read().decode("utf-8", errors="replace")
def cf_trace():
    out = {}
    try:
        s, txt = get_txt("https://1.1.1.1/cdn-cgi/trace", 5)
        if s == 200:
            for ln in txt.splitlines():
                if "=" in ln: k, v = ln.split("=", 1); out[k.strip()] = v.strip()
    except Exception as e: out["error"] = str(e)
    return out
def is_priv(ip_s):
    try:
        a = ipa.ip_address(ip_s)
        return a.is_private or a.is_loopback or a.is_link_local or a.is_reserved or a.is_multicast
    except ValueError: return True
def rdns(ip_s):
    try: return sk.gethostbyaddr(ip_s)[0]
    except Exception: return ""
def dns_info(host):
    out = {"host": host, "ipv4": [], "ipv6": [], "ptr": ""}
    try:
        for fam, _, _, _, sockaddr in sk.getaddrinfo(host, None, sk.AF_UNSPEC, sk.SOCK_STREAM):
            ip_v = sockaddr[0]
            if fam == sk.AF_INET and ip_v not in out["ipv4"]: out["ipv4"].append(ip_v)
            elif fam == sk.AF_INET6 and ip_v not in out["ipv6"]: out["ipv6"].append(ip_v)
    except Exception as e: out["error"] = str(e)
    if out["ipv4"]: out["ptr"] = rdns(out["ipv4"][0])
    return out
def check_port(target, port, timeout=3.0):
    try:
        with sk.create_connection((target, int(port)), timeout=timeout):
            return {"host": target, "port": int(port), "reachable": True}
    except Exception as e:
        return {"host": target, "port": int(port), "reachable": False, "error": str(e)}
def inspect_url(u, timeout=6):
    pr = up.urlparse(u if "://" in u else f"https://{u}")
    out = {"url": pr.geturl(), "host": pr.hostname or "", "scheme": pr.scheme, "headers": {}, "tls": {}}
    if pr.scheme == "https" and pr.hostname:
        try:
            ctx = ssl.create_default_context()
            with sk.create_connection((pr.hostname, pr.port or 443), timeout=timeout) as sock:
                with ctx.wrap_socket(sock, server_hostname=pr.hostname) as ssock:
                    cert = ssock.getpeercert()
                    out["tls"] = {"version": ssock.version(), "cipher": ssock.cipher()[0] if ssock.cipher() else "", "subject": cert.get("subject", ()), "issuer": cert.get("issuer", ()), "notAfter": cert.get("notAfter", "")}
        except Exception as e: out["tls"] = {"error": str(e)}
    try:
        req = ur.Request(pr.geturl(), headers={"User-Agent": "ip-logger-cli/1.0"}, method="HEAD")
        with ur.urlopen(req, timeout=timeout) as resp:
            out["status"] = resp.status; out["final_url"] = resp.geturl(); out["headers"] = dict(resp.headers.items())
    except ue.HTTPError as e:
        out["status"] = e.code; out["headers"] = dict(e.headers.items()) if e.headers else {}; out["error"] = str(e)
    except Exception as e: out["error"] = str(e)
    return out
def log_stats(lf):
    c_ip, c_path, c_ua = cl.Counter(), cl.Counter(), cl.Counter(); total = 0
    if not os.path.exists(lf): return {"file": lf, "exists": False, "total": 0}
    with open(lf, "r", encoding="utf-8", errors="replace") as fh:
        for ln in fh:
            ln = ln.strip()
            if not ln: continue
            try:
                obj = json.loads(ln); total += 1
                c_ip[obj.get("ip", "unknown")] += 1; c_path[obj.get("path", "/")] += 1; c_ua[obj.get("ua", "unknown")] += 1
            except Exception: continue
    return {"file": lf, "exists": True, "total": total, "unique_ips": len(c_ip), "top_ips": c_ip.most_common(10), "top_paths": c_path.most_common(10), "top_uas": c_ua.most_common(5)}
def lookup(ip_s):
    if ip_s in _GC: return dict(_GC[ip_s])
    d = {"ip": ip_s, "private": is_priv(ip_s), "rdns": rdns(ip_s), "country": "", "region": "", "city": "", "isp": "", "org": "", "asn": "", "lat": None, "lon": None, "source": "none"}
    if d["private"]: d["source"] = "local/private"; _GC[ip_s] = dict(d); return d
    try:
        s, raw = get_txt(f"http://ip-api.com/json/{up.quote(ip_s)}?fields=status,country,regionName,city,isp,org,as,lat,lon,query", 5)
        if s == 200:
            o = json.loads(raw)
            if o.get("status") == "success":
                d.update({"country": o.get("country", ""), "region": o.get("regionName", ""), "city": o.get("city", ""), "isp": o.get("isp", ""), "org": o.get("org", ""), "asn": o.get("as", ""), "lat": o.get("lat"), "lon": o.get("lon"), "source": "ip-api.com"})
                _GC[ip_s] = dict(d); return d
    except Exception: pass
    try:
        s, raw = get_txt(f"https://ipinfo.io/{up.quote(ip_s)}/json", 5)
        if s == 200:
            o = json.loads(raw); loc = (o.get("loc") or "").split(",")
            d.update({"country": o.get("country", ""), "region": o.get("region", ""), "city": o.get("city", ""), "org": o.get("org", ""), "isp": o.get("org", ""), "asn": o.get("org", ""), "lat": loc[0] if len(loc) == 2 else None, "lon": loc[1] if len(loc) == 2 else None, "source": "ipinfo.io"})
            _GC[ip_s] = dict(d); return d
    except Exception: pass
    _GC[ip_s] = dict(d); return d
def hook(wh, rec):
    if not wh: return False, "no webhook"
    g = rec.get("geo") or {}; loc = ", ".join(x for x in (g.get("city"), g.get("region"), g.get("country")) if x) or ("local/private" if g.get("private") else "unknown")
    net = g.get("asn") or g.get("org") or g.get("isp") or "unknown"; fp = rec.get("fingerprint") or {}
    fs = [{"name": "IP", "value": rec["ip"] or "unknown", "inline": True}, {"name": "Location", "value": loc[:1024], "inline": True}, {"name": "ASN / ISP", "value": net[:1024], "inline": True}, {"name": "Reverse DNS", "value": (g.get("rdns") or "none")[:1024], "inline": True}, {"name": "Method / Path", "value": f"{rec['method']} {rec['path']}"[:1024], "inline": False}, {"name": "User-Agent", "value": (rec["ua"] or "unknown")[:1024], "inline": False}]
    if rec.get("referer"): fs.append({"name": "Referer", "value": rec["referer"][:1024], "inline": False})
    if fp: fs.append({"name": "Fingerprint", "value": json.dumps(fp, ensure_ascii=False)[:1024], "inline": False})
    if rec.get("tunnel_url"): fs.append({"name": "Tunnel URL", "value": rec["tunnel_url"][:1024], "inline": False})
    pl = {"content": f"`[{rec['ts']}]` **IP:** `{rec['ip']}` · **Loc:** `{loc}`", "embeds": [{"title": "ip-logger hit", "fields": fs, "timestamp": rec["ts"]}]}
    req = ur.Request(wh, data=json.dumps(pl).encode("utf-8"), headers={"Content-Type": "application/json", "User-Agent": "ip-logger-cli/1.0"}, method="POST")
    try:
        with ur.urlopen(req, timeout=10) as r: return True, f"http {r.status}"
    except ue.HTTPError as e: return False, f"http {e.code}"
    except Exception as e: return False, str(e)
def handler_cls(wh, red, lf, do_lk=True, tun_holder=None):
    class H(hs.BaseHTTPRequestHandler):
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
            print(f"[{rec['ts']}] {iv} ({loc} | {asn} | rdns={rn}) {m} {self.path} ua={rec['ua']!r}" + (f" fp={fp}" if fp else ""), flush=True)
            if lf:
                with open(lf, "a", encoding="utf-8") as fh: fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            if wh:
                ok, st = hook(wh, rec)
                if not ok: print(f"  webhook warn: {st}", file=sys.stderr, flush=True)
            if pr.path == "/collect" and fp: self.send_response(204); self.end_headers(); return
            if red: self.send_response(302); self.send_header("Location", red); self.end_headers()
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
    allow_reuse_address = True; daemon_threads = True
def start_trycf(host, port, holder, wh=""):
    cf_bin = sh.which("cloudflared")
    if not cf_bin: print("cloudflared not found in PATH", file=sys.stderr, flush=True); return None
    proc = sp.Popen([cf_bin, "tunnel", "--url", f"http://{host}:{port}"], stdout=sp.PIPE, stderr=sp.STDOUT, text=True, bufsize=1)
    rx = re.compile(r"https://[a-zA-Z0-9.-]+\.trycloudflare\.com")
    def _watch():
        try:
            for ln in proc.stdout or []:
                m = rx.search(ln)
                if m and not holder.get("url"):
                    u = m.group(0); holder["url"] = u
                    print(f"trycloudflare url: {u}", flush=True)
                    if wh:
                        pl = {"content": f"`[{dt.datetime.now(dt.timezone.utc).isoformat()}]` **trycloudflare:** `{u}`"}
                        try: ur.urlopen(ur.Request(wh, data=json.dumps(pl).encode("utf-8"), headers={"Content-Type": "application/json", "User-Agent": "ip-logger-cli/1.0"}, method="POST"), timeout=10)
                        except Exception: pass
        except Exception: pass
    th.Thread(target=_watch, daemon=True).start()
    return proc
def main():
    p = ap.ArgumentParser(prog="iplog_cli.py")
    p.add_argument("args", nargs="*"); p.add_argument("--host", default="127.0.0.1"); p.add_argument("--port", type=int, default=5000); p.add_argument("--webhook", default=""); p.add_argument("--redirect", default=""); p.add_argument("--log-file", default="hits.jsonl"); p.add_argument("--no-lookup", action="store_true"); p.add_argument("--no-cf", action="store_true"); p.add_argument("--cf-trace", action="store_true"); p.add_argument("--lookup", metavar="IP"); p.add_argument("--dns", metavar="HOST"); p.add_argument("--headers", metavar="URL"); p.add_argument("--check-port", nargs=2, metavar=("HOST", "PORT")); p.add_argument("--stats", action="store_true"); p.add_argument("--inspect-pkg", action="store_true")
    ns, unk = p.parse_known_args()
    if ns.cf_trace: print(json.dumps(cf_trace(), indent=2)); return 0
    if ns.lookup: print(json.dumps(lookup(ns.lookup), indent=2)); return 0
    if ns.dns: print(json.dumps(dns_info(ns.dns), indent=2)); return 0
    if ns.headers: print(json.dumps(inspect_url(ns.headers), indent=2)); return 0
    if ns.check_port: print(json.dumps(check_port(ns.check_port[0], ns.check_port[1]), indent=2)); return 0
    if ns.stats: print(json.dumps(log_stats(ns.log_file), indent=2)); return 0
    if ns.inspect_pkg:
        for k in sorted(disc()): print(k)
        return 0
    pos = ns.args + [u for u in unk if not u.startswith("-")]; wh, red = ns.webhook, ns.redirect
    if len(pos) >= 1 and not wh:
        if pos[0].startswith("http"):
            wh = pos[0]
            if len(pos) >= 2 and not red: red = pos[1]
        elif not red: red = pos[0]
    holder = {"url": ""}; cf_proc = None
    if not ns.no_cf: cf_proc = start_trycf(ns.host, ns.port, holder, wh=wh)
    print(f"listening on http://{ns.host}:{ns.port} | trycf={'off' if ns.no_cf else 'on'} | lookup={'off' if ns.no_lookup else 'on'} | webhook={'yes' if wh else 'no'} | redirect={red or 'none'} | log={ns.log_file}", flush=True)
    with Srv((ns.host, ns.port), handler_cls(wh, red, ns.log_file, not ns.no_lookup, holder)) as s:
        try: s.serve_forever()
        except KeyboardInterrupt: print("\nstopped", flush=True)
        finally:
            if cf_proc and cf_proc.poll() is None:
                cf_proc.terminate()
                try: cf_proc.wait(timeout=3)
                except Exception: cf_proc.kill()
    return 0
if __name__ == "__main__": sys.exit(main())
