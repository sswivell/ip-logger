import concurrent.futures as cf, ipaddress as ipa, json, socket as sk, ssl, urllib.error as ue, urllib.parse as up, urllib.request as ur
from iplog.net.trace import get_txt
_GC = {}
def is_priv(ip_s):
    try:
        a = ipa.ip_address(ip_s)
        return a.is_private or a.is_loopback or a.is_link_local or a.is_reserved or a.is_multicast
    except ValueError: return True
def rdns(ip_s):
    try:
        sk.setdefaulttimeout(0.8)
        return sk.gethostbyaddr(ip_s)[0]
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
def check_port(target, port, timeout=0.6):
    try:
        with sk.create_connection((target, int(port)), timeout=timeout): return {"host": target, "port": int(port), "reachable": True}
    except Exception as e: return {"host": target, "port": int(port), "reachable": False, "error": str(e)}
def inspect_url(u, timeout=1.5):
    pr = up.urlparse(u if "://" in u else f"https://{u}")
    out = {"url": pr.geturl(), "host": pr.hostname or "", "scheme": pr.scheme, "headers": {}, "tls": {}}
    def _tls():
        if pr.scheme != "https" or not pr.hostname: return {}
        try:
            ctx = ssl.create_default_context()
            with sk.create_connection((pr.hostname, pr.port or 443), timeout=timeout) as sock:
                with ctx.wrap_socket(sock, server_hostname=pr.hostname) as ssock:
                    cert = ssock.getpeercert()
                    return {"version": ssock.version(), "cipher": ssock.cipher()[0] if ssock.cipher() else "", "subject": cert.get("subject", ()), "issuer": cert.get("issuer", ()), "notAfter": cert.get("notAfter", "")}
        except Exception as e: return {"error": str(e)}
    def _head():
        try:
            req = ur.Request(pr.geturl(), headers={"User-Agent": "ip-logger-cli/1.0"}, method="HEAD")
            with ur.urlopen(req, timeout=timeout) as resp: return resp.status, resp.geturl(), dict(resp.headers.items()), ""
        except ue.HTTPError as e: return e.code, pr.geturl(), dict(e.headers.items()) if e.headers else {}, str(e)
        except Exception as e: return None, pr.geturl(), {}, str(e)
    with cf.ThreadPoolExecutor(max_workers=2) as ex:
        ft, fh = ex.submit(_tls), ex.submit(_head)
        out["tls"] = ft.result()
        st, fu, hdrs, err = fh.result()
        if st is not None: out["status"] = st; out["final_url"] = fu
        out["headers"] = hdrs
        if err: out["error"] = err
    return out
def _q_ipapi(ip_s):
    try:
        s, raw = get_txt(f"http://ip-api.com/json/{up.quote(ip_s)}?fields=status,country,regionName,city,isp,org,as,lat,lon,query", 1.1)
        if s == 200:
            o = json.loads(raw)
            if o.get("status") == "success":
                return {"country": o.get("country", ""), "region": o.get("regionName", ""), "city": o.get("city", ""), "isp": o.get("isp", ""), "org": o.get("org", ""), "asn": o.get("as", ""), "lat": o.get("lat"), "lon": o.get("lon"), "source": "ip-api.com"}
    except Exception: pass
    return None
def _q_ipinfo(ip_s):
    try:
        s, raw = get_txt(f"https://ipinfo.io/{up.quote(ip_s)}/json", 1.1)
        if s == 200:
            o = json.loads(raw); loc = (o.get("loc") or "").split(",")
            return {"country": o.get("country", ""), "region": o.get("region", ""), "city": o.get("city", ""), "org": o.get("org", ""), "isp": o.get("org", ""), "asn": o.get("org", ""), "lat": loc[0] if len(loc) == 2 else None, "lon": loc[1] if len(loc) == 2 else None, "source": "ipinfo.io"}
    except Exception: pass
    return None
def lookup(ip_s):
    if ip_s in _GC: return dict(_GC[ip_s])
    d = {"ip": ip_s, "private": is_priv(ip_s), "rdns": "", "country": "", "region": "", "city": "", "isp": "", "org": "", "asn": "", "lat": None, "lon": None, "source": "none"}
    if d["private"]: d["source"] = "local/private"; _GC[ip_s] = dict(d); return d
    with cf.ThreadPoolExecutor(max_workers=3) as ex:
        fr, fa, fi = ex.submit(rdns, ip_s), ex.submit(_q_ipapi, ip_s), ex.submit(_q_ipinfo, ip_s)
        d["rdns"] = fr.result()
        res = fa.result() or fi.result()
        if res: d.update(res)
    _GC[ip_s] = dict(d); return d
