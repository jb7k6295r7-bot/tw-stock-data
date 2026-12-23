# -*- coding: utf-8 -*-
"""USREG-B13（sha 5de69813bc5e07d7）、B14（sha 35e9779c688c97fb，描述件 N＋0）報酬。裁定 seq545、seq546。
B13 甲：訊號月月底收盤 → h 個月後月底收盤的 ^SP500TR 報酬；主量 6 個月；買多月−中性月、賣多月−中性月。
  CI：連續同狀態的月併一段，訊號段與中性段各自整段重抽（4,000 次、seed 5），95% 百分位；段數 <24 ⇒ 還沒測。
B13 乙：起點 2008-12-31 收盤，平時 SPY 含息；上月訊號在本月第一個交易日開盤換。SPY↔國庫券一趟單邊（來回 0.10%）、SPY↔SSO 賣買各一邊。
  國庫券＝DTB3÷360 × 日曆天。終點 2026-09-30。對 ^SP500TR 同窗。
假訊號：連續段長度不變、隨機排到判定窗的月份，200 次（default_rng(5)）。
B14：進場＝事件月＋2 個月第一個交易日開盤（TR 以 ^GSPC 開盤/收盤比換算）；出場＝進場月＋h 個月第一個交易日開盤。主表讀法甲（事件月起 3 個月內不算），乙並列。
用法：python … <價格 us commit> <內部人/融資 us commit> <輸出夾> [dry]"""
import io, os, subprocess, sys
import numpy as np, pandas as pd
CP, CI, OUT = sys.argv[1:4]; DRY = "dry" in sys.argv; os.makedirs(OUT, exist_ok=True)
def rd(p, c): return pd.read_csv(io.BytesIO(subprocess.run(["git", "-C", os.path.expanduser("~/us-stock-data"), "show", f"{c}:{p}"], capture_output=True, check=True).stdout), dtype={"date": str, "filing_date": str, "ym": str}, float_precision="round_trip")
mac = lambda k: rd(f"data/macro/yahoo_{k}.csv", CP).set_index("date")
def fake(v, s, vol):                       # 乾跑：換成亂數價
    if not DRY: return v
    x = 100 * np.exp(np.cumsum(np.random.default_rng(s).normal(0, vol, len(v)))); return pd.DataFrame({c: x for c in ("open", "high", "low", "close", "adjclose")}, index=v.index)
TR, GS, SPY, SSO, IEF = fake(mac("SP500TR"), 1, .01), fake(mac("GSPC"), 1, .01), fake(mac("SPY"), 1, .01), fake(mac("SSO"), 2, .02), fake(mac("IEF"), 3, .004)
TB = rd("data/macro/fred_DTB3.csv", CP).set_index("date").value; TB = pd.to_numeric(TB, errors="coerce").dropna()
P = lambda s: str(pd.Period(s[0], "M") + s[1])
def runs(st, val):
    o, s = [], None
    for i, m in enumerate(list(st) + [None]):
        if m == val and s is None: s = i
        if m != val and s is not None: o.append((s, i)); s = None
    return o

# ═══ B13
x = rd("data/intel_feed/insider_form4_market_daily.csv", CI); x["ym"] = x.filing_date.str[:7]; g = x.groupby("ym").sum(numeric_only=True)
npr = lambda p, s: (g[p] - g[s]) / (g[p] + g[s])
def pct(s, L): v = s.to_numpy(); return pd.Series([np.nan if i < L else 100 * ((v[i-L:i] < v[i]).sum() + .5 * (v[i-L:i] == v[i]).sum()) / L for i in range(len(v))], s.index)
def states(q, hi, lo, a): q = q[(q.index >= a) & (q.index <= "2026-09")]; return pd.Series(np.where(q >= hi, "買多", np.where(q <= lo, "賣多", "中性")), q.index)
ST = {"主": states(pct(npr("n_issuers_P", "n_issuers_S"), 36), 80, 20, "2009-01"), "a 門檻90／10": states(pct(npr("n_issuers_P", "n_issuers_S"), 36), 90, 10, "2009-01"),
      "b 回看60月": states(pct(npr("n_issuers_P", "n_issuers_S"), 60), 80, 20, "2011-01"), "c 份數": states(pct(npr("n_filings_P", "n_filings_S"), 36), 80, 20, "2009-01")}
