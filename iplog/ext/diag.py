import os, platform as pf, shutil as sh, socket as sk, sys
def diag_info(host="127.0.0.1", port=5000):
    return {"python": sys.version.split()[0], "platform": pf.platform(), "cwd": os.getcwd(), "hostname": sk.gethostname(), "cloudflared": sh.which("cloudflared") or "", "bind_check": {"host": host, "port": port}}
