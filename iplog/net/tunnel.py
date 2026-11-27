import datetime as dt, json, re, shutil as sh, subprocess as sp, sys, threading as th, urllib.request as ur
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
