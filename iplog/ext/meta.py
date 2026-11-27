from datetime import datetime, timezone

def now_iso():
    return datetime.now(timezone.utc).isoformat()

def fmt_hit(ip, ua="unknown"):
    return {"ts": now_iso(), "ip": ip, "ua": ua}
