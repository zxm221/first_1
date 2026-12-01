# -*- coding: utf-8 -*-
"""线上验收：拉取发布版 tvbox.json，逐条验证每个源是否真能解析出 sites"""
import json, urllib.request, sys
from concurrent.futures import ThreadPoolExecutor

sys.stdout.reconfigure(encoding="utf-8")
URL = "https://raw.githubusercontent.com/zxm221/first_1/master/tvbox.json"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}

cfg = json.loads(urllib.request.urlopen(urllib.request.Request(URL, headers=UA), timeout=30).read())
print("线上 tvbox.json 源数:", len(cfg["urls"]))

def check(x):
    try:
        r = urllib.request.urlopen(urllib.request.Request(x["url"], headers=UA), timeout=15)
        t = r.read(800000).decode("utf-8", "ignore")
        c = None
        try:
            c = json.loads(t)
        except Exception:
            a, b = t.find("{"), t.rfind("}")
            if a >= 0 and b > a:
                try:
                    c = json.loads(t[a:b+1])
                except Exception:
                    pass
        if isinstance(c, dict):
            s = c.get("sites")
            if isinstance(s, list) and s:
                return (True, len(s), x["name"])
            if c.get("spider"):
                return (True, 0, x["name"])
        return (False, -1, x["name"])
    except Exception:
        return (False, -1, x["name"])

with ThreadPoolExecutor(max_workers=8) as ex:
    res = list(ex.map(check, cfg["urls"]))

ok = [r for r in res if r[0]]
bad = [r for r in res if not r[0]]
for t in sorted(ok, key=lambda z: -z[1]):
    print("  OK   sites=%-4d %s" % (t[1], t[2][:24]))
for t in bad:
    print("  FAIL            %s" % t[2][:24])
print("可用 %d / %d" % (len(ok), len(res)))
