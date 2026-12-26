# -*- coding: utf-8 -*-
"""每晚名單外殼用的小工具（回測線 2026-12-27，五人檢查後加）：休市判讀、當日價量到齊檢查。⛔ 不選股、不寫檔。
  python -m backtest.nightly_util expected <今天 YYYY-MM-DD> <holiday_schedule.csv>   ⇒ 印出預期資料日
  python -m backtest.nightly_util complete <data 夾>                                   ⇒ 沒到齊印一行 ⚠；到齊不印
"""
from __future__ import annotations

import csv
import os
import re
import sys

import pandas as pd

MIN_RATIO = 0.95      # 2015 起 2,919 個交易日只有週六補班那天低於 98%；95% 不會誤擋


def is_closed(date, name, note):
    """休市表一列 ⇒ True＝那天休市。名稱含「開始交易／最後交易」原則上是交易日；附註寫「市場無交易」時要看它講的是哪天：
    沒寫月日、或寫到的就是這天 ⇒ 休市；寫的是別天（2027-02-01 的附註講 2月2日、2月3日）⇒ 這天照常交易。"""
    name, note = name or "", note or ""
    if not any(k in name for k in ("開始交易", "最後交易")):
        return True
    if "無交易" not in note:
        return False
    days = {(int(m), int(d)) for m, d in re.findall(r"(\d{1,2})月(\d{1,2})日", note)}
    return not days or (int(date[5:7]), int(date[8:10])) in days


def holiday_sets(path):
    """⇒ (休市日 set, 特別標明的交易日 set)。"""
    hol, trade = set(), set()
    if os.path.exists(path):
        h = pd.read_csv(path, dtype=str)
        h = h[h["date"].astype(str).str.match(r"^\d{4}-\d{2}-\d{2}$", na=False)]
        for d, n, t in zip(h["date"], h["name"].fillna(""), h["note"].fillna("")):
            (hol if is_closed(d, n, t) else trade).add(d)
    return hol, trade


def expected(today, path):
    """今天之前最近一個該有收盤資料的日子。"""
    hol, trade = holiday_sets(path)
    d = pd.Timestamp(today) - pd.Timedelta(days=1)
    while (d.weekday() >= 5 and d.strftime("%Y-%m-%d") not in trade) or d.strftime("%Y-%m-%d") in hol:
        d -= pd.Timedelta(days=1)
    return d.strftime("%Y-%m-%d")


def _tail(path, size=4096):
    with open(path, "rb") as f:
        f.seek(0, 2); n = f.tell(); f.seek(max(0, n - size))
        s = f.read().decode("utf-8", "ignore").splitlines()
    return s[1:] if n > size else s


def complete(data):
    """最後交易日有價的檔數 ÷ 前一交易日，上市、上櫃分開；低於 MIN_RATIO ⇒ 回一行警告，否則 None。"""
    cal = [r[0] for r in csv.reader(open(os.path.join(data, "meta", "calendar_twse.csv"), encoding="utf-8-sig")) if r and re.match(r"\d{4}-", r[0])]
    last, prev = cal[-1], cal[-2]
    cnt = {}
    base = os.path.join(data, "stocks")
    for fn in os.listdir(base):
        if not fn.endswith(".csv") or fn.startswith("_"):
            continue
        for ln in _tail(os.path.join(base, fn)):
            a = ln.split(",", 4)
            if len(a) > 3 and a[0] in (last, prev):
                k = (a[3], a[0]); cnt[k] = cnt.get(k, 0) + 1
    bad = []
    for mk, nm in (("twse", "上市"), ("tpex", "上櫃")):
        p, c = cnt.get((mk, prev), 0), cnt.get((mk, last), 0)
        if p and c < MIN_RATIO * p:
            bad.append(f"{nm} {c}／前一日 {p} 檔")
    return f"{last} 的價量還沒到齊（{'、'.join(bad)}），這份名單可能不準，等下一班重產" if bad else None


if __name__ == "__main__":
    if sys.argv[1] == "expected":
        print(expected(sys.argv[2], sys.argv[3]))
    elif sys.argv[1] == "complete":
        m = complete(sys.argv[2])
        if m:
            print(m)
