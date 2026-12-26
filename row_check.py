#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""row_check.py — 當天日檔的「內容怪不怪」檢查（只讀，不連網）。

    python3 row_check.py [--date 2026-12-24] [--days 1]

⭐ 2026-12-26 審查：下面每一條都是在歷史裡真的找到過、而當時沒有任何燈亮的：
① 漲跌停價格表整天是前一天的舊值（上櫃 2015-11-23）
② 發行股數官方少一位或多一位（3717、4572 各掛了好幾個月）
③ 同一天同一檔兩列（變更交易表 3520、融資表 4739）
④ 欄位沒加引號 ⇒ 一列斷成好幾列（停止買賣表 43 天）
⑤ 開盤競價基準不等於前一日收盤，卻沒有除權息／減資事件（910322 2024-06-12 漏除息）
"""
import argparse
import csv
import io
import os
import sys

import runlog

HERE = os.path.dirname(os.path.abspath(__file__))
# 這些表同一天同一檔本來就可以多列（一列一個原因或一個借券商）
MULTI = {"marginratio", "sbl", "otcsbl", "instamt", "otcinstamt", "marginmkt", "breadth",
         "reduce", "otcreduce"}           # 減資表官方同一列會給兩次，adjust.py 已處理
EVENTS = ("exright", "otcexright", "reduce", "otcreduce", "parvalue", "otcparvalue", "etfsplit")


def rows(p):
    if not os.path.exists(p):
        return []
    with io.open(p, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def num(s):
    try:
        return float(str(s).replace(",", ""))
    except ValueError:
        return None


def common(c):
    return len(c) == 4 and c.isdigit() and c[0] != "0"


def stale_limits(cur, prev):
    """→ (相同檔數, 比得到的檔數)。漲停價兩天都一樣的比例；平常只有沒成交、沒漲跌的才會相同"""
    f = lambda r: r.get("limit_up") or r.get("next_limit_up")          # 上櫃表的欄名不同
    a = {r["stock_id"]: f(r) for r in prev if common(r["stock_id"]) and f(r)}
    b = {r["stock_id"]: f(r) for r in cur if common(r["stock_id"]) and f(r)}
    k = set(a) & set(b)
    return sum(a[c] == b[c] for c in k), len(k)


def share_jumps(cur, prev):
    """股數變成 4 倍以上或 1/4 以下，而且市值也跟著跳（減資、變更面額時股價會反向動 ⇒ 市值不變）"""
    a = {r["stock_id"]: r for r in prev if common(r["stock_id"])}
    out = []
    for r in cur:
        o = a.get(r["stock_id"])
        if not o:
            continue
        s0, s1, c0, c1 = (num(x) for x in (o["shares"], r["shares"], o["close"], r["close"]))
        if not (s0 and s1 and c0 and c1):
            continue
        q, m = s1 / s0, (s1 * c1) / (s0 * c0)
        if (q > 4 or q < 0.25) and (m > 3 or m < 1 / 3):
            out.append("%s %s %d→%d" % (r["stock_id"], r["name"], s0, s1))
    return out


def base_gaps(limits, events):
    """開盤競價基準與前一日收盤差超過 1%（且超過 0.05 元），當天卻沒有任何事件"""
    out = []
    for r in limits:
        b, c = num(r.get("open_base")), num(r.get("prev_close"))
        if b and c and abs(b - c) > max(0.0501, c * 0.01) and r["stock_id"] not in events:
            out.append("%s 前收 %s 基準 %s" % (r["stock_id"], r["prev_close"], r["open_base"]))
    return out


def shape(p):
    """→ (欄數不對的列數, 重複的代號)"""
    with io.open(p, encoding="utf-8-sig", newline="") as f:
        rd = list(csv.reader(f))
    if not rd:
        return 0, []
    h, bad, seen, dup = rd[0], 0, set(), []
    ks = [h.index(x) for x in ("stock_id", "market") if x in h]
    for r in rd[1:]:
        if len(r) != len(h):
            bad += 1
        elif "stock_id" in h:
            k = tuple(r[i] for i in ks)
            if k in seen:
                dup.append(k[0])
            seen.add(k)
    return bad, dup


def check_day(uni, day, prev):
    """→ [(名稱, ok, 說明)]"""
    u = lambda d, x: os.path.join(uni, d, x + ".csv")
    out, ev = [], set()
    # 颱風假那天的除權息，官方仍記在原定日 ⇒ 前一交易日之後、到今天為止的事件都算
    for e in EVENTS:
        d = os.path.join(uni, e)
        for x in sorted(os.listdir(d)) if os.path.isdir(d) else ():
            if prev < x[:10] <= day and x.endswith(".csv"):
                ev |= {r["stock_id"] for r in rows(os.path.join(d, x))}
    ev |= {r["stock_id"] for m in ("twse", "tpex") for r in rows(os.path.join(uni, "..", "meta", "manual_exright_" + m, "manual_exright.csv"))
           if prev < r["date"] <= day}
    for d, nm in (("pricelimit", "上市"), ("otcpricelimit", "上櫃")):
        cur = rows(u(d, day))
        if not cur:
            continue
        s, n = stale_limits(cur, rows(u(d, prev)))
        out.append((nm + "漲跌停價不是前一天的舊值", n == 0 or s * 2 < n, "與前一天相同 %d／%d 檔" % (s, n)))
        if "open_base" not in cur[0]:          # 上櫃這張表沒有開盤基準
            continue
        g = base_gaps(cur, ev)
        out.append((nm + "開盤基準與前收對得上，或有除權息減資事件", not g, "、".join(g[:8]) or "全部對得上"))
    j = share_jumps(rows(u("daily", day)), rows(u("daily", prev)))
    out.append(("發行股數沒有突然差好幾倍", not j, "、".join(j[:8]) or "沒有"))
    bads, dups = [], []
    for d in sorted(os.listdir(uni)):
        p = u(d, day)
        if os.path.exists(p):
            b, k = shape(p)
            if b:
                bads.append("%s %d 列" % (d, b))
            if k and d not in MULTI:
                dups.append("%s %s" % (d, "、".join(k[:4])))
    out.append(("每一列的欄數都對", not bads, "、".join(bads) or "全部對"))
    out.append(("同一天同一檔只有一列", not dups, "；".join(dups) or "沒有重複"))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default="")
    ap.add_argument("--days", type=int, default=1)
    a = ap.parse_args()
    uni = os.path.join(HERE, "data", "universe")
    ds = sorted(x[:10] for x in os.listdir(os.path.join(uni, "daily")) if x[:2] == "20")
    if a.date:
        ds = [x for x in ds if x <= a.date]
    rl = runlog.Run("row_check")
    for i in range(max(1, len(ds) - a.days), len(ds)):
        for nm, ok, msg in check_day(uni, ds[i], ds[i - 1]):
            rl.check("%s %s" % (ds[i], nm), ok, msg)
    return rl.finish()


if __name__ == "__main__":
    sys.exit(main())
