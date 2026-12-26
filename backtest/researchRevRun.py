# -*- coding: utf-8 -*-
"""營收連續 6 個月創 24 月新高＋近四季營業現金流為正，之後 60 日股價會不會跟（使用者 2026-12-26：個人要用、跟策略無關，換一批股票試；⛔ 不判、不計 N、不是策略）。回測線。

    cd ~/tw-p17 && PYTHONPATH=~/tw-p17 ~/tw-p16/.venv/bin/python -m backtest.researchRevRun [--procs 3]

═══ 讀法（⭐ 看任何報酬前寫死；條件來自 resultsYLfeat 的 567 筆，那批不再使用）═══
 ⚠ 改過一次：原定「連 6 個月、只用營量沒買過的股票」，只看檔數發現沒買過的 922 檔只有 12 檔、21 股月出現過，驗不了；在看任何報酬前改成下面這版。
 樣本 ①「沒買過」：2016-02 起，營量 v1 從沒出過訊號的上市櫃普通股（含已下市）。②「其他主窗」：同期全部普通股，扣掉那 567 筆第 60 日前後 92 天內的股月（不重看看過的那段）。③「早年」：2005-07～2014-12 上市股（2013 前沒有現金流 ⇒ 只看連續創高）。① 是 ② 的一部分。
 每個月營收可用日 s（次月 10 日後第一個交易日的前一日；2026-01 期起 15 日）收盤分組，隔天開盤買，第 60 根有成交的收盤賣；另附 20、120。還原價，不扣成本（各組一樣）。
 資格：s 前 250 根以上、20 日平均成交額 ≥ 1,000 萬、近 30 期營收齊全且 ＞0。持有期內有硬斷點剔除並計數；中途下市用最後收盤。
 創高 ＝ 當期 ≥ 前 24 期最高。甲 ＝ 到最新一期連續 ≥3 期創高，且最新已上傳財報近四季營業現金流 ＞0（③ 不看現金流）。乙 ＝ 最新一期創高、連續 1～2 期。丙 ＝ 最新一期沒創高。甲6 ＝ 甲裡連 6 期的，附列。
 比較：每月等權平均後相減（甲 ≥3 檔的月才算），甲−乙、甲−丙、乙−丙；Newey-West 落後 3 個月 95% 區間。
 「股價有跟」＝ ② 甲−乙（60 日）區間不含 0 且為正，且 ③ 同號。其他照實寫。"""
from __future__ import annotations

import argparse
import glob
import json
import os
from multiprocessing import Pool

import numpy as np
import pandas as pd

from . import data as D
from .researchC19 import nw
from .researchLongPool import load_filing, qkey

HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "resultsRevRun"); H = os.path.expanduser
MAIN = glob.glob(H("~/h2data/edc6f8002f*"))[0] + "/data"; EARLY = H("~/earlydata/3edc0e2206/main/data"); META = H("~/h2data/ylfeat/data"); HS = (20, 60, 120); _W: dict = {}


def revenue():
    fs = glob.glob(f"{EARLY}/mops/revenue_hist/*.csv") + glob.glob(f"{META}/mops/revenue_hist/*.csv"); x = pd.concat([pd.read_csv(f, dtype=str, usecols=["stock_id", "period", "當月營收"]) for f in fs if not f.endswith("_esb.csv")]); x["v"] = pd.to_numeric(x["當月營收"], errors="coerce")
    d = pd.read_csv(f"{META}/meta/revenue_delisted/revenue_delisted.csv", dtype=str); d["v"] = pd.to_numeric(d.revenue_k, errors="coerce"); return pd.concat([x[["stock_id", "period", "v"]], d[["stock_id", "period", "v"]]]).dropna().drop_duplicates(["stock_id", "period"], keep="first").pivot(index="period", columns="stock_id", values="v").sort_index()


