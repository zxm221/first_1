#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tvbox_updater.py — 抓取 tvbox.clbug.com 的源列表，生成 TVBox 多仓文件（JSON / TXT）
纯 Python 标准库，无第三方依赖，本地 Windows 与 GitHub Actions 均可运行。

用法:
  python tvbox_updater.py             # 抓取 + 可达性检测，输出 有效版(tvbox.json/tvbox.txt) 与 全量版(tvbox_all.json/tvbox_all.txt)
  python tvbox_updater.py --no-check  # 跳过检测，只输出全量版
  python tvbox_updater.py --url <地址> --out <目录>
"""
import argparse
import html
import json
import re
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone

SOURCE_URL = "https://tvbox.clbug.com/user.php"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")


def fetch(url, timeout=20, retries=3):
    """带重试的网页抓取"""
    last = None
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read().decode("utf-8", "ignore")
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(2 * (i + 1))
    raise RuntimeError("fetch failed: %s -> %s" % (url, last))


def parse_rows(html_text):
    """解析 <tr data-url="URL"> ... <td class="td-name">名称</td> 结构"""
    pat = re.compile(r'<tr data-url="([^"]+)"(.*?)<td class="td-name">(.*?)</td>', re.S)
    rows = []
    for m in pat.finditer(html_text):
        url = html.unescape(m.group(1).strip())
        name = html.unescape(re.sub(r"<[^>]+>", "", m.group(3))).strip()
        rows.append({"name": name, "url": url})
    return rows


def clean(rows):
    """剔除空值、无效协议及明显非配置源的条目，按 URL 去重"""
    out, seen = [], set()
    for r in rows:
        url, name = r["url"], r["name"]
        if url in ("", "#") or not url.startswith(("http://", "https://")):
            continue
        if any(x in url for x in (".webp", "m.ytdrying.com/play/", "github.com/xisohi/")):
            continue
        if url in seen:  # 同一地址换个名字重复收录的情况很常见
            continue
        seen.add(url)
        out.append({"name": name, "url": url})
    return out


# 源站里很多人把名字填成 "1"/"我"/"我的"/"ok" 这类占位词，在电视上根本没法选，
# 这里按 URL 特征换成可辨认的名字；未列出的按域名兜底派生。
NICE_NAMES = [
    ("mpimg.cn", "mpimg大合集"),
    ("qist.wyfc.qzz.io/xiaosa", "潇洒"),
    ("qist.wyfc.qzz.io/fty", "饭太硬"),
    ("qist.wyfc.qzz.io/jsm", "vv"),
    ("550.3vcn.work", "金鹰"),
    ("6800.kstore.vip", "摸鱼儿"),
    ("gitee.com/fuleishu", "夫雷gitee"),
    ("9280.kstore.vip/newwex", "王二小"),
    ("9280.kstore.vip/aiwex", "王二小AI"),
    ("9280.kstore.space/newwex", "牛二"),
    ("9280.kstore.space/wex", "牛儿"),
    ("47.96.82.41:5188/rose", "软件玫瑰"),
    ("47.96.82.41:5188", "软件"),
    ("clun.top", "clun"),
    ("9763.kstore.vip", "大嗷呜"),
    ("supermeguo", "catcr"),
    ("gitlab.com/noimank", "noimank"),
    ("yqx.imgos.cn", "御制无采集"),
    ("jinenge.us.kg", "tvbox放飞"),
    ("tly824", "tly824"),
    ("8.138.7.223", "8.138.7.223"),
    ("ls660.com", "肥猫"),
    ("dxawi.github.io", "dxawi"),
    ("lushunming.qzz.io", "lushunming"),
    ("ggrrttyyiii", "CatVod"),
    ("bin1site1", "bin1site1"),
    ("tv.203511.xyz", "荐片"),
    ("700sjro44343", "二月红"),
    ("124.223.214.31:16", "影视仓8888"),
    ("124.223.214.31:8/", "8号站"),
    ("wwb521", "wwb521直播"),
    ("gist.githubusercontent.com/ph7368", "gist-ph7368"),
]

PLACEHOLDER = {"1", "2", "3", "5", "11", "111", "123", "0", "ok", "a", "b", "test",
               "我", "我的", "接口", "源", "my interface"}


def pretty_name(name, url):
    """把不可辨认的源名换成可读名字"""
    for key, nice in NICE_NAMES:
        if key in url:
            return nice
    n = (name or "").strip()
    readable = (
        len(n) >= 2
        and n.lower() not in PLACEHOLDER
        and not n.isdigit()
        and not n.lower().startswith(("http://", "https://"))
        and len(n) <= 28
    )
    if readable:
        return n
    host = urllib.parse.urlparse(url).netloc.split("@")[-1]
    host = re.sub(r"^www\.", "", host)
    m = re.match(r"^([a-z0-9-]+)\.", host)
    return (m.group(1) if m else host) or "未命名"


def validate_config(item):
    """真正抓取该地址并解析，确认是可用 TVBox 配置（含非空 sites 或 spider）

    源站自带的 check_url 只判断域名能否访问，大量失效源能通过却也导不进去，
    因此这里改为直接解析内容：JSON 须含非空 sites；TXT 须内含 sites 字段。
    """
    item.setdefault("sites", 0)
    item["ok"] = False
    try:
        req = urllib.request.Request(item["url"], headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=12) as resp:
            raw = resp.read(800000).decode("utf-8", "ignore")
    except Exception:  # noqa: BLE001
        return item

    cfg = None
    try:
        cfg = json.loads(raw)
    except Exception:  # noqa: BLE001
        # 兼容 txt 里塞 JSON 的情况：截取首个 { 到末尾 }
        a, b = raw.find("{"), raw.rfind("}")
        if a >= 0 and b > a:
            try:
                cfg = json.loads(raw[a:b + 1])
            except Exception:  # noqa: BLE001
                cfg = None

    if isinstance(cfg, dict):
        sites = cfg.get("sites")
        if isinstance(sites, list) and sites:
            item["sites"] = len(sites)
            item["ok"] = True
        elif not sites and cfg.get("spider"):
            item["sites"] = 0
            item["ok"] = True
    return item


def dump(items, tag, out_dir):
    """输出多仓 JSON（{"urls":[...]}）与 TXT（每行 名称|URL）"""
    used = {}
    named = []
    for r in items:
        nm = pretty_name(r["name"], r["url"])
        if nm in used:  # 重名加序号，避免电视上两个一样的条目
            used[nm] += 1
            nm = "%s%d" % (nm, used[nm])
        else:
            used[nm] = 1
        named.append({"name": nm, "url": r["url"]})

    js = {"urls": named}
    with open("%s/tvbox%s.json" % (out_dir, tag), "w", encoding="utf-8") as f:
        json.dump(js, f, ensure_ascii=False, indent=1)
    with open("%s/tvbox%s.txt" % (out_dir, tag), "w", encoding="utf-8") as f:
        for r in named:
            f.write("%s|%s\n" % (r["name"], r["url"]))
    return len(named)


def main():
    ap = argparse.ArgumentParser(description="TVBox 源列表抓取自更新")
    ap.add_argument("--url", default=SOURCE_URL, help="抓取页面地址")
    ap.add_argument("--no-check", action="store_true", help="跳过可达性检测")
    ap.add_argument("--out", default=".", help="输出目录")
    args = ap.parse_args()

    print("[1/3] fetching %s ..." % args.url)
    rows = clean(parse_rows(fetch(args.url)))
    print("      parsed %d valid sources" % len(rows))
    if not rows:
        raise SystemExit("ERROR: no rows parsed, page structure may have changed")

    ok_items = rows
    if not args.no_check:
        print("[2/3] validating configs (parse sites) ...")
        with ThreadPoolExecutor(max_workers=12) as ex:
            futs = [ex.submit(validate_config, r) for r in rows]
            for f in as_completed(futs):
                f.result()  # 异常已在内部吞掉
        ok_items = [r for r in rows if r.get("ok")]
        # 站点多的排前面，方便 TVBox 里优先看到内容全的源
        ok_items.sort(key=lambda r: -r.get("sites", 0))
        print("      valid %d / %d" % (len(ok_items), len(rows)))

    print("[3/3] writing files to %s" % args.out)
    n_all = dump(rows, "_all", args.out)
    n_ok = dump(ok_items, "", args.out) if ok_items else 0

    ts = datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d %H:%M:%S")
    with open("%s/update.log" % args.out, "a", encoding="utf-8") as f:
        f.write("%s  total=%d  valid=%d\n" % (ts, n_all, n_ok))

    print("done. tvbox_all.json=%d  tvbox.json=%d" % (n_all, n_ok))


if __name__ == "__main__":
    main()
