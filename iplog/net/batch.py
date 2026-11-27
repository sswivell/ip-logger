import concurrent.futures as cf, json, os
from iplog.net.lookup import check_port, dns_info, inspect_url, lookup
def batch_lookup(ips, max_w=16):
    out = {}
    uniq = [x.strip() for x in ips if x and x.strip()]
    with cf.ThreadPoolExecutor(max_workers=min(max_w, max(1, len(uniq)))) as ex:
        futs = {ex.submit(lookup, ip_v): ip_v for ip_v in uniq}
        for fut, ip_v in futs.items():
            try: out[ip_v] = fut.result()
            except Exception as e: out[ip_v] = {"ip": ip_v, "error": str(e)}
    return out
def batch_lookup_file(path, max_w=16):
    if not os.path.exists(path): return {"error": "not found", "path": path}
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        ips = [ln.strip() for ln in fh if ln.strip() and not ln.strip().startswith("#")]
    return {"count": len(ips), "results": batch_lookup(ips, max_w=max_w)}
def batch_ports(host, ports, max_w=24):
    res = []
    plist = [int(x) for x in ports]
    with cf.ThreadPoolExecutor(max_workers=min(max_w, max(1, len(plist)))) as ex:
        futs = [ex.submit(check_port, host, pt, 0.5) for pt in plist]
        for fut in futs:
            try: res.append(fut.result())
            except Exception as e: res.append({"host": host, "reachable": False, "error": str(e)})
    return {"host": host, "ports": res}
def audit_host(host, ports=None):
    if ports is None: ports = [80, 443, 8080, 8443]
    return {"dns": dns_info(host), "https": inspect_url(f"https://{host}"), "ports": batch_ports(host, ports)}
def dump_json(obj): return json.dumps(obj, indent=2, ensure_ascii=False)