def one(a):
    sid, mk = a; D.DATA = _W["data"]; cal = _W["cal"]; st = D.load_stock(sid, mk, cal)
    if st is None or sid not in _W["rev"]: return []
    df = st.df; tix = np.flatnonzero(df["traded"].to_numpy(bool)); C = df["close"].ffill().to_numpy(float); O = df["open"].to_numpy(float); A = pd.to_numeric(df["amount"], errors="coerce").fillna(0).to_numpy(float); cs = np.r_[0, np.cumsum(A)]; bad = sorted({b["pos"] for b in D.breakpoints(df, st.event_dates) if D.applies(b)} | set(tix[1:][np.diff(tix) > 5])); v = _W["rev"][sid]; oc = _W["oc"].get(sid, []); out = []; last_ok = _W["dead"].get(sid)
    for k, s in _W["av"].items():
        if k < 29 or s < 20: continue
        w = v[k - 29:k + 1]; j = int(np.searchsorted(tix, s, side="right"))
        if not (np.isfinite(w).all() and (w > 0).all()) or j < 250 or s - tix[j - 1] > 3 or (cs[s + 1] - cs[s - 19]) / 20 < 1e7: continue
        run = 0
        while run < 6 and w[29 - run] >= w[5 - run:29 - run].max(): run += 1
        o = [x for d, x in oc if d < cal[s] and (cal[s] - d).days < 200]; r = {"sid": sid, "k": k, "s": str(cal[s])[:10], "run": run, "ocf": o[-1] if o else np.nan}
        if j >= len(tix) or tix[j] - s > 5 or not np.isfinite(O[tix[j]]): continue
        for h in HS:
            e = j + h - 1
            if e < len(tix): y = int(tix[e])
            elif last_ok is not None: y = int(tix[-1])
            else: r[f"r{h}"] = np.nan; continue
            i = np.searchsorted(bad, s, side="right"); hit = i < len(bad) and bad[i] <= y; r[f"r{h}"] = np.nan if hit else C[y] / O[tix[j]] - 1; r[f"b{h}"] = hit
        out.append(r)
    return out


def sample(nm, data, rev, w0, w1, drop, oc, procs):
    D.DATA = data; cal = D.load_calendar(); per = list(rev.index); av = {}
    for k, p in enumerate(per):
        y, m = int(p[:4]), int(p[5:]); y, m = (y + 1, 1) if m == 12 else (y, m + 1); e = int(cal.searchsorted(pd.Timestamp(y, m, 15 if p >= "2026-01" else 10), side="right"))
        if 0 < e < len(cal) and w0 <= str(cal[e - 1])[:10] <= w1: av[k] = e - 1
    U = D.load_universe(); U = U[~U.stock_id.isin(drop)]; dead = {r.stock_id: 1 for r in U.itertuples() if r.last_seen < cal[-1] - pd.Timedelta(days=30)}; _W.update(data=data, cal=cal, rev={s: rev[s].to_numpy(float) for s in rev.columns}, av=av, oc=oc, dead=dead)
    with Pool(procs) as p: X = pd.DataFrame([r for v in p.map(one, list(zip(U.stock_id, U.market)), chunksize=16) for r in v])
    X["樣本"] = nm; X["m"] = X.s.str[:7]; X["g"] = np.where(X.run == 0, "丙", np.where((X.run >= 3) & ((X.ocf > 0) | (nm == "早年")), "甲", np.where(X.run >= 3, "連3但現金流沒過", "乙"))); return X


