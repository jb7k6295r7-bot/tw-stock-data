#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""fill_missing_days.py — 最近 45 天裡「交易日曆有、data/universe/daily 沒有檔」的日子，當場補抓上市櫃。

為什麼要有（2026-12-26 外部審查）：整天沒跑成的那一天，其他 feed 會照日曆自己補，
只有日檔（fetch.py）只抓最新一天 ⇒ 要等人發現、手動派 backfill。
⛔ 興櫃只有當下那一份，補不回來 ⇒ 只在 runlog 講明，不假裝補齊。
"""
import argparse
import datetime
import os
import subprocess
import sys

import feeds
import runlog

HERE = os.path.dirname(os.path.abspath(__file__))
DAILY = os.path.join(HERE, "data", "universe", "daily")


def missing(cal, have, last, days=45):
    """→ 日曆有、檔案沒有的日子（只看 last 往回 days 天，含 last；last ＝ 最新一個日檔）。

    ⛔ 只看到最新日檔為止：比它新的日子可能只是今天還沒收盤，不是漏抓。
    """
    lo = (datetime.date.fromisoformat(last) - datetime.timedelta(days=days)).isoformat()
    return sorted(d for d in set(cal) if lo <= d <= last and d not in have)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true", help="只列出，不抓")
    a = ap.parse_args()
    rl = runlog.Run("fill_missing_days")
    have = {n[:-4] for n in os.listdir(DAILY) if n.endswith(".csv")} if os.path.isdir(DAILY) else set()
    cal = feeds.trading_calendar() or []
    rl.check("讀得到日曆與日檔", bool(have and cal), f"日曆 {len(cal)} 天｜日檔 {len(have)} 個")
    if not (have and cal):
        return rl.finish()
    last = max(have)
    todo = missing(cal, have, last)
    rl.info("缺的日子", "、".join(todo) or f"無（到 {last}）")
    left = []
    for d in todo[:5]:                       # 一趟最多補 5 天，剩的下一趟接著補
        if not a.dry:
            subprocess.run([sys.executable, "backfill.py", "--run", "--start", d, "--end", d,
                            "--markets", "twse,tpex", "--saturdays", "--sleep", "5"], cwd=HERE)
        if not os.path.exists(os.path.join(DAILY, d + ".csv")):
            left.append(d)
    left += todo[5:]
    if todo:
        rl.info("⚠ 興櫃", "補回來的日子只有上市櫃；興櫃官方只給當下，⛔ 補不回來")
    rl.check("日曆有的交易日，日檔都在", not left, "還缺：" + "、".join(left) if left else "都在")
    return rl.finish()


if __name__ == "__main__":
    sys.exit(main())
