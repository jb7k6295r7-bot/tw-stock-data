# -*- coding: utf-8 -*-
"""美股「每年買去年 S&P 500 漲最多第 1 名」年初換股單（使用者 2026-10-14 跟單；2026-12-25「設個排程！」）。

由 run_daily_list.sh 規則 22 每班呼叫；只在 1 月 1～5 日動作，其他日子立刻退出。出單後不重出。
排名完全沿用 researchUSTopPrev.rank_year（point-in-time 成分、還原收盤、基準日前 5 根內要有價、不跨斷點），⛔ 不另寫規則。
世界檔用規則 20（C3s 月底）當晚建好的 ~/us_work/c3s_month/<去年 12 月底>/world/world.npz；沒有就等下一班。
輸出 _營量觀察/us_toppick_<年>.md；1/2 06:00 起仍出不了 ⇒ 寫 us_toppick_<年>_未出.md（出單後刪）。

    python -m backtest.us_toppick                                        # 正式
    python -m backtest.us_toppick --year 2026 --world <npz> --out <夾>    # 測試：用較長的世界檔重算某年
"""
from __future__ import annotations

import argparse
import datetime as dt
import glob
import json
import os
import sys

import numpy as np
import pandas as pd

MB = "/mnt/d/跨線信箱/_營量觀察"
WROOT = os.path.expanduser("~/us_work/c3s_month")
POS = os.path.expanduser("~/tw-daily-line/state/strategy_positions.json")
NAME = "去年漲最多第 1 名"


def now_tpe():
    return dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).replace(tzinfo=None)


def write(path, text):
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(path + ".tmp", path)


def holding():
    """使用者現在持有的代號（情報的部位檔）；讀不到回 None。"""
    try:
        rows = json.load(open(POS, encoding="utf-8"))["us_strategy"]
        return next(r["code"] for r in rows if r.get("strategy") == NAME) or None
    except Exception:
        return None


def pick(path, year):
    """回傳排名結果；資料不合格就丟 ValueError（原因給人看）。"""
    from backtest import researchUSC as K
    from backtest import researchUSTopPrev as TP
    z = np.load(path, allow_pickle=False)
    W = {k: z[k] for k in ("tick", "C", "valid", "m5", "pb")}
    cal = pd.DatetimeIndex(z["cal"])
    n = int(cal.searchsorted(pd.Timestamp(year, 1, 1)))          # 只看到去年底，之後的列全部切掉
    cal = cal[:n]
    for k in ("C", "valid", "m5", "pb"):
        W[k] = W[k][:n]
    s = cal[-1]
    if s.year != year - 1 or s.month != 12 or s.day < 28:
        raise ValueError(f"世界檔最後一天是 {s.date()}，不是 {year - 1} 年底")
    W["cal"] = cal
    W["CF"] = pd.DataFrame(W["C"]).ffill().to_numpy()
    v = W["valid"]
    W["first"] = np.where(v.any(0), v.argmax(0), n)
    mem = W["m5"][-1]
    got = int((mem & v[-1]).sum())
    if mem.sum() < 480 or got < 0.98 * mem.sum():
        raise ValueError(f"{s.date()} 成分股 {int(mem.sum())} 檔、有價只有 {got} 檔")
    K._RW.clear()
    K._RW.update(Wd=W, cal=cal, cpb=np.cumsum(W["pb"], axis=0, dtype=np.int32))
    e = {year: n, year - 1: int(cal.searchsorted(pd.Timestamp(year - 1, 1, 1)))}
    q = TP.rank_year(None, W, cal, e, year)
    top = [(str(W["tick"][j]), float(q["r"][j])) for j in q["order"][:5]]
    return dict(s=str(s.date()), b0=str(cal[q["b0"]].date()), top=top, n=q["排名檔數"], mem=q["成分檔數"], disc=q["揭露"], ipo=q["V-IPO前3"])


def report(year, r, held, src, ts):
    new, up = r["top"][0]
    if held is None:
        act = f"新的第 1 名是 **{new}**（讀不到現在持有哪一檔，請情報自己比對）"
    elif held == new:
        act = f"**續抱 {held}**，不用換"
    else:
        act = f"**{held} 換成 {new}**"
    L = [f"# 美股「{NAME}」{year} 年：{act.replace('**', '')}", "",
         f"**寄件**：回測線（us_toppick.py 自動）　**台北時戳**：{ts}　**收**：情報（推 LINE）", "",
         f"- {act}。" + ("" if held == new else f"{year} 年第一個美股交易日開盤執行。"),
         f"- {new} 在 {r['b0']}～{r['s']} 漲 {up:+.1%}（還原收盤）。",
         "- 前 5 名：" + "、".join(f"{t} {x:+.1%}" for t, x in r["top"]),
         f"- 排名範圍：{r['s']} 當天的 S&P 500 成分 {r['mem']} 檔，可排 {r['n']} 檔。"]
    if len(r["top"]) > 1 and up - r["top"][1][1] < 0.02:
        L.append("- ⚠ 前兩名差不到 2 個百分點，收盤價若修正名次可能互換。")
    for d in r["disc"]:
        L.append(f"- 沒進排名但漲幅能進前 3：{d['代號']} {d['替代報酬（起點→排名日）']:+.1%}（{d['原因']}，起點 {d['替代起點']}）。照規則不算。")
    L += ["", "這個買法是使用者自己要跟的參考組：只有描述，沒有判定有效；單押一檔，過去最大回落 44.8%。描述，不是買賣建議。", "", f"資料：{src}", ""]
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--year", type=int); ap.add_argument("--world"); ap.add_argument("--out", default=MB)
    ap.add_argument("--now", help="測試用：YYYY-MM-DDTHH:MM（只能和 --out 一起用）"); ap.add_argument("--held")
    a = ap.parse_args()
    if a.now and a.out == MB:
        ap.error("--now 只能和 --out 一起用")
    now = dt.datetime.fromisoformat(a.now) if a.now else now_tpe()
    if not a.year and not (now.month == 1 and now.day <= 5):
        print(f"去年漲最多：不在 1/1～1/5（今天 {now:%Y-%m-%d}）"); return 0
    year = a.year or now.year
    f = os.path.join(a.out, f"us_toppick_{year}.md"); miss = f[:-3] + "_未出.md"
    if os.path.exists(f):
        print(f"去年漲最多：{year} 已出單"); return 0
    try:
        ws = [a.world] if a.world else sorted(glob.glob(f"{WROOT}/{year - 1}-12-*/world/world.npz"))
        if not ws:
            raise ValueError(f"{year - 1} 年 12 月底的美股資料還沒準備好")
        r = pick(ws[-1], year)
    except Exception as ex:                                       # 任何失敗都要讓人知道
        why = f"{type(ex).__name__}：{ex}"
        if now >= dt.datetime(now.year, 1, 2, 6) and not os.path.exists(miss):
            write(miss, f"# 美股「{NAME}」{year} 年換股單【還沒出】\n\n- 時間：{now:%Y-%m-%d %H:%M}（台北）\n- 原因：{why}\n- 請先不要換股；排程到 1/5 前每班重試。1/4 07:00 還沒出，請叫回測線處理。\n\n— 回測線（us_toppick.py 自動）\n")
        print(f"去年漲最多：未出（{why}）"); return 1
    write(f, report(year, r, a.held or holding(), ws[-1], f"{now:%Y-%m-%d %H:%M}"))
    if os.path.exists(miss):
        os.remove(miss)
    print(f"去年漲最多：{year} 出單 {r['top'][0][0]}｜{f}"); return 0


if __name__ == "__main__":
    sys.exit(main())
