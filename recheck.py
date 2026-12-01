# -*- coding: utf-8 -*-
"""对 tvbox.json 做二次确认：连续两轮都能解析出 sites 才保留"""
import json, urllib.request, time

P = r"C:\Users\Administrator\Desktop\新建文件夹\repo_first_1\tvbox.json"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"

def probe(url, retry=2):
    for _ in range(retry):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=12) as r:
                raw = r.read(800000).decode("utf-8", "ignore")
            cfg = None
            try:
                cfg = json.loads(raw)
            except Exception:
                a, b = raw.find("{"), raw.rfind("}")
                if a >= 0 and b > a:
                    try:
                        cfg = json.loads(raw[a:b+1])
                    except Exception:
                        pass
            if isinstance(cfg, dict):
                s = cfg.get("sites")
                if isinstance(s, list) and s:
                    return len(s)
                if cfg.get("spider"):
                    return 0
            return -1
        except Exception:
            time.sleep(1.5)
    return -1

cfg = json.load(open(P, encoding="utf-8"))
items = cfg["urls"]
print("待确认:", len(items))
kept = []
for i, x in enumerate(items, 1):
    n = probe(x["url"])
    status = "OK sites=%d" % n if n >= 0 else "FAIL"
    print("%2d. %-5s %s" % (i, status, x["name"][:20]))
    if n >= 0:
        kept.append({"name": x["name"], "url": x["url"], "sites": n})

kept.sort(key=lambda d: -d["sites"])
out = [{"name": d["name"], "url": d["url"]} for d in kept]
json.dump({"urls": out}, open(P, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("保留:", len(out))
