import datetime as dt, json, urllib.error as ue, urllib.request as ur
def test_webhook(wh):
    if not wh: return {"ok": False, "error": "missing webhook"}
    pl = {"content": f"`[{dt.datetime.now(dt.timezone.utc).isoformat()}]` **ip-logger webhook test**"}
    req = ur.Request(wh, data=json.dumps(pl).encode("utf-8"), headers={"Content-Type": "application/json", "User-Agent": "ip-logger-cli/1.0"}, method="POST")
    try:
        with ur.urlopen(req, timeout=2.5) as r: return {"ok": True, "status": r.status}
    except ue.HTTPError as e: return {"ok": False, "status": e.code, "error": str(e)}
    except Exception as e: return {"ok": False, "error": str(e)}
