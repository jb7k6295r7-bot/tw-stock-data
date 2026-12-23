# -*- coding: utf-8 -*-
"""USREG-C3r（sha 429eca41dd700904）、USREG-B16（sha 0598b5211d5bb128）頻率表與等價檢查。裁定 seq548、seq549：核了才跑報酬。
⛔ 不算任何訊號後報酬、組合淨值；C3r 只用形成期以前的報酬算排名分數。用法：python <本檔> <us-stock-data commit> <輸出夾>"""
import hashlib, io, os, subprocess, sys, tarfile
import numpy as np, pandas as pd
US = os.path.expanduser("~/us-stock-data"); C, OUT = sys.argv[1:3]; os.makedirs(OUT, exist_ok=True)
def raw(p): return subprocess.run(["git", "-C", US, "show", f"{C}:{p}"], capture_output=True, check=True).stdout
def rd(p, **k): return pd.read_csv(io.BytesIO(raw(p)), **k)
for p, h in (("french_ff3_monthly", "e60e95838b02b8f2"), ("fred_VXVCLS", "5417b3f92b5766c3"), ("fred_VIXCLS", "d4bf22aa0b94c6aa"), ("fred_BAA10Y", "9c06c376b8c33a1e")):
    assert hashlib.sha256(raw(f"data/macro/{p}.csv")).hexdigest()[:16] == h, p
sv = lambda d, n, **k: d.to_csv(f"{OUT}/{n}.csv", encoding="utf-8-sig", **k)
def runs(m):
    m = np.asarray(m, bool); e = np.flatnonzero(np.diff(np.r_[0, m.astype(int), 0])); return list(zip(e[::2], e[1::2] - 1))
spy = rd("data/macro/yahoo_SPY.csv").date.astype(str).to_numpy(); spy = np.array(sorted(spy)); D = pd.to_datetime(spy)

print("═══ B16")
S = {k: rd(f"data/macro/fred_{f}.csv").set_index("date").value.pipe(pd.to_numeric, errors="coerce").dropna() for k, f in (("vix", "VIXCLS"), ("v3", "VXVCLS"), ("baa", "BAA10Y"))}
wk = D.to_period("W-FRI"); lastd = np.array([i for i in range(len(D) - 1) if wk[i] != wk[i + 1]])      # 每週最後一個交易日（位置）
def baa_at(i):                                                                                      # 判斷日前一個交易日（含）以前最近有值
    tgt = spy[i - 1]; b = S["baa"].index; j = b.searchsorted(tgt, side="right") - 1; return S["baa"].iloc[j], b[j] < tgt, b[j]
