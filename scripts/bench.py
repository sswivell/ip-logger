#!/usr/bin/env python3
import time as tm
from iplog.net.lookup import is_priv, rdns
t0 = tm.perf_counter()
for _ in range(1000): is_priv("192.168.1.50"); is_priv("8.8.8.8")
_ = rdns("127.0.0.1")
print(f"bench_ms={(tm.perf_counter() - t0) * 1000:.2f}")
