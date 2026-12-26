# -*- coding: utf-8 -*-
"""營量 v1、營飆 v1 規則簿持股的「持有中狀態標籤」前瞻紀錄簿——每週記一次，只記不用。
登錄：台股策略線 seq604 乙（sha f41166109b7152d5）；裁定 seq561 §三、seq562 核（N＋0、只往後記）。
⛔ 不改任何買賣、⛔ 不進 LINE、⛔ 不當賣訊、⛔ 不判定（2029-01 才看，上限描述）。stdout 不印報酬。

起點：2027-01-04（2027 年第一個交易日）那一週起；START_MIN 寫死，之前的週不補記。
對象：backtest/forward/yl_rule/positions.csv（規則簿，⛔ 不是使用者實際持股）。

讀法（登錄沒寫死的，回測線定、一併回報）：
 ① 每週 ＝ 週一到週日；標記日 E ＝ 該週最後一個交易日（data/meta/calendar_twse.csv）。週六之後才記（收盤後）。
 ② 那週收盤後仍持有 ＝ 進場日 ≤ E 且（未出場 或 出場日 > E）。規則是收盤賣 ⇒ 出場日 ＝ E 的那天收盤後已不在手上。
 ③ 處置次數 ＝ data/meta/disposal.csv 普通股、處置開始日落在［進場日往前第 60 個交易日, E］的筆數，同一開始日只算一次；分 0／1／2／3+。
 ④ 股東人數 ＝ 集保 1～15 級人數合計；變化率 ＝ 該週最晚資料日 ÷ 往前第 4 週最晚資料日 − 1；> +2% 增加、< −2% 減少、其餘持平；
    任一週沒有集保檔、或該檔查不到 ⇒「缺」，不硬湊。該週還沒有集保檔 ⇒ 等到下一週已有交易日才以「缺」記。
 ⑤ 出場：規則簿轉「已出場」且被標過至少一週 ⇒ exits.csv 一列；報酬用規則簿的「報酬%」（已扣成本、還原價）；
    大盤 ＝ data/history/market_tri.csv，出場日收盤 ÷ 進場日前一交易日收盤 − 1（開盤買 ⇒ 基準取前一收盤）；大盤還沒到那天 ⇒ 下次再補。
 已記的週凍結不重寫。

    cd ~/tw-p17 && PYTHONPATH=$HOME/tw-p17 ~/tw-p16/.venv/bin/python -m backtest.forward_holdlabel [--sha <main sha>]
    測試：--fwd-dir <暫存> --start 2026-10-19 --asof 2026-12-26（這兩個只准配非正式 --fwd-dir）；自測 python -m backtest.forward_holdlabel --selftest
"""
from __future__ import annotations

import argparse
import bisect
import fcntl
import io
import os
import subprocess
import tempfile

import pandas as pd

from backtest.forward_bigholder import REPO, append_csv, load_state, now_tpe, read_csv, runlog, save_state

FWD = os.path.join(REPO, "backtest", "forward", "holdlabel"); BOOK = os.path.join(REPO, "backtest", "forward", "yl_rule")
START_MIN = "2027-01-04"
WCOLS = ["週一", "標記日", "策略", "代號", "名稱", "進場日", "處置次數", "處置標籤", "股東人數", "4週前股東人數", "變化率%", "股東標籤", "集保資料日", "4週前集保資料日", "資料commit", "記錄時間（台北）"]
XCOLS = ["策略", "代號", "名稱", "進場日", "出場日", "出場報酬%", "大盤同期%", "超額%", "是否+40%", "標過週數", "最高處置標籤", "曾標股東增加", "資料commit", "記錄時間（台北）"]


def git(*a):
    return subprocess.check_output(["git", "-C", REPO, *a]).decode("utf-8")


def monday(d):
    d = pd.Timestamp(d); return (d - pd.Timedelta(days=d.weekday())).strftime("%Y-%m-%d")


def shift(d, n):
    return (pd.Timestamp(d) + pd.Timedelta(days=n)).strftime("%Y-%m-%d")


def disp_n(starts, cal, ent, E):
    """starts：該檔處置開始日集合；cal：交易日字串已排序；ent：進場日。"""
    lo = cal[max(0, bisect.bisect_left(cal, ent) - 60)]
    return sum(1 for x in starts if lo <= x <= E)


def lab_d(n):
    return "3+" if n >= 3 else str(n)