F_ = pd.read_csv(os.path.expanduser("~/tw-p17/backtest/resultsUSREG_B10B13B14/B13_segments.csv")); m0 = ST["主"]
assert (m0 == "買多").sum() == 41 and (m0 == "賣多").sum() == 57 and len(runs(m0, "買多")) == 18 and len(runs(m0, "賣多")) == 31 and [m0.index[a] for a, b in runs(m0, "賣多")] == F_[F_.組 == "賣多"].起.tolist()
last_full = str(pd.Period(TR.index[-1][:7], "M") - 1); me = TR.close.groupby(TR.index.str[:7]).last(); me = me[me.index <= last_full]
def fwd(ym, h): e = P((ym, h)); return me[e] / me[ym] - 1 if e in me.index else np.nan
def jia(st, val, h, ci=True):
    r = np.array([fwd(k, h) for k in st.index]); ok = np.isfinite(r)
    A = [r[a:b][ok[a:b]] for a, b in runs(st, val)]; A = [z for z in A if len(z)]; N = [r[a:b][ok[a:b]] for a, b in runs(st, "中性")]; N = [z for z in N if len(z)]
    a_, n_ = np.concatenate(A), np.concatenate(N); d = a_.mean() - n_.mean(); o = dict(組=val, 持有月=h, 訊號月數=len(a_), 段數=len(A), 中性月數=len(n_), 訊號後平均=a_.mean(), 中性後平均=n_.mean(), 差=d)
    if ci:
        rg = np.random.default_rng(5); sm = lambda L: (np.array([z.sum() for z in L]), np.array([len(z) for z in L])); (sa, la), (sn, ln) = sm(A), sm(N)
        i, j = rg.integers(0, len(A), (4000, len(A))), rg.integers(0, len(N), (4000, len(N))); b = sa[i].sum(1) / la[i].sum(1) - sn[j].sum(1) / ln[j].sum(1); o["95下"], o["95上"] = np.quantile(b, [.025, .975])
    return o
cal = [d for d in SPY.index if "2008-12-31" <= d <= "2026-09-30"]; assert all(d in TR.index for d in cal) and all(d in SSO.index and d in IEF.index for d in cal)
fst = np.array([i > 0 and cal[i][:7] != cal[i - 1][:7] for i in range(len(cal))])
def legs(v): v = v.loc[cal]; k = v.adjclose / v.close; o = v.open * k; c = v.adjclose; return (o / c.shift()).to_numpy(), (c / o).to_numpy()
LG = {k: legs(v) for k, v in (("SPY", SPY), ("SSO", SSO), ("IEF", IEF))}
tb = TB.reindex(sorted(set(TB.index) | set(cal))).ffill().loc[cal].to_numpy(); dd = np.array([0] + [(pd.Timestamp(a) - pd.Timestamp(b)).days for a, b in zip(cal[1:], cal[:-1])])
LG["TB"] = (1 + np.r_[0, tb[:-1]] / 100 * dd / 360, np.ones(len(cal)))
ON = {k: np.nan_to_num(v[0], nan=1.0) for k, v in LG.items()}; IN = {k: np.where(np.arange(len(cal)) == 0, 1.0, v[1]) for k, v in LG.items()}
yrs = (pd.Timestamp(cal[-1]) - pd.Timestamp(cal[0])).days / 365.25; ann = lambda v: (v[-1] / v[0]) ** (1 / yrs) - 1; mdd = lambda v: (v / np.maximum.accumulate(v) - 1).min()
def yi(sigset, alt, c=.0005):
    hold = np.array(["SPY" if P((d[:7], -1)) not in sigset else alt for d in cal]); hold[0] = "SPY"; prev = np.r_[["SPY"], hold[:-1]]; r = np.empty(len(cal)); n = 0
    for k in ("SPY", alt):
        m = prev == k; r[m] = ON[k][m]
        m2 = hold == k; r[m2] = r[m2] * 1.0
    r *= np.where(hold == "SPY", IN["SPY"], IN[alt]); sw = hold != prev; n = int(sw.sum()); r[sw] *= (1 - c) ** (1 if alt == "TB" else 2)
    v = np.cumprod(r); v[0] = 1.0; v = v * (1 - c); v = np.r_[1.0, v]; return v, n, float((hold != "SPY").mean())
B = TR.close.loc[cal].to_numpy(); B0 = (ann(B), mdd(B)); rb = B0[0] / -B0[1]
def lab(a, m): c1, c2 = a > B0[0], a / -m >= rb; return "合格" if c1 and c2 else "另列" if c1 else "不合格"
J, Y = [], []
for nm, st in ST.items():
    for val in ("買多", "賣多"):
        for h in ((1, 3, 6, 12) if nm == "主" else (6,)): J.append(dict(臂=nm, **jia(st, val, h)))
