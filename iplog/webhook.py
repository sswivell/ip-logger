import json, queue as q, threading as th, urllib.error as ue, urllib.request as ur
_Q = q.Queue(maxsize=2048)
def _send(wh, rec):
    g = rec.get("geo") or {}; loc = ", ".join(x for x in (g.get("city"), g.get("region"), g.get("country")) if x) or ("local/private" if g.get("private") else "unknown")
    net = g.get("asn") or g.get("org") or g.get("isp") or "unknown"; fp = rec.get("fingerprint") or {}
    fs = [{"name": "IP", "value": rec["ip"] or "unknown", "inline": True}, {"name": "Location", "value": loc[:1024], "inline": True}, {"name": "ASN / ISP", "value": net[:1024], "inline": True}, {"name": "Reverse DNS", "value": (g.get("rdns") or "none")[:1024], "inline": True}, {"name": "Method / Path", "value": f"{rec['method']} {rec['path']}"[:1024], "inline": False}, {"name": "User-Agent", "value": (rec["ua"] or "unknown")[:1024], "inline": False}]
    if rec.get("referer"): fs.append({"name": "Referer", "value": rec["referer"][:1024], "inline": False})
    if fp: fs.append({"name": "Fingerprint", "value": json.dumps(fp, ensure_ascii=False)[:1024], "inline": False})
    if rec.get("tunnel_url"): fs.append({"name": "Tunnel URL", "value": rec["tunnel_url"][:1024], "inline": False})
    pl = {"content": f"`[{rec['ts']}]` **IP:** `{rec['ip']}` · **Loc:** `{loc}`", "embeds": [{"title": "ip-logger hit", "fields": fs, "timestamp": rec["ts"]}]}
    req = ur.Request(wh, data=json.dumps(pl).encode("utf-8"), headers={"Content-Type": "application/json", "User-Agent": "ip-logger-cli/1.0"}, method="POST")
    try:
        with ur.urlopen(req, timeout=1.5) as r: return True, f"http {r.status}"
    except ue.HTTPError as e: return False, f"http {e.code}"
    except Exception as e: return False, str(e)
def _worker():
    while True:
        wh, rec = _Q.get()
        try: _send(wh, rec)
        finally: _Q.task_done()
th.Thread(target=_worker, daemon=True).start()
def hook(wh, rec):
    if not wh: return False, "no webhook"
    try: _Q.put_nowait((wh, rec)); return True, "queued"
    except q.Full: return False, "queue full"
