# -*- coding: utf-8 -*-
"""營量候選「第幾次創 24 個月新高」分組——次數表（台股 seq610 sha 83aec7915c032a13；裁定 seq565 二 發號、N_單筆＋1）——回測線，2026-12-26。

    cd ~/tw-p17 && PYTHONPATH=~/tw-p17 ~/tw-p16/.venv/bin/python -m backtest.researchYLnth_freq

⛔ 本檔不讀任何價格、不算任何報酬。讀法（寫死於看次數之前）：
 母體 ＝ 營量 v1 正式主窗 2017-03-02～2026-08-24（進場日）全部訊號 ＝ resultsN17/sig_edc6f/and_signals.csv.gz；不管有沒有擠進 20 檔、同檔多次訊號各算一筆。
 訊號那期 p ＝ 引擎實際用的那一期：面板 resultsN17/sig_edc6f/panel_rev.csv.gz 中該檔 signal_pos（M+1 月 10 日當天或之前最後一個交易日）≤ 訊號日的最後一列
   （某期因流動性／處置／斷點被剔出面板 ⇒ 引擎沿用前一期，照引擎）。⚠ 第一版自己推期別（10 日後第一個交易日、不看面板），209 筆當期不成立 ⇒ 錯，改讀面板；改的時候只看過次數、沒有任何報酬。某期「創新高」＝ 該期營收 ≥ 前 24 期最大值、25 期都有值（引擎 rev_hi24 同式）。
 次數 ＝ p−5～p 六期裡成立的期數；較早各期的可用日必早於訊號日 ⇒「各期用各自的可用日」自動成立。某期算不出（上市太短、缺值）⇒ 該期不算成立，另報筆數。
 對照口徑：2026-01 期起可用日改次月 15 日（全線規矩），報有幾筆會換組。
 每月中位檔數 ＝ 訊號日所在月、同組不同檔數（含 0 的月）；不重疊窗 ＝ 主窗切連續 60 個交易日一格，該組有訊號的格數；另報「貪婪排法」（訊號日間隔 ≥60 日最多可排幾個）。
"""
import os, json
import numpy as np, pandas as pd
from backtest import data as D, research34 as R34
D.DATA = os.path.expanduser("~/h2data/edc6f8002fed8803795e3486ad57db513f7e9f65/data"); OUT = "backtest/resultsYLnth"; os.makedirs(OUT, exist_ok=True)
cal = D.load_calendar(); S = pd.read_csv("backtest/resultsN17/sig_edc6f/and_signals.csv.gz", dtype={"sid": str}); print(S.columns.tolist(), len(S))
w0, w1 = int(cal.searchsorted(pd.Timestamp("2017-03-02"))), int(cal.searchsorted(pd.Timestamp("2026-08-24"))); S = S[(S.entry_pos >= w0) & (S.entry_pos <= w1)].reset_index(drop=True)
rev, _, _ = R34.load_revenue(); per = list(rev.index); V = rev.to_numpy(float); col = {c: i for i, c in enumerate(rev.columns)}
H = np.full(V.shape, np.nan)
for k in range(24, len(per)):
    w = V[k - 24:k + 1]; ok = np.isfinite(w).all(0); H[k, ok] = (w[-1, ok] >= w[:-1, ok].max(0))
PN = pd.read_csv("backtest/resultsN17/sig_edc6f/panel_rev.csv.gz", dtype={"stock_id": str}); pi = {p: k for k, p in enumerate(per)}; a10, a15 = R34.rebalance_dates(per, cal, 10), R34.rebalance_dates(per, cal, 15)
def periods(alt):
    q = PN[["stock_id", "period", "signal_pos"]].copy(); gate["面板 signal_pos 與 10 日規則不同"] = int(sum(a10[p][0] != x for p, x in zip(q.period, q.signal_pos)))
    if alt: q["signal_pos"] = [a15[p][0] if p >= "2026-01" and p in a15 else x for p, x in zip(q.period, q.signal_pos)]
    by = {s: (g.signal_pos.to_numpy(), g.period.to_numpy()) for s, g in q.sort_values(["stock_id", "signal_pos"]).groupby("stock_id")}
    return np.array([pi[by[s][1][np.searchsorted(by[s][0], p, side="right") - 1]] for s, p in zip(S.sid, S.pos)])
gate = {}
res = {}
for nm, alt in (("主", False), ("可用日15日", True)):
    K = periods(alt); M = np.array([H[k - 5:k + 1, col[s]] if s in col else np.full(6, np.nan) for k, s in zip(K, S.sid)]); res[nm] = (K, M)
K, M = res["主"]; S["period"] = [per[k] for k in K]; S["n"] = np.nansum(M, axis=1).astype(int); S["miss"] = np.isnan(M).sum(1); S["cur"] = M[:, -1]
M2 = res["可用日15日"][1]; S["n15"] = np.nansum(M2, axis=1).astype(int); g = lambda n: np.where(n <= 1, "1", np.where(n == 2, "2", "≥3")); S["組"] = g(S.n)
print("筆", len(S), "檔", S.sid.nunique(), "｜當期不成立（應為 0）", int((S.cur != 1).sum()), "｜六期有算不出的", int((S.miss > 0).sum()), "其中落在 1 組", int(((S.miss > 0) & (S["組"] == "1")).sum()), "｜15 日口徑換組", int((g(S.n15) != S["組"]).sum()), "當期變不成立", int((M2[:, -1] != 1).sum()))
sd = cal[S.pos]; S["y"] = sd.year; S["m"] = sd.to_period("M"); allm = pd.period_range(cal[w0], cal[w1], freq="M"); blk = (S.entry_pos - w0) // 60; nb = (w1 - w0 + 1) // 60
T = S.groupby(["y", "組"]).size().unstack(fill_value=0); T["合計"] = T.sum(axis=1); print(T.to_string()); rows = {}
for q, x in S.groupby("組"):
    u = np.sort(x.entry_pos.unique()); last = -99; gr = 0
    for p in u:
        if p - last >= 60: gr += 1; last = p
    mm = x.groupby("m").sid.nunique().reindex(allm, fill_value=0); rows[q] = {"筆": len(x), "占比": round(len(x) / len(S), 4), "檔": int(x.sid.nunique()), "訊號日數": len(u), "每月中位檔數": float(mm.median()), "有訊號月數": int((mm > 0).sum()), "不重疊60日格（共%d）" % nb: int(blk[x.index][blk[x.index] < nb].nunique()), "貪婪排法": gr}
F = pd.DataFrame(rows).T; print(F.to_string())
d = S.groupby(["entry_pos", "組"]).size().unstack(fill_value=0); both = (d["1"] > 0) & (d["≥3"] > 0); print("同一訊號日 1 與 ≥3 都有的日子", int(both.sum()), "／", len(d), "｜單一候選的日子", int((d.sum(axis=1) == 1).sum()), "｜這些日子的 1 組筆", int(d.loc[both, "1"].sum()), "≥3 組筆", int(d.loc[both, "≥3"].sum())); mb = S.groupby(["m", "組"]).size().unstack(fill_value=0); print("同一月 1 與 ≥3 都有", int(((mb["1"] > 0) & (mb["≥3"] > 0)).sum()), "／", len(mb))
print("閘", gate); print("次數分布", S.n.value_counts().sort_index().to_dict()); S[["sid", "pos", "entry_pos", "period", "n", "miss", "n15", "組"]].to_csv(f"{OUT}/groups.csv.gz", index=False); T.to_csv(f"{OUT}/freq_year.csv"); F.to_csv(f"{OUT}/freq.csv")
