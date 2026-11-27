#!/usr/bin/env python3
import argparse as ap, importlib as il, json, os, pkgutil as pu, sys
ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path: sys.path.insert(0, ROOT)
from iplog.ext.diag import diag_info
from iplog.ext.webhook_test import test_webhook
from iplog.logs import export_csv, log_stats, tail_logs
from iplog.logs_ext import clear_logs, filter_logs
from iplog.net.batch import audit_host, batch_lookup, batch_lookup_file, batch_ports
from iplog.net.lookup import check_port, dns_info, inspect_url, lookup
from iplog.net.trace import cf_trace, pub_ip
from iplog.net.tunnel import start_trycf
from iplog.server import Srv, handler_cls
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
def load_cfg(prof=""):
    cfg = {"host": "127.0.0.1", "port": 5000, "log_file": "hits.jsonl", "lookup": True, "trycf": True}
    dp = os.path.join(ROOT, "config", "default.json")
    if os.path.exists(dp):
        try: cfg.update(json.load(open(dp, encoding="utf-8")))
        except Exception: pass
    if prof:
        pp = os.path.join(ROOT, "profiles", f"{prof}.json")
        if os.path.exists(pp):
            try: cfg.update(json.load(open(pp, encoding="utf-8")))
            except Exception: pass
    return cfg
def main():
    p = ap.ArgumentParser(prog="iplog_cli.py")
    p.add_argument("args", nargs="*"); p.add_argument("--profile", default=""); p.add_argument("--host", default=""); p.add_argument("--port", type=int, default=0); p.add_argument("--webhook", default=""); p.add_argument("--redirect", default=""); p.add_argument("--log-file", default=""); p.add_argument("--no-lookup", action="store_true"); p.add_argument("--no-cf", action="store_true"); p.add_argument("--cf-trace", action="store_true"); p.add_argument("--pub-ip", action="store_true"); p.add_argument("--lookup", metavar="IP"); p.add_argument("--batch-ip", metavar="IPS"); p.add_argument("--batch-file", metavar="PATH"); p.add_argument("--dns", metavar="HOST"); p.add_argument("--headers", metavar="URL"); p.add_argument("--check-port", nargs=2, metavar=("HOST", "PORT")); p.add_argument("--scan-ports", nargs=2, metavar=("HOST", "PORTS")); p.add_argument("--audit", metavar="HOST"); p.add_argument("--stats", action="store_true"); p.add_argument("--tail", nargs="?", const=10, type=int, metavar="N"); p.add_argument("--filter-ip", default=""); p.add_argument("--filter-path", default=""); p.add_argument("--filter-limit", type=int, default=50); p.add_argument("--clear-log", action="store_true"); p.add_argument("--export-csv", metavar="FILE"); p.add_argument("--diag", action="store_true"); p.add_argument("--test-webhook", metavar="URL"); p.add_argument("--inspect-pkg", action="store_true")
    ns, unk = p.parse_known_args()
    cfg = load_cfg(ns.profile)
    host = ns.host or cfg["host"]; port = ns.port or int(cfg["port"]); lf = ns.log_file or cfg["log_file"]
    do_lk = False if ns.no_lookup else bool(cfg.get("lookup", True)); use_cf = False if ns.no_cf else bool(cfg.get("trycf", True))
    if ns.cf_trace: print(json.dumps(cf_trace(), indent=2)); return 0
    if ns.pub_ip: print(pub_ip()); return 0
    if ns.lookup: print(json.dumps(lookup(ns.lookup), indent=2)); return 0
    if ns.batch_ip: print(json.dumps(batch_lookup(ns.batch_ip.split(",")), indent=2)); return 0
    if ns.batch_file: print(json.dumps(batch_lookup_file(ns.batch_file), indent=2)); return 0
    if ns.dns: print(json.dumps(dns_info(ns.dns), indent=2)); return 0
    if ns.headers: print(json.dumps(inspect_url(ns.headers), indent=2)); return 0
    if ns.check_port: print(json.dumps(check_port(ns.check_port[0], ns.check_port[1]), indent=2)); return 0
    if ns.scan_ports:
        plist = [x.strip() for x in ns.scan_ports[1].split(",") if x.strip()]
        print(json.dumps(batch_ports(ns.scan_ports[0], plist), indent=2)); return 0
    if ns.audit: print(json.dumps(audit_host(ns.audit), indent=2)); return 0
    if ns.stats: print(json.dumps(log_stats(lf), indent=2)); return 0
    if ns.tail is not None: print(json.dumps(tail_logs(lf, ns.tail), indent=2)); return 0
    if ns.filter_ip or ns.filter_path: print(json.dumps(filter_logs(lf, ns.filter_ip, ns.filter_path, ns.filter_limit), indent=2)); return 0
    if ns.clear_log: print(json.dumps(clear_logs(lf), indent=2)); return 0
    if ns.export_csv: print(json.dumps(export_csv(lf, ns.export_csv), indent=2)); return 0
    if ns.diag: print(json.dumps(diag_info(host, port), indent=2)); return 0
    if ns.test_webhook: print(json.dumps(test_webhook(ns.test_webhook), indent=2)); return 0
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
    if use_cf: cf_proc = start_trycf(host, port, holder, wh=wh)
    print(f"listening on http://{host}:{port} | trycf={'on' if use_cf else 'off'} | lookup={'on' if do_lk else 'off'} | webhook={'yes' if wh else 'no'} | redirect={red or 'none'} | log={lf}", flush=True)
    with Srv((host, port), handler_cls(wh, red, lf, do_lk, holder)) as s:
        try: s.serve_forever()
        except KeyboardInterrupt: print("\nstopped", flush=True)
        finally:
            if cf_proc and cf_proc.poll() is None:
                cf_proc.terminate()
                try: cf_proc.wait(timeout=3)
                except Exception: cf_proc.kill()
    return 0
if __name__ == "__main__": sys.exit(main())