def lab_h(now, old):
    if not now or not old:
        return "", "缺"
    r = now / old - 1                                      # 門檻用整數比（102/100 − 1 在浮點會略大於 0.02）
    return "%.3f" % (r * 100), "增加" if now * 100 > old * 102 else ("減少" if now * 100 < old * 98 else "持平")


def held(P, E):
    return P[(P["進場日"] <= E) & ((P["狀態"] != "已出場") | (P["出場日"] > E))]


def run(a):
    os.makedirs(a.fwd_dir, exist_ok=True); sha = git("rev-parse", a.sha or "origin/main").strip(); asof = a.asof or now_tpe()[:10]
    show = lambda p: git("show", f"{sha}:{p}")
    cal = sorted(x.split(",")[0] for x in show("data/meta/calendar_twse.csv").splitlines()[1:] if x.strip()); cal = [d for d in cal if d <= asof]
    td = {}
    for f in git("ls-tree", "--name-only", sha, "data/tdcc/").split():
        d = os.path.basename(f)[:-4]
        if f.endswith(".csv") and d <= asof:
            td[monday(d)] = max(td.get(monday(d), ""), d)
    W = read_csv(a.fwd_dir, "weekly.csv", WCOLS); st = load_state(a.fwd_dir); done = set(st.get("已記週", []))
    P = pd.read_csv(os.path.join(a.book, "positions.csv"), dtype=str, keep_default_na=False, encoding="utf-8-sig")
    book_to = pd.read_csv(os.path.join(a.book, "equity.csv"), dtype=str, encoding="utf-8-sig").iloc[:, 0].max()
    ends = {}
    for d in cal:
        if monday(d) >= monday(a.start) and d >= a.start:
            ends[monday(d)] = d
    todo = []
    for m, E in sorted(ends.items()):
        if m in done:
            continue
        if asof < shift(m, 5) or E > book_to or (m not in td and cal[-1] < shift(m, 7)):
            break                                          # 還沒收週、規則簿還沒算到、或集保還沒進 ⇒ 等；只依序記，不跳週
        todo.append((m, E))
    new = 0; cache = {}
    if todo:
        D = pd.read_csv(io.StringIO(show("data/meta/disposal.csv")), dtype=str); D = D[D["sec_kind"] == "普通股"]
        starts = D.groupby("stock_id")["start_date"].agg(set).to_dict()

        def ppl(d):
            if d not in cache:
                t = pd.read_csv(io.StringIO(show(f"data/tdcc/{d}.csv")), dtype={"stock_id": str}); cache[d] = t[t["level"] <= 15].groupby("stock_id")["people"].sum().to_dict()
            return cache[d]
        for m, E in todo:
            d1, d0 = td.get(m, ""), td.get(shift(m, -28), ""); rows = []
            for r in held(P, E).itertuples(index=False):
                r = dict(zip(P.columns, r)); n = disp_n(starts.get(r["代號"], ()), cal, r["進場日"], E)
                p1 = int(ppl(d1).get(r["代號"], 0)) if d1 else 0; p0 = int(ppl(d0).get(r["代號"], 0)) if d0 else 0; chg, h = lab_h(p1, p0)
                rows.append({"週一": m, "標記日": E, "策略": r["策略"], "代號": r["代號"], "名稱": r["名稱"], "進場日": r["進場日"], "處置次數": n, "處置標籤": lab_d(n), "股東人數": p1 or "", "4週前股東人數": p0 or "",
                             "變化率%": chg, "股東標籤": h, "集保資料日": d1, "4週前集保資料日": d0, "資料commit": sha[:10], "記錄時間（台北）": now_tpe()})
            append_csv(a.fwd_dir, "weekly.csv", WCOLS, rows); done.add(m); st["已記週"] = sorted(done); save_state(a.fwd_dir, st); new += 1
            runlog(a.fwd_dir, f"記 {m} 週（標記日 {E}）：持股 {len(rows)} 筆、缺股東人數 {sum(x['股東標籤'] == '缺' for x in rows)} 筆；資料 {sha[:10]}")
        W = read_csv(a.fwd_dir, "weekly.csv", WCOLS)
    X = read_csv(a.fwd_dir, "exits.csv", XCOLS); have = set(zip(X["策略"], X["代號"], X["進場日"])); out = []; key = ["策略", "代號", "進場日"]
    if len(W):
        g = W.groupby(key); tri = None
        for r in P[(P["狀態"] == "已出場") & (P["出場日"] <= asof)].to_dict("records"):
            k = (r["策略"], r["代號"], r["進場日"])
            if k in have or k not in g.groups:
                continue
            if tri is None:
                tri = pd.read_csv(io.StringIO(show("data/history/market_tri.csv")), usecols=["date", "close"]).drop_duplicates("date", keep="last").set_index("date")["close"].astype(float).to_dict()
            b = cal[bisect.bisect_left(cal, r["進場日"]) - 1]
            if r["出場日"] not in tri or b not in tri:
                continue
            q = g.get_group(k); ret = float(r["報酬%"]); mk = (tri[r["出場日"]] / tri[b] - 1) * 100
            out.append({**{c: r[c] for c in ("策略", "代號", "名稱", "進場日", "出場日")}, "出場報酬%": r["報酬%"], "大盤同期%": "%.4f" % mk, "超額%": "%.4f" % (ret - mk), "是否+40%": int(ret >= 40), "標過週數": len(q),
                        "最高處置標籤": max(q["處置標籤"]), "曾標股東增加": int((q["股東標籤"] == "增加").any()), "資料commit": sha[:10], "記錄時間（台北）": now_tpe()})
        if out:
            append_csv(a.fwd_dir, "exits.csv", XCOLS, out); runlog(a.fwd_dir, f"出場補記 {len(out)} 筆")
    print(f"狀態標籤：新記 {new} 週、出場 {len(out)} 筆；累計 {len(done)} 週" if new or out else f"狀態標籤：沒有要記的（起點 {a.start}、累計 {len(done)} 週）")