def ystat(tag, st, val, alt, c=.0005):
    v, n, w = yi(set(st.index[st == val]), alt, c); a, m = ann(v), mdd(v); i = int(np.argmin(v / np.maximum.accumulate(v))); hi = int(np.argmax(v[:i + 1]))
    Y.append(dict(格=tag, 每邊成本=c, 年化=a, 回落=m, 比值=a / -m, 判=lab(a, m), 換手次數=n, 不在SPY比例=w, 回落起=cal[max(hi - 1, 0)], 回落底=cal[i - 1], 基準年化=B0[0], 基準回落=B0[1], 基準比值=rb)); return a, a / -m
for c in (.0005, .0002, .0010): ystat("乙1 賣多避開", m0, "賣多", "TB", c); ystat("乙2 買多加碼", m0, "買多", "SSO", c)
for nm in list(ST)[1:]: ystat("乙1·" + nm, ST[nm], "賣多", "TB"); ystat("乙2·" + nm, ST[nm], "買多", "SSO")
ystat("乙1·e 改持IEF", m0, "賣多", "IEF")
# 假訊號
rg = np.random.default_rng(5); idx = list(m0.index); M = len(idx)
def scramble(val):
    L = [b - a for a, b in runs(m0, val)]; L = [L[i] for i in rg.permutation(len(L))]; free = M - sum(L) - (len(L) - 1); cut = np.sort(rg.integers(0, free + 1, len(L))); gap = np.diff(np.r_[0, cut]); s = np.full(M, "中性", object); p = 0
    for i, (q, l) in enumerate(zip(gap, L)): p += q + (i > 0); s[p:p + l] = val; p += l
    s = pd.Series(s, idx); assert (s == val).sum() == (m0 == val).sum() and len(runs(s, val)) == len(L); return s
K = []
for val, tag, alt in (("賣多", "乙1", "TB"), ("買多", "乙2", "SSO")):
    v, _, _ = yi(set(m0.index[m0 == val]), alt); a, r = ann(v), ann(v) / -mdd(v); r6 = np.array([fwd(k, 6) for k in idx])
    # 甲的假訊號：比較「訊號月平均 − 其餘月平均」，真訊號用同一統計量
    dif = lambda s: np.nanmean(r6[(s == val).to_numpy()]) - np.nanmean(r6[(s != val).to_numpy()]); t6 = dif(m0); fa, fr, fd, fq = [], [], [], 0
    for _ in range(200):
        s = scramble(val); w, _, _ = yi(set(s.index[s == val]), alt); A, m = ann(w), mdd(w); fa.append(A); fr.append(A / -m); fd.append(dif(s)); fq += lab(A, m) == "合格"
    fa, fr, fd = map(np.array, (fa, fr, fd)); K.append(dict(訊號=val, 格=tag, 真年化=a, 假年化中位=np.median(fa), 年化百分位=100 * (fa < a).mean(), p年化=(fa >= a).mean(), 真比值=r, 假比值中位=np.median(fr), 比值百分位=100 * (fr < r).mean(), p比值=(fr >= r).mean(), 假訊號合格比例=fq / 200, 甲6月_訊號減其餘=t6, 甲6月百分位=100 * (fd < t6).mean()))
J, Y, K = pd.DataFrame(J), pd.DataFrame(Y), pd.DataFrame(K)
for n, t in (("jia", J), ("yi", Y), ("fake", K)): t.round(6).to_csv(f"{OUT}/B13_{n}.csv", index=False, encoding="utf-8-sig")
pd.set_option("display.width", 260); pd.set_option("display.max_columns", 30); print("═══ B13 窗", cal[0], cal[-1], "基準 年化 %.4f 回落 %.4f 比值 %.4f" % (*B0, rb), "｜TR 最後完整月", last_full)
print(J.round(4).to_string()); print(Y.drop(columns=["基準年化", "基準回落", "基準比值"]).round(4).to_string()); print(K.round(4).T.to_string())
q = (g.n_filings_P - (g.n_filings_S - g.n_filings_S_10b5one)) / (g.n_filings_P + g.n_filings_S - g.n_filings_S_10b5one); q = pct(q[q.index >= "2023-03"], 36).dropna(); print("d 剔除10b5-1：滿 36 個月回看後只剩", len(q), "個月", q.round(0).to_dict())

