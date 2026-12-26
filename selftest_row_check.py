#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""selftest_row_check.py — row_check 與 industry_missing 的自測（不連網）。"""
import io
import os
import sys
import tempfile

import industry_missing as I
import row_check as R

N = 0


def ck(nm, ok):
    global N
    N += not ok
    print(("ok  " if ok else "✗   ") + nm)


L = lambda c, up, base="10", prev="10": {"stock_id": c, "limit_up": up, "open_base": base, "prev_close": prev}
ck("整天舊值抓得到", R.stale_limits([L("1101", "11"), L("1102", "22")], [L("1101", "11"), L("1102", "22")]) == (2, 2))
ck("只有一檔沒動不算", R.stale_limits([L("1101", "11"), L("1102", "23")], [L("1101", "11"), L("1102", "22")]) == (1, 2))
D = lambda c, s, p: {"stock_id": c, "name": "x", "shares": s, "close": p}
ck("少一位抓得到", len(R.share_jumps([D("3717", "20784544", "20")], [D("3717", "207845445", "20")])) == 1)
ck("變更面額（股價反向）不報", R.share_jumps([D("6548", "3641310500", "31.2")], [D("6548", "364131050", "312")]) == [])
ck("減資不報", R.share_jumps([D("5364", "2498", "46")], [D("5364", "100000", "1.15")]) == [])
ck("沒有事件的除息抓得到", len(R.base_gaps([L("910322", "20", "18.30", "19.55")], set())) == 1)
ck("有事件就不報", R.base_gaps([L("910322", "20", "18.30", "19.55")], {"910322"}) == [])
ck("升降單位的差不報", R.base_gaps([L("1101", "20", "19.50", "19.55")], set()) == [])
with tempfile.TemporaryDirectory() as t:
    p = os.path.join(t, "a.csv")
    io.open(p, "w", encoding="utf-8").write("date,stock_id,reason\nd,1589,1.甲\n2.乙\nd,3520,x\nd,3520,y\n")
    ck("斷列與重複都抓得到", R.shape(p) == (1, ["3520"]))
    os.makedirs(t + "/meta"); os.makedirs(t + "/universe/daily")
    io.open(t + "/meta/industry.csv", "w", encoding="utf-8").write("stock_id\n1101\n")
    io.open(t + "/universe/daily/2026-12-24.csv", "w", encoding="utf-8").write(
        "stock_id,market\n1101,twse\n7843,twse\n0050,twse\n7999,emerging\n00981A,twse\n")
    ck("產業表缺的只算上市櫃普通股", I.missing("2026-12-24", t) == ["7843"])
print("selftest_row_check", "全過" if not N else "✗ %d" % N)
sys.exit(1 if N else 0)