w = pd.DataFrame({"i": lastd[lastd > 0]}); w["判斷日"] = spy[w.i]; w["執行日"] = spy[w.i + 1]; w = w[w.判斷日 >= "1989-01-01"].reset_index(drop=True)
q = [baa_at(i) for i in w.i]; w["BAA10Y"] = [x[0] for x in q]; w["往前取"] = [x[1] for x in q]; w["BAA日"] = [x[2] for x in q]
w["均26含當週"] = w.BAA10Y.rolling(26).mean(); w["均26不含當週"] = w.BAA10Y.shift().rolling(26).mean(); w["均52"] = w.BAA10Y.rolling(52).mean()
w["VIX"] = S["vix"].reindex(w.判斷日).to_numpy(); w["VIX3M"] = S["v3"].reindex(w.判斷日).to_numpy()
W = w[(w.執行日 >= "2008-01-01") & (w.執行日 <= "2026-11-30")].copy()
if W.執行日.iloc[0] > "2008-01-02": W = w[(w.index >= W.index[0] - 1) & (w.執行日 <= "2026-11-30")].copy()
print("週數", len(W), W.判斷日.iloc[0], "→", W.判斷日.iloc[-1], "｜VIX 缺", int(W.VIX.isna().sum()), "VIX3M 缺", int(W.VIX3M.isna().sum()), "｜BAA 往前取的週數", int(W.往前取.sum()), W.判斷日[W.往前取].tolist())
e = 1e-9; jia = (W.VIX < W.VIX3M).to_numpy(); yi = (W.BAA10Y <= W.均26含當週 + e).to_numpy(); yi2 = (W.BAA10Y <= W.均26不含當週 + e).to_numpy(); yi52 = (W.BAA10Y <= W.均52 + e).to_numpy()
G = {"格一 期限結構": jia, "格二 信用利差": yi, "格三 兩個都是": jia & yi, "（讀法）格二 不含當週": yi2, "（讀法）格三 不含當週": jia & yi2, "（描述b）格二 52週": yi52}
print("26 週平均含不含當週：不同的週數", int((yi != yi2).sum()), "｜VIX＝VIX3M 的週", int((W.VIX == W.VIX3M).sum()))
R = []
for k, m in G.items():
    a, b = runs(m), runs(~m); R.append({"格": k, "週數": len(m), "2倍週數": int(m.sum()), "2倍比例": round(m.mean(), 4), "2倍段數": len(a), "2倍段平均週": round(np.mean([y - x + 1 for x, y in a]), 1), "2倍段最長週": max(y - x + 1 for x, y in a),
        "1倍週數": int((~m).sum()), "1倍段數": len(b), "1倍段平均週": round(np.mean([y - x + 1 for x, y in b]), 1), "換手次數": int((m[1:] != m[:-1]).sum()), "單週段數(2倍)": sum(x == y for x, y in a), "單週段數(1倍)": sum(x == y for x, y in b)})
R = pd.DataFrame(R); print(R.to_string(index=False)); sv(R, "B16_freq", index=False)
yr = W.執行日.str[:4]; Y = pd.DataFrame({k: pd.Series(m, index=yr.to_numpy()).groupby(level=0).mean().round(3) for k, m in list(G.items())[:3]}); Y.insert(0, "週數", yr.value_counts().sort_index()); print(Y.to_string()); sv(Y, "B16_yearly")
print("一致率 格一對格二", round((jia == yi).mean(), 3), "名目獨立時", round(jia.mean() * yi.mean() + (1 - jia.mean()) * (1 - yi.mean()), 3), "｜格三對格一相同週", round(((jia & yi) == jia).mean(), 3), "格三對格二", round(((jia & yi) == yi).mean(), 3))
for a, b in (("2008-05-01", "2009-06-30"), ("2020-01-15", "2020-06-30"), ("2021-12-15", "2022-12-31")):
    s = (W.執行日 >= a).to_numpy() & (W.執行日 <= b).to_numpy(); ex = W.執行日.to_numpy()
    for k, m in list(G.items())[:3]:
        o = [ex[x] + "～" + (ex[y + 1] if y + 1 < len(ex) else "窗尾") for x, y in runs(~m) if s[x:y + 1].any()]; print(f"{a[:4]}｜{k}｜1 倍週 {int((~m & s).sum())}/{int(s.sum())}｜退回 1 倍的段：", o)
O = W.drop(columns="i").copy(); O["平靜甲"], O["平靜乙"] = jia, yi; sv(O.round(4), "B16_weekly", index=False)

print("═══ C3r"); ff = rd("data/macro/french_ff3_monthly.csv", dtype={"month": str}).set_index("month") / 100
tf = tarfile.open(fileobj=io.BytesIO(subprocess.run(["git", "-C", US, "archive", C, "data/panel"], capture_output=True, check=True).stdout))
ret, ini, SRC = {}, {}, {}
for n in tf.getnames():
    if n.endswith(".csv") and not os.path.basename(n).startswith("_"):
        x = pd.read_csv(tf.extractfile(n)); 
        if "ret" not in x: print("略", n, list(x.columns)); continue
        x = x.set_index("date"); t = os.path.basename(n)[:-4]; ret[t] = x.ret; ini[t] = x.in_index; SRC[t] = str(x.src.iloc[0])
