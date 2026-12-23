# -*- coding: utf-8 -*-
"""USREG-B15（sha 8aff61963dbd90e0）頻率表：每月可排檔數、十分組大小、股數年變動分佈、極端值。⛔ 不算任何訊號後報酬。
用法：python <本檔> <us commit> <世界檔夾> <輸出夾>。股數照資料庫 12-24 0018：剔除可疑值 → 還原分割（split／split_mixed／inferred）→ ticker＋cik 接 → 可用日＝filed 次一交易日。"""
import hashlib, io, os, subprocess, sys
import numpy as np, pandas as pd
C, W, OUT = sys.argv[1:4]; os.makedirs(OUT, exist_ok=True); sys.path.insert(0, os.path.expanduser("~/tw-p17"))
from backtest import researchUSA4 as A4; A4.WORK = W
from backtest import researchUSC as K
def rd(f, h=None): b = subprocess.run(["git", "-C", os.path.expanduser("~/us-stock-data"), "show", f"{C}:data/fundamentals/{f}.csv"], capture_output=True, check=True).stdout; assert h is None or hashlib.sha256(b).hexdigest()[:16] == h, f; return pd.read_csv(io.BytesIO(b), dtype=str).fillna("")
S = rd("shares_outstanding", "f774b7bd45532e1e"); P = rd("share_splits", "e8769ecb3c480ac1"); F = rd("shares_outstanding_flags", "ec5162d69b08e08c"); key = ["ticker", "cik", "as_of_date", "share_class", "accn"]; st = {"原始列": len(S)}
S = S.merge(F[key].drop_duplicates().assign(bad=1), on=key, how="left"); st["剔除可疑"] = int(S.bad.notna().sum()); S = S[S.bad.isna() & (S.share_class != "SubsidiariesMember")].copy(); S["sh"] = S.shares.astype(float)
P = P[P.kind.isin(["split", "split_mixed", "inferred"])]; P["f"] = P.share_factor.astype(float); st["分割筆"] = len(P); adj = np.ones(len(S)); kk = (S.ticker + "|" + S.cik).to_numpy(); ao = S.as_of_date.to_numpy(str)
pos = pd.Series(range(len(S)), index=kk).groupby(level=0).apply(lambda s: s.to_numpy())
for r in P.itertuples():
    q = pos.get(r.ticker + "|" + r.cik)
    if q is not None: adj[q[ao[q] < r.adjust_before]] *= r.f
S["sh"] *= adj; S = S.sort_values(["filed", "accn"]); S = S.drop_duplicates(["ticker", "cik", "as_of_date", "share_class"], keep="first")      # 同一天兩份取 filed 最早
g = S.groupby(["ticker", "cik", "as_of_date", "filed", "accn"]); G = g.agg(sh=("sh", "sum"), cls=("share_class", lambda x: "+".join(sorted(x)))).reset_index().sort_values(["ticker", "filed", "as_of_date"]); by = {t: d.reset_index(drop=True) for t, d in G.groupby("ticker")}
CM = {}
for g_, f_ in ((5, "cik_map"), (4, "cik_map_sp400")):                                   # 當天在哪個指數 ⇒ 用那張表的分段（代號會換公司）
    for r in rd(f_).itertuples():
        if r.cik: CM.setdefault((g_, r.ticker), []).append((r.seg_from or "0", r.seg_to or "9", r.cik))