def selftest():
    cal = [d.strftime("%Y-%m-%d") for d in pd.bdate_range("2026-01-01", "2026-12-31")]; ent = cal[100]; E = cal[120]
    assert disp_n({cal[40], cal[39], E, cal[121]}, cal, ent, E) == 2                      # 往前第 60 日含、第 61 日不含、E 含、E 之後不含
    assert [lab_d(n) for n in (0, 1, 2, 3, 9)] == ["0", "1", "2", "3+", "3+"]
    assert [lab_h(*x)[1] for x in ((103, 100), (102, 100), (98, 100), (97, 100), (0, 100), (5, 0))] == ["增加", "持平", "持平", "減少", "缺", "缺"]
    P = pd.DataFrame({"進場日": ["2026-01-05", "2026-01-05", "2026-01-05", "2026-01-12"], "出場日": ["", "2026-01-09", "2026-01-12", ""], "狀態": ["持有中", "已出場", "已出場", "持有中"]})
    assert list(held(P, "2026-01-09").index) == [0, 2]                                    # 當天收盤賣掉的不標、還沒進場的不標
    assert monday("2027-01-10") == "2027-01-04" and shift("2027-01-04", -28) == "2026-12-07"
    with tempfile.TemporaryDirectory() as t:                                             # 正式起點前一定不記、連跑兩次不重複
        run(argparse.Namespace(fwd_dir=t, sha=None, asof="2026-12-26", start=START_MIN, book=BOOK)); assert not os.path.exists(os.path.join(t, "weekly.csv"))
        a = argparse.Namespace(fwd_dir=t, sha=None, asof="2026-12-26", start="2026-11-30", book=BOOK); run(a); n = len(read_csv(t, "weekly.csv", WCOLS)); run(a); assert n and n == len(read_csv(t, "weekly.csv", WCOLS))
    print("自測全過")


def main():
    p = argparse.ArgumentParser(); p.add_argument("--sha"); p.add_argument("--fwd-dir", default=FWD); p.add_argument("--start", default=START_MIN); p.add_argument("--asof"); p.add_argument("--book", default=BOOK); p.add_argument("--selftest", action="store_true")
    a = p.parse_args()
    if a.selftest:
        return selftest()
    if os.path.realpath(a.fwd_dir) == os.path.realpath(FWD) and (a.start != START_MIN or a.asof or a.book != BOOK):
        raise SystemExit("⛔ --start／--asof／--book 只准配非正式 --fwd-dir")
    os.makedirs(os.path.expanduser("~/.cache"), exist_ok=True)
    with open(os.path.expanduser("~/.cache/forward_holdlabel.lock"), "w") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX); run(a)


if __name__ == "__main__":
    main()