# 面板只留加入指數前約一年；36 個月迴歸要更早 ⇒ 用面板自己標的原始檔（src）還原價補面板第一天以前的日報酬（不改面板已有的值）
print("面板來源種類", pd.Series([v.split(":")[0] for v in SRC.values()]).value_counts().to_dict())
ra = tarfile.open(fileobj=io.BytesIO(subprocess.run(["git", "-C", US, "archive", C, "data/prices_yahoo", "data/prices"], capture_output=True, check=True).stdout)); nm = set(ra.getnames()); ext, dif, miss = 0, [], []
for t, s_ in SRC.items():
    a_, b_ = (s_.split(":") + [t])[:2]; fn = f"data/prices_yahoo/{b_}.csv" if a_ == "yahoo" else f"data/prices/{b_}.csv"
    if fn not in nm: miss.append((t, s_)); continue
    z = pd.read_csv(ra.extractfile(fn)); z.columns = [c.lower() for c in z.columns]; r_ = z.set_index("date").adjclose.pct_change(); r0 = ret[t]; f0 = r0.index[0]; r_ = r_[~r_.index.duplicated()]
    c_ = r0.dropna().index[:60].intersection(r_.index); dif.append(float((r0[c_] - r_[c_]).abs().max()) if len(c_) else np.nan)
    pre = r_[r_.index <= f0].dropna(); pre = pre[~pre.index.isin(r0.dropna().index)]
    if len(pre): ext += 1; ret[t] = pd.concat([pre, r0[~r0.index.isin(pre.index)]]).sort_index()
print("補前段的檔數", ext, "找不到原始檔", miss[:8], len(miss), "｜重疊段前 60 日報酬最大差 >1e-5 的檔數", int((np.array(dif) > 1e-5).sum()), "最大", np.nanmax(dif))
ret, ini = pd.DataFrame(ret).sort_index(), pd.DataFrame(ini).sort_index(); days = ret.index[ret.index.isin(set(spy))]
print("面板", ret.shape, ret.index[0], ret.index[-1], "非 SPY 交易日列", len(ret) - len(days), "in_index 值", pd.unique(ini.values.ravel())[:6])
ret, ini = ret.loc[days], ini.loc[days].fillna(0) > 0; ym = days.str[:7]
nd = pd.Series(1, index=days).groupby(ym).sum(); cnt = ret.notna().groupby(ym).sum(); M = (1 + ret.fillna(0)).groupby(ym).prod() - 1
bad = cnt.lt(nd, axis=0); print("月內有缺日（該月作廢）的檔月：全缺", int((cnt == 0).sum().sum()), "部分缺", int((bad & (cnt > 0)).sum().sum()), "其中只缺 1 日", int((cnt.rsub(nd, axis=0) == 1).sum().sum()))
M = M.where(~bad); ml = list(M.index); memb = pd.DataFrame({m: ini.loc[days[ym == m][-1]] for m in ml}).T
print("月報酬", ml[0], ml[-1], "每月底指數內檔數", int(memb.sum(axis=1).min()), int(memb.sum(axis=1).max()), "｜最早可排月（36 個月結束在 t−2）", ml[1 + 36 - 1 + 2])
rf = ff.rf.reindex(ml); X = ff[["mkt_rf", "smb", "hml"]].reindex(ml)
def score(ti, L=36, mkt=False, end=2):
    ix = ml[ti - end - L + 1:ti - end + 1]
    if ti - end - L + 1 < 0 or X.loc[ix].isna().any().any(): return None
    Yx = M.loc[ix].sub(rf.loc[ix], axis=0); ok = Yx.notna().all(); A = X.loc[ix].to_numpy()[:, :1 if mkt else 3]; A = np.c_[np.ones(L), A]; y = Yx.loc[:, ok].to_numpy()
    E = y - A @ np.linalg.lstsq(A, y, rcond=None)[0]; k = slice(L - 11, L) if end == 2 else slice(L - 13 + end, L - 2 + end) if end < 2 else None
    z = E[k]; assert len(z) == 11; return pd.Series(z.sum(0) / z.std(0, ddof=1), index=Yx.columns[ok])