def cik(t, d, s5): z = [c for a, b, c in CM.get((5 if s5 else 4, t), []) if a <= d < b]; assert len(set(z)) <= 1, (t, d, z); return z[0] if z else None
R = K.rworld(); Wd = R["Wd"]; cal = R["cal"]; ds = np.array([str(x)[:10] for x in cal]); tick = [str(x) for x in Wd["tick"]]; m5, m4 = R["memb"]["只500"], R["memb"]["只400"]
es = [int(e) for e in R["ms"] if "2016-01" <= ds[e][:7] <= "2026-08"]; rows, prev, bad, allv, ind = [], (set(), set()), [], [], {0: [], 9: []}
VV = {}
for e in es:
    d = e - 1; u = e if ds[d] < "2016-01-01" else d; mem = np.flatnonzero(m5[u] | m4[u]); v = {}; c = dict(沒有股數=0, 最近一季太舊=0, 找不到四季前=0, 類股不同=0)
    for j in mem:
        z = by.get(tick[j]); z = z[z.filed < ds[d]] if z is not None else None                # filed 次一交易日 ≤ 月底 d ⇒ filed < d
        if z is None or not len(z): c["沒有股數"] += 1; continue
        z = z[z.cik == cik(tick[j], ds[u], bool(m5[u, j]))]
        if not len(z): c["沒有股數"] += 1; continue
        a = z.loc[z.as_of_date.idxmax() if z.as_of_date.is_unique else z.index[z.as_of_date == z.as_of_date.max()][0]]; A = pd.Timestamp(a.as_of_date)
        if (cal[d] - A).days > 200: c["最近一季太舊"] += 1; continue
        gap = (A - pd.to_datetime(z.as_of_date)).dt.days; w = z[(gap >= 320) & (gap <= 410)]
        if not len(w): c["找不到四季前"] += 1; continue
        b = w.loc[(gap[w.index] - 365).abs().idxmin()]
        if a.cls != b.cls: c["類股不同"] += 1; continue
        v[j] = float(np.log(a.sh / b.sh))
    o = sorted(v, key=lambda j: (v[j], tick[j])); n = len(o); grp = {j: k * 10 // n for k, j in enumerate(o)}; lo, hi = ({j for j in o if grp[j] == q} for q in (0, 9)); x = np.array([v[j] for j in o]); allv.append(pd.DataFrame(dict(年=ds[e][:4], ns=x)))
    bad += [(ds[e][:7], tick[j], round(v[j], 3)) for j in o if abs(v[j]) > np.log(1.8)]
    for q, s_ in ((0, lo), (9, hi)): ind[q].append(pd.Series([A4.sector_at(R["sec"], tick[j], int(np.datetime64(ds[d], "D").astype(np.int64)))[0] for j in s_]).fillna("不明").astype(str).value_counts())
    VV[e] = v                                             # 供報酬程式讀同一份分組
    rows.append(dict(持有月=ds[e][:7], 母體=len(mem), 可排=n, **c, 買回組=len(lo), 增發組=len(hi), 買回組SP400比例=np.mean([bool(m4[u, j]) for j in lo]), 買回組平均NS=np.mean([v[j] for j in lo]), 增發組中位NS=np.median([v[j] for j in hi]), NS為0的檔數=int((np.abs(x) < 1e-3).sum()), 買回組與上月相同=len(lo & prev[0]) / len(lo) if prev[0] else np.nan, 增發組與上月相同=len(hi & prev[1]) / len(hi) if prev[1] else np.nan)); prev = (lo, hi)
T = pd.DataFrame(rows); print(st); print(T.describe().loc[["count", "mean", "min", "max"]].T.round(4).to_string()); T.round(5).to_csv(OUT + "/B15_monthly.csv", index=False, encoding="utf-8-sig")
A_ = pd.concat(allv); Y = A_.groupby("年").ns.quantile([.01, .1, .5, .9, .99]).unstack().round(4); Y["每月平均可排"] = T.groupby(T.持有月.str[:4]).可排.mean().round(0); print(Y.to_string()); Y.to_csv(OUT + "/B15_yearly.csv", encoding="utf-8-sig")
E_ = pd.DataFrame(bad, columns=["月", "代號", "NS"]); print("|NS|>ln1.8 的檔月", len(E_), "檔", E_.代號.nunique(), E_.groupby("代號").NS.agg(["size", "min", "max"]).sort_values("size", ascending=False).head(45).to_string())
for q, nm in ((0, "買回組"), (9, "增發組")): s = pd.concat(ind[q], axis=1).fillna(0).mean(axis=1).sort_values(ascending=False); print(nm, "平均產業檔數", s.round(1).to_dict()); s.round(2).rename("平均檔數").to_csv(f"{OUT}/B15_sector_{nm}.csv", encoding="utf-8-sig")
