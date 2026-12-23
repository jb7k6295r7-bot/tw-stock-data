# -*- coding: utf-8 -*-
"""USREG-B17（sha 2d9c7878589880f7）頻率表：分組檔數、可比率、每年分佈、乙被排除檔數。⛔ 不算任何訊號後報酬、淨值。
用法：python <本檔> <us commit> <相似度 csv> <世界檔夾> <輸出夾>。相似度見 researchUSREG_b17_sim.py。"""
import io, os, subprocess, sys
import numpy as np, pandas as pd
C, SIM, W, OUT = sys.argv[1:5]; os.makedirs(OUT, exist_ok=True); sys.path.insert(0, os.path.expanduser("~/tw-p17"))
from backtest import researchUSA4 as A4; A4.WORK = W
from backtest import researchUSC as K, researchUSC_c3 as C3
R = K.rworld(); Wd = R["Wd"]; cal = R["cal"]; ds = np.array([str(x)[:10] for x in cal]); tick = [str(x) for x in Wd["tick"]]; ix = {t: j for j, t in enumerate(tick)}; M5 = R["memb"]["只500"]
ch = pd.read_csv(io.BytesIO(subprocess.run(["git", "-C", os.path.expanduser("~/us-stock-data"), "show", f"{C}:data/item1a/ticker_chain.csv"], capture_output=True, check=True).stdout), dtype=str).fillna(""); CH = {}
for r in ch.itertuples(): CH.setdefault(r.ticker, []).append((r.date_from, r.date_to or "9999", r.chain))
def chain(t, d): z = [c for a, b, c in CH.get(t, []) if a <= d < b]; assert len(z) <= 1, (t, d, z); return z[0] if z else None
X = pd.read_csv(SIM, dtype={"chain": str, "ok": str, "prev_ok": str}); at = X.accepted_et.str[:10].to_numpy(str); late = (X.accepted_et.str[11:19] > "16:00:00").to_numpy(); i = np.searchsorted(ds, at, side="right") + late; X["av"] = np.where(at < ds[0], -1, i)       # 收件 ≤16:00 ⇒ 次一交易日
gap = (pd.to_datetime(X.period_end) - pd.to_datetime(X.prev_end)).dt.days; X["gap"] = gap; X["可比"] = X.cos.notna() & gap.between(300, 430); X["chg"] = 1 - X.cos
print("相鄰兩份期末日相差天數不在 300～430 的", int((X.cos.notna() & ~gap.between(300, 430)).sum()), "｜表單含 10-KT", int((X.cos.notna() & ((X.form == "10-KT") | (X.prev_form == "10-KT"))).sum()), "｜可比", int(X.可比.sum()))
Y = X.assign(年=X.accepted_et.str[:4]); g = Y.groupby("年"); T1 = pd.DataFrame({"份數": g.size(), "切段失敗率": g.ok.apply(lambda s: (s != "1").mean()), "可比份數": g.可比.sum(), "平均字數": g.apply(lambda d: d.words[d.ok == "1"].mean())}); q = Y[Y.可比].groupby("年").chg
for a in (.1, .5, .8, .9): T1[f"改了多少_{int(a * 100)}分位"] = q.quantile(a)
print(T1.round(4).to_string()); T1.round(5).to_csv(OUT + "/B17_filings.csv", encoding="utf-8-sig")
by = {c: d.sort_values("av") for c, d in X.groupby("chain")}
es = [int(e) for e in R["ms"] if "2016-01" <= ds[e][:7] <= "2026-08"]; S = C3.mom_scores(); BUY, KEEP, _ = K.rank_tables(S, M5); rows, G5, prev, ind = [], {}, set(), []
VV = {}
for e in es:
    d = e - 1; mem = np.flatnonzero(M5[d] if ds[d] >= "2016-01-01" else M5[e]); lo = np.searchsorted(ds, str((cal[d] - pd.DateOffset(years=1)).date())); v, st = {}, dict(無對照公司=0, 十二個月內沒有年報=0, 最近一份不可比=0)
    for j in mem:
        c = chain(tick[j], ds[d]); f = by.get(c)
        if f is None: st["無對照公司"] += 1; continue
        z = f[f.av <= d]                                      # 可用日 ≤ 月底
        if not len(z) or (z.av.iloc[-1] < lo if lo > 0 else z.accepted_et.iloc[-1][:10] < str((cal[d] - pd.DateOffset(years=1)).date())): st["十二個月內沒有年報"] += 1; continue
        if not z.可比.iloc[-1]: st["最近一份不可比"] += 1; continue
        v[j] = (z.chg.iloc[-1], z.jac.iloc[-1])
    o = sorted(v, key=lambda j: (v[j][0], tick[j])); n = len(o); grp = {j: 1 + k * 5 // n for k, j in enumerate(o)}; o2 = sorted(v, key=lambda j: (-v[j][1], tick[j])); g2 = {j: 1 + k * 5 // n for k, j in enumerate(o2)}; top = {j for j in o if grp[j] == 5}; G5[e] = top
    sec = pd.Series([K_ for K_ in (A4.sector_at(R["sec"], tick[j], int(np.datetime64(ds[d], "D").astype(np.int64)))[0] for j in top)]).fillna("不明").astype(str); ind.append(sec.value_counts()); bn = BUY.get(e, [])
    VV[e] = v                                             # 供報酬程式讀同一份分組
    rows.append(dict(持有月=ds[e][:7], 指數內=len(mem), 可排=n, **st, 最少組=sum(x == 1 for x in grp.values()), 最多組=len(top), 最多組下限=v[o[(4 * n + 4) // 5]][0] if n else np.nan, 最多組與上月相同=len(top & prev) / max(len(top), 1) if prev else np.nan, Jaccard最多組相同=len(top & {j for j in o if g2[j] == 5}) / max(len(top), 1), C3s前10檔數=len(bn), 前10落在最多組=len(set(bn) & top), 前10不可排=len([j for j in bn if j not in grp]))); prev = top
T = pd.DataFrame(rows); T.round(5).to_csv(OUT + "/B17_monthly.csv", index=False, encoding="utf-8-sig"); print(T.describe().loc[["count", "mean", "min", "max"]].T.round(4).to_string()); s = pd.concat(ind, axis=1).fillna(0).mean(axis=1).sort_values(ascending=False); print("最多組平均產業檔數", s.round(1).to_dict()); s.round(2).rename("平均檔數").to_csv(OUT + "/B17_top_sector.csv", encoding="utf-8-sig")
# 乙：只看名單，不看淨值
a = int(np.searchsorted(ds, "2016-12-30")); t0 = es[0]; t1 = int(np.searchsorted(ds, "2026-08-31")); kk = {e: KEEP[e] for e in es if e in KEEP}
def names(b): return K.book(Wd, sorted(kk), kk, b, K.N_SLOTS, t0, t1)["holds"]
h0, h1 = names({e: BUY[e] for e in kk}), names({e: [j for j in BUY[e] if j not in G5[e]] for e in kk}); ks = sorted(kk); n0 = [(e, j) for p, e in zip([None] + ks[:-1], ks) for j in set(h0[e]) - (set(h0[p]) if p else set())]; ex = [(ds[e][:7], tick[j]) for e, j in n0 if j in G5[e]]
print("C3s 第一個可排月", ds[ks[0]], next(ds[e] for e in ks if BUY[e]), "｜原版進場筆", len(n0), "其中當月落在最多組", len(ex), "｜兩版持股平均相同檔數", round(np.mean([len(set(h0[e]) & set(h1[e])) for e in ks if BUY[e]]), 2), "不同的月", sum(set(h0[e]) != set(h1[e]) for e in ks), "/", len(ks)); print(ex)
pd.DataFrame(ex, columns=["持有月", "代號"]).to_csv(OUT + "/B17_excluded_buys.csv", index=False, encoding="utf-8-sig")
