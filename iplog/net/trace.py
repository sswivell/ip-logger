import json, urllib.request as ur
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
def pub_ip():
    tr = cf_trace()
    if tr.get("ip"): return tr["ip"]
    for u in ("https://api.ipify.org?format=json", "https://ifconfig.me/ip"):
        try:
            s, txt = get_txt(u, 5)
            if s == 200:
                txt = txt.strip()
                if txt.startswith("{"): return json.loads(txt).get("ip", "")
                return txt
        except Exception: pass
    return ""
