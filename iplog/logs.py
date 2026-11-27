import collections as cl, json, os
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
def tail_logs(lf, n=10):
    if not os.path.exists(lf): return []
    with open(lf, "r", encoding="utf-8", errors="replace") as fh:
        lines = [ln.strip() for ln in fh if ln.strip()]
    out = []
    for ln in lines[-max(1, int(n)):]:
        try: out.append(json.loads(ln))
        except Exception: pass
    return out
def export_csv(lf, out_csv):
    rows = []
    if os.path.exists(lf):
        with open(lf, "r", encoding="utf-8", errors="replace") as fh:
            for ln in fh:
                ln = ln.strip()
                if not ln: continue
                try:
                    o = json.loads(ln); g = o.get("geo") or {}
                    rows.append([o.get("ts", ""), o.get("ip", ""), o.get("method", ""), o.get("path", ""), g.get("country", ""), g.get("city", ""), g.get("asn", ""), g.get("rdns", ""), o.get("ua", "")])
                except Exception: pass
    def _q(v): s = str(v).replace('"', '""'); return f'"{s}"'
    hdr = ["ts", "ip", "method", "path", "country", "city", "asn", "rdns", "ua"]
    with open(out_csv, "w", encoding="utf-8") as fh:
        fh.write(",".join(hdr) + "\n")
        for r in rows: fh.write(",".join(_q(x) for x in r) + "\n")
    return {"source": lf, "output": out_csv, "rows": len(rows)}
