import json, os
def filter_logs(lf, ip_sub="", path_sub="", limit=50):
    rows = []
    if not os.path.exists(lf): return rows
    with open(lf, "r", encoding="utf-8", errors="replace") as fh:
        for ln in fh:
            ln = ln.strip()
            if not ln: continue
            try: o = json.loads(ln)
            except Exception: continue
            if ip_sub and ip_sub not in str(o.get("ip", "")): continue
            if path_sub and path_sub not in str(o.get("path", "")): continue
            rows.append(o)
    return rows[-max(1, int(limit)):]
def clear_logs(lf):
    existed = os.path.exists(lf)
    if existed:
        with open(lf, "w", encoding="utf-8") as fh: fh.write("")
    return {"file": lf, "cleared": True, "existed": existed}