def summ(X, h):
    c = f"r{h}"; Y = X[X[c].notna()]; T = {g: {"筆": len(v), "檔": int(v.sid.nunique()), "平均": float(v[c].mean()), "中位": float(v[c].median()), "上漲比": float((v[c] > 0).mean()), "漲20%以上": float((v[c] >= .2).mean()), "跌10%以上": float((v[c] <= -.1).mean())} for g, v in [*Y.groupby("g"), ("全部", Y)]}
    T["甲6"] = (lambda v: {"筆": len(v), "檔": int(v.sid.nunique()), "平均": float(v[c].mean()), "中位": float(v[c].median()), "上漲比": float((v[c] > 0).mean())} if len(v) else {"筆": 0})(Y[(Y.g == "甲") & (Y.run == 6)])
    M = Y.groupby(["m", "g"])[c].agg(["mean", "size"]).unstack(); n = M["size"].fillna(0); md = lambda z: {"月": int(len(z)), "平均差": float(z.mean()), "95%": nw(z.to_numpy(), 3)["95%"], "贏的月": float((z > 0).mean())} if len(z) > 6 else {"月": int(len(z))}
    for a, b in (("甲", "乙"), ("甲", "丙"), ("乙", "丙")):
        ok = (n[a] >= 3) & (n[b] >= 3); d = (M["mean"][a] - M["mean"][b])[ok]; T[f"{a}−{b}"] = md(d)
        if len(d) > 16: q = len(d) // 2; T[f"{a}−{b} 前半"], T[f"{a}−{b} 後半"] = md(d.iloc[:q]), md(d.iloc[q:]); T[f"{a}−{b} 分界"] = d.index[q]
    return T


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--procs", type=int, default=3); a = ap.parse_args(); os.makedirs(OUT, exist_ok=True); rev = revenue(); fd, _ = load_filing(META); bought = set(pd.read_pickle(H("~/runlogs/ylfeat_pop.pkl")).sid)
    x = pd.concat([pd.read_csv(f, dtype={"stock_id": str}, usecols=["stock_id", "period", "report", "operating_cash_flow_ytd"]) for f in glob.glob(f"{META}/meta/fs_xbrl/fs_xbrl_*.csv")]); x["_r"] = (x.report != "cr").astype(int); x = x.sort_values(["stock_id", "period", "_r"]).drop_duplicates(["stock_id", "period"]); oc = {}
    for s, g in x.groupby("stock_id"):
        v = {qkey(p[:4], p[5]): z for p, z in zip(g.period, g.operating_cash_flow_ytd)}; L = []
        for q, z in v.items():
            t = z if q % 4 == 3 else z + v.get(q - q % 4 - 1, np.nan) - v.get(q - 4, np.nan)
            if (s, q) in fd and np.isfinite(t): L.append((pd.Timestamp(fd[(s, q)]).normalize(), float(t)))
        oc[s] = sorted(L)
    Z = sample("其他主窗", MAIN, rev, "2015-07-01", "2026-12-31", set(), oc, a.procs); sn = pd.read_csv(os.path.join(HERE, "resultsYLfeat", "rows.csv.gz"), dtype={"sid": str}); W = {k: pd.to_datetime(g.x60d).to_numpy() for k, g in sn.groupby("sid")}; ds = pd.to_datetime(Z.s).to_numpy(); seen = np.array([any(abs((d - u) / np.timedelta64(1, "D")) <= 92 for u in W.get(i, [])) for i, d in zip(Z.sid, ds)]); print("扣掉看過的股月", int(seen.sum())); Z = Z[~seen].reset_index(drop=True); N = Z[~Z.sid.isin(bought)].assign(樣本="沒買過").reset_index(drop=True)
    X = [N, Z, sample("早年", EARLY, rev, "2005-07-01", "2014-12-31", set(), {}, a.procs)]; J = {}
    for z in X:
        n = z["樣本"].iloc[0]; J[n] = {"股月": len(z), "檔": int(z.sid.nunique()), "起迄": [z.s.min(), z.s.max()], "硬斷點剔除(60日)": int(z.b60.fillna(False).astype(bool).sum()), **{f"{h}日": summ(z, h) for h in HS}}
    pd.concat(X).to_csv(f"{OUT}/rows.csv.gz", index=False, float_format="%.6g"); json.dump(J, open(f"{OUT}/summary.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for n, z in J.items():
        print("=====", n, {k: v for k, v in z.items() if not k.endswith("日")})
        for h in HS:
            for g, v in z[f"{h}日"].items(): print(h, g, v if isinstance(v, str) else {k: ([round(i, 4) for i in u] if isinstance(u, list) else round(u, 4)) for k, u in v.items()})


if __name__ == "__main__":
    main()
