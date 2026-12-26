#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""repair_20261226.py — 2026-12-26 審查找到的壞列，一次修好（可重跑；修過的再跑不會變）。

    python3 repair_20261226.py          # backfill.yml mode=repair-1226

1. universe/stophalt：原因欄的換行沒加引號 ⇒ 43 個日檔被切成好幾列 ⇒ 併回一列
2. universe/otcmargin 2016-09-26：官方把 006201 寫成 6201 ⇒ 改回（6201 是上市，那天自己有一列）；
   stocks_margin/6201、006201 同步；meta/margin_membership.csv 由 margin_universe.py 重算
3. universe/margin 2017-09-07 多一列上櫃的 4739（轉上市前一天的重複，內容與上櫃檔完全相同）⇒ 刪；stocks_margin/4739 重複列同步
4. universe/chtm 2019-01-02～07：3520 官方給兩列（一列說停止交易、一列說變更交易）；日檔那四天都有成交 ⇒ 留沒有停止交易的那列
"""
import glob
import io
import os
import re
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")


def rd(p):
    with io.open(os.path.join(ROOT, p), encoding="utf-8", newline="") as f:
        return f.read()


def wr(p, old, new, log):
    if new != old:
        with io.open(os.path.join(ROOT, p), "w", encoding="utf-8", newline="") as f:
            f.write(new)
        log.append(p)


def join_halt(t):
    """列的開頭一定是「日期,代號,」；不是的就是上一列原因欄的下半截"""
    lines = t.replace("\r", "").split("\n")
    out = [lines[0]]
    for ln in lines[1:]:
        if re.match(r"\d{4}-\d\d-\d\d,\d", ln) or len(out) == 1:
            out.append(ln)
        else:
            out[-1] += ln.strip()
    rows = []
    for ln in out[1:]:
        if ln:
            c = ln.split(",", 6)
            c[6] = "".join(c[6].split()).replace(",", "；")
            rows.append(",".join(c))
    return "\n".join([out[0]] + rows) + "\n"


def drop(t, bad):
    return "".join(ln for ln in t.splitlines(True) if not bad(ln))


def dedup(t):
    seen, out = set(), []
    for ln in t.splitlines(True):
        if ln in seen:
            continue
        seen.add(ln)
        out.append(ln)
    return "".join(out)


def main():
    log = []
    for f in sorted(glob.glob(os.path.join(ROOT, "universe", "stophalt", "20*.csv"))):
        p = os.path.relpath(f, ROOT)
        t = rd(p)
        wr(p, t, join_halt(t), log)

    p, bad = "universe/otcmargin/2016-09-26.csv", "2016-09-26,6201,0,0,14,6611,"
    t = rd(p)
    if bad in t:
        ls = t.splitlines(True)
        fixed = [ln.replace(",6201,", ",006201,", 1) if ln.startswith(bad) else ln for ln in ls]
        wr(p, t, "".join([fixed[0]] + sorted(fixed[1:], key=lambda s: s.split(",")[1])), log)
    t = rd("stocks_margin/6201.csv")
    row = [ln for ln in t.splitlines(True) if ln.startswith(bad)]
    wr("stocks_margin/6201.csv", t, drop(t, lambda s: s.startswith(bad)), log)
    t = rd("stocks_margin/006201.csv")
    if "\n2016-09-26," not in t:
        ls = t.splitlines(True) + [(row or [bad + "0,0,0,14,0,0,0,\n"])[0].replace(",6201,", ",006201,", 1)]
        wr("stocks_margin/006201.csv", t, "".join([ls[0]] + sorted(ls[1:])), log)

    t = rd("universe/margin/2017-09-07.csv")
    if ",4739," in rd("universe/otcmargin/2017-09-07.csv"):
        wr("universe/margin/2017-09-07.csv", t, drop(t, lambda s: s.startswith("2017-09-07,4739,")), log)
    t = rd("stocks_margin/4739.csv")
    wr("stocks_margin/4739.csv", t, dedup(t), log)

    for d in ("2019-01-02", "2019-01-03", "2019-01-04", "2019-01-07"):
        p = "universe/chtm/%s.csv" % d
        t = rd(p)
        two = [ln for ln in t.splitlines(True) if ln.startswith(d + ",3520,")]
        if len(two) == 2:
            wr(p, t, drop(t, lambda s: s in two and s.rstrip().split(",")[7] == "1"), log)
    print("[repair] 改了 %d 個檔：%s" % (len(log), "、".join(log[:3] + (["…"] if len(log) > 6 else []) + log[-3:] if len(log) > 6 else log)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