def mom(ti): ix = ml[ti - 12:ti - 1]; assert len(ix) == 11; return ((1 + M.loc[ix]).prod(skipna=False) - 1).dropna()       # t−12～t−2（同殘差窗）
def mom_c3s(ti): ix = ml[ti - 11:ti]; return ((1 + M.loc[ix]).prod(skipna=False) - 1).dropna()                          # C3s 原式：換股月 e 的前 13 月底→前 2 月底
def tab(s, mm):
    s = s[s.index.isin(mm)].sort_index().sort_values(ascending=False, kind="stable"); n = len(s); return n, list(s.index[:int(np.ceil(.1 * n))]), set(s.index[:int(np.ceil(.2 * n))]), s
H = {"C3r": [], "C3s": []}; rows = []; turn = {"C3r": [0, 0], "C3s": [0, 0]}
for ti, t in enumerate(ml):
    if t < "2019-02" or t > "2026-08": continue
    r = score(ti); 
    if r is None: continue
    mm = memb.columns[memb.loc[t]]; n, b, k, s = tab(r, mm); n2, b2, k2, s2 = tab(mom_c3s(ti), mm); c = s.index.intersection(s2.index)
    for key, bb, kk in (("C3r", b, k), ("C3s", b2, k2)):
        o = H[key]; keep = [x for x in o if x in kk]; new = [x for x in bb if x not in keep][:8 - len(keep)]; turn[key][0] += len(o) - len(keep); turn[key][1] += len(new); H[key] = keep + new
    def ov(z): 
        nn, bb, _, _ = tab(z, mm); return round(len(set(bb) & set(b)) / len(b), 3)
    a = score(ti, mkt=True); d24 = score(ti, L=24); d0 = score(ti, end=0)
    rows.append({"月底": t, "指數內": len(mm), "C3r可排": n, "不滿36個月": len(mm) - n, "C3s可排": n2, "前10%檔數": len(b), "前10%重疊": round(len(set(b) & set(b2)) / len(b), 3), "前20%重疊": round(len(k & k2) / len(k), 3), "名次相關": round(s[c].rank().corr(s2[c].rank()), 3),
        "持股重疊": len(set(H["C3r"]) & set(H["C3s"])), "C3r持股": len(H["C3r"]), "臂a前10%重疊": ov(a), "臂c前10%重疊": ov(d24), "照字面(窗到t)前10%重疊": ov(d0)})
T = pd.DataFrame(rows); print(T.describe().loc[["count", "mean", "min", "max"]].round(3).T.to_string()); sv(T, "C3r_monthly", index=False); ny = len(T) / 12
print("期間", T.月底.iloc[0], T.月底.iloc[-1], len(T), "月｜每年賣出筆", {k: round(v[0] / ny, 1) for k, v in turn.items()}, "平均持有月數約", {k: round(8 * len(T) / max(v[0], 1), 1) for k, v in turn.items()})
ch = rd("data/membership/changes.csv"); print("成分異動檔", ch.date.min(), ch.date.max(), "2000～2015 筆數", int(ch.date.between("2000-01-01", "2015-12-31").sum()), "｜面板最早日", days[0], "⇒ 2003-01～2015-12 可排月數 0")
one = (cnt.rsub(nd, axis=0) == 1); print("只缺 1 日最多的月", one.sum(axis=1).sort_values(ascending=False).head(6).to_dict())
print("月底在指數內、且近 38 個月有部分缺月的檔月", int((bad & (cnt > 0) & memb).sum().sum()), "指數內全缺", int(((cnt == 0) & memb).sum().sum()))
mm = [x for x in memb.columns[memb.loc["2026-08"]] if x not in set(score(ml.index("2026-08")).index)]; print("2026-08 不能排", len(mm), {x: (str(ret[x].first_valid_index()), int((bad[x] & (cnt[x] > 0)).iloc[-60:].sum())) for x in mm})