# ═══ B14
mg = rd("data/intel_feed/us_margin_debt_monthly.csv", CI).set_index("ym"); idx = [str(p) for p in pd.period_range("1997-01", "2026-10", freq="M")]
G0 = mac("GSPC").close; M_ = pd.to_numeric(mg.debit_balances_musd).reindex(idx); PX = G0.groupby(G0.index.str[:7]).last().reindex(idx); dm, dp = M_ / M_.rolling(12).max() - 1, PX / PX.rolling(12).max() - 1
op = TR.close * (GS.open / GS.close).reindex(TR.index); fd_ = pd.Series(op.index, op.index.str[:7]).groupby(level=0).first(); gso = GS.open
def ev(mask, way):
    o, last = [], None
    for i, k in enumerate(idx):
        if k >= "1998-01" and mask.iloc[i]:
            if last is None or i - last > 3: o.append(k); last = i
            elif way == "乙": last = i
    return o
def tr(k, lag, h):
    a, b = P((k, lag)), P((k, lag + h)); return op[fd_[b]] / op[fd_[a]] - 1 if a in fd_.index and b in fd_.index else np.nan
def low6(k, lag):
    a, b = P((k, lag)), P((k, lag + 6))
    if b not in fd_.index: return np.nan
    w = TR.close[(TR.index >= fd_[a]) & (TR.index < fd_[b])]; return min(w.min() / op[fd_[a]] - 1, 0)
base = [k for k in idx if k >= "1998-01"]; U = {(lag, h): np.array([tr(k, lag, h) for k in base]) for lag in (1, 2) for h in (3, 6, 12)}; BL = np.array([low6(k, 2) for k in base])
def ab(tm, tp): return (dm <= -tm + 1e-12) & (dp <= -tp + 1e-12), (dp <= -tp + 1e-12) & (dm > -tm + 1e-12)
A, B_ = ab(.25, .20); E = {(w, t): ev(m, w) for w in ("甲", "乙") for t, m in (("A", A), ("B", B_))}; assert [len(E[k]) for k in (("甲", "A"), ("甲", "B"), ("乙", "A"), ("乙", "B"))] == [6, 4, 4, 3], {k: len(v) for k, v in E.items()}
rows = [dict(讀法=w, 組=t, 事件月=k, 融資跌幅=dm[k], 指數跌幅=dp[k], 進場日=fd_.get(P((k, 2))), SP500進場價=round(gso[fd_[P((k, 2))]], 2), r3=tr(k, 2, 3), r6=tr(k, 2, 6), r12=tr(k, 2, 12), 六個月內最低=low6(k, 2), 描述_m1進場r6=tr(k, 1, 6)) for (w, t), L in E.items() for k in L]
S = []; med = lambda z: np.nanmedian(np.asarray(z, float)) if len(z) else np.nan
half = lambda k: "1998～2011" if k <= "2011-12" else "2012～2026"; bh = np.array([half(k) for k in base])
for w in ("甲", "乙"):
    for tm, tp in ((.25, .20), (.20, .20), (.30, .20), (.25, .15), (.25, .25)):
        a, b = (ev(m, w) for m in ab(tm, tp)); ra, rb_ = [tr(k, 2, 6) for k in a], [tr(k, 2, 6) for k in b]; u = np.nanmedian(U[2, 6]); d = dict(讀法=w, 融資門檻=tm, 跌深門檻=tp, A次數=len(a), B次數=len(b), A6月中位=med(ra), B6月中位=med(rb_), 無條件6月中位=u, A減無條件=med(ra) - u, A減B=med(ra) - med(rb_), A為正比例=np.mean(np.array(ra) > 0) if a else np.nan)
        for hf in ("1998～2011", "2012～2026"): z = [r for k, r in zip(a, ra) if half(k) == hf]; d[hf + "_A次數"] = len(z); d[hf + "_A減無條件"] = med(z) - np.nanmedian(U[2, 6][bh == hf])
        for h in (3, 12): d[f"A{h}月中位"] = med([tr(k, 2, h) for k in a]); d[f"無條件{h}月中位"] = np.nanmedian(U[2, h])
        d["m1進場_A6月中位"] = med([tr(k, 1, 6) for k in a]); d["A六個月內最低中位"] = med([low6(k, 2) for k in a]); d["無條件六個月內最低中位"] = np.nanmedian(BL); S.append(d)
R, S = pd.DataFrame(rows), pd.DataFrame(S); R.round(4).to_csv(f"{OUT}/B14_event_returns.csv", index=False, encoding="utf-8-sig"); S.round(4).to_csv(f"{OUT}/B14_summary.csv", index=False, encoding="utf-8-sig")
print("═══ B14 無條件 6 月可算", int(np.isfinite(U[2, 6]).sum()), "個進場月"); print(R.round(4).to_string()); print(S.round(4).T.to_string())
