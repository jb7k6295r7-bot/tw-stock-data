# -*- coding: utf-8 -*-
"""USREG-B16（sha 0598b5211d5bb128）報酬。裁定 seq548～seq550。用法：python <本檔> <us-stock-data commit> <頻率表 B16_weekly.csv> <輸出夾> [dry]
起點 2007-12-31 收盤（12-28 判的狀態，進場付一次成本）、終點 2026-11-30 收盤；換手在判斷日的次一交易日開盤，賣買各一邊。
三條：①對 ^SP500TR 年化較高且年化÷|回落|不低於；②比值高於「持 SSO 時間比例相同」的固定比例槓桿（每週執行日開盤再平衡，按實際買賣金額付成本）；
③2 倍段長度不變、隨機排 200 次（default_rng(5)），比值在第 95 百分位以上。dry＝換成亂數價，只檢查程式。"""
import io, os, subprocess, sys
import numpy as np, pandas as pd
C, WK, OUT = sys.argv[1:4]; DRY = "dry" in sys.argv; os.makedirs(OUT, exist_ok=True); A, Z = "2007-12-31", "2026-11-30"
rd = lambda p: pd.read_csv(io.BytesIO(subprocess.run(["git", "-C", os.path.expanduser("~/us-stock-data"), "show", f"{C}:data/macro/{p}.csv"], capture_output=True, check=True).stdout), dtype={"date": str}, float_precision="round_trip").set_index("date")
def px(k, s, vol):
    v = rd("yahoo_" + k)
    if DRY: r = np.random.default_rng(s).normal(.0003, vol, (len(v), 2)); c = 100 * np.exp(np.cumsum(r.sum(1))); v = pd.DataFrame({"open": c / np.exp(r[:, 1]), "close": c, "adjclose": c}, index=v.index)
    return v
SPY, SSO, TR, GS = px("SPY", 1, .007), px("SSO", 2, .014), px("SP500TR", 1, .007), px("GSPC", 1, .007); num = lambda k: pd.to_numeric(rd(k).value, errors="coerce").dropna(); TB = num("fred_DTB3")
def legs(v, cal): v = v.loc[cal]; k = v.adjclose / v.close; o, c = v.open * k, v.adjclose; return np.nan_to_num((o / c.shift()).to_numpy(), nan=1.0), np.r_[1.0, (c / o).to_numpy()[1:]]
def tbill(cal):
    t = TB.reindex(sorted(set(TB.index) | set(cal))).ffill().loc[cal].to_numpy(); dd = np.array([(pd.Timestamp(a) - pd.Timestamp(b)).days for a, b in zip(cal[1:], cal[:-1])]); return np.r_[1.0, 1 + t[:-1] / 100 * dd / 360], np.ones(len(cal))
def stat(v, cal): y = (pd.Timestamp(cal[-1]) - pd.Timestamp(cal[0])).days / 365.25; a = (v[-1] / v[0]) ** (1 / y) - 1; m = (v / np.maximum.accumulate(v) - 1).min(); return a, m, a / -m
def sw_book(h, L, c, one=2):              # h[t]：第 t 日開盤後持 2 倍？h[0]＝起點收盤持有；L＝(2倍腿, 1倍腿)
    p = np.r_[h[0], h[:-1]]; (u1, u2), (d1, d2) = L; r = np.where(p, u1, d1) * np.where(h, u2, d2); s = h != p; r = r * np.where(s, (1 - c) ** one, 1.0); r[0] = 1 - c; v = np.cumprod(r); return np.r_[1.0, v], int(s.sum())
def fix_book(w, reb, L, c):
    (u1, u2), (d1, d2) = L; a, b = w * (1 - c), (1 - w) * (1 - c); V = [1.0, a + b]
    for t in range(1, len(reb)):
        a *= u1[t]; b *= d1[t]
        if reb[t]: T = a + b; q = abs(a - w * T) * 2 * c; T -= q; a, b = w * T, (1 - w) * T
        a *= u2[t]; b *= d2[t]; V.append(a + b)
    return np.array(V)
cal = [d for d in SPY.index if A <= d <= Z]; assert cal[0] == A and cal[-1] == Z and all(d in SSO.index and d in TR.index for d in cal)
W = pd.read_csv(WK, encoding="utf-8-sig"); W = W[W.執行日 <= Z]; pos = {d: i for i, d in enumerate(cal)}; xi = np.array([pos[d] for d in W.執行日]); assert xi[0] == 0 and (np.diff(xi) > 0).all()
wk_of = np.searchsorted(xi, np.arange(len(cal)), side="right") - 1; reb = np.zeros(len(cal), bool); reb[xi[1:]] = True; day = lambda s: np.asarray(s, bool)[wk_of]
LG = (legs(SSO, cal), legs(SPY, cal)); LT = (LG[0], tbill(cal)); B = TR.adjclose.loc[cal].to_numpy(); b0 = stat(B, cal)
jia, yi = W.平靜甲.to_numpy(bool), W.平靜乙.to_numpy(bool); y52 = (W.BAA10Y <= W.均52 + 1e-9).to_numpy(); G = {"格一": jia, "格二": yi, "格三": jia & yi}
def runs(m): e = np.flatnonzero(np.diff(np.r_[0, np.asarray(m, int), 0])); return list(zip(e[::2], e[1::2]))
def scr(m, rg):
    L = [b - a for a, b in runs(m)]; L = [L[i] for i in rg.permutation(len(L))]; free = len(m) - sum(L) - len(L) + 1; cut = np.sort(rg.integers(0, free + 1, len(L))); gap = np.diff(np.r_[0, cut]); s = np.zeros(len(m), bool); p = 0
    for i, (q, l) in enumerate(zip(gap, L)): p += q + (i > 0); s[p:p + l] = True; p += l
    assert s.sum() == m.sum() and len(runs(s)) == len(L); return s
def c1(x): return "過" if x[0] > b0[0] and x[2] >= b0[2] else "只年化較高" if x[0] > b0[0] else "沒過"
R, D, F = [], [], {}; row = lambda g, arm, c, x, n, w, **k: R.append(dict(格=g, 臂=arm, 每邊成本=c, 年化=x[0], 回落=x[1], 比值=x[2], 換手=n, 抱2倍日比例=w, 第1條=c1(x), **k))
SEG = {"2008（2007-12-31～2009-03-31）": (A, "2009-03-31"), "2020-03（2020-02-01～04-30）": ("2020-01-31", "2020-04-30"), "2022（全年）": ("2021-12-31", "2022-12-30")}
segdd = lambda v, a, b: (lambda z: (z / np.maximum.accumulate(z) - 1).min())(v[1:][pos[a]:pos[b] + 1])
D.append(dict(對象="^SP500TR", **{k: segdd(np.r_[1, B], *s) for k, s in SEG.items()}))
for g, m in G.items():
    h = day(m); w = h[1:].mean()
    for c in (.0005, .0002, .0010):
        v, n = sw_book(h, LG, c); x = stat(v, [A] + cal); fv = fix_book(w, reb, LG, c); f = stat(fv, cal and [A] + cal); k = {}
        if c == .0005:
            rg = np.random.default_rng(5); q = np.array([stat(sw_book(day(scr(m, rg)), LG, c)[0], [A] + cal) for _ in range(200)]); F[g] = q; pc = 100 * (q[:, 2] < x[2]).mean(); k = dict(假比值中位=np.median(q[:, 2]), 假比值95=np.quantile(q[:, 2], .95), 比值百分位=pc, 年化百分位=100 * (q[:, 0] < x[0]).mean(), 假過第1條=np.mean([c1(z) == "過" for z in q]))
            o = [c1(x) == "過", x[2] > f[2], pc >= 95]; k["判"] = "合格" if all(o) else "另列" if o[0] else "不合格" if not any(o) and c1(x) == "沒過" else "見三條"; k["三條"] = "".join("✓" if z else "✗" for z in o)
            D.append(dict(對象=g, **{a: segdd(v, *s) for a, s in SEG.items()}))
        row(g, "主", c, x, n, w, 固定年化=f[0], 固定回落=f[1], 固定比值=f[2], **k)
# 描述臂
Dv, D3 = num("fred_VIXCLS"), num("fred_VXVCLS"); BA = num("fred_BAA10Y"); allc = list(SPY.index); full = BA.reindex(sorted(set(BA.index) | set(allc))).ffill()
prev = pd.Series([np.nan] + [full[d] for d in allc[:-1]], index=allc); ma = prev.rolling(130).mean(); dj = (Dv.reindex(allc).ffill() < D3.reindex(allc).ffill()); dy = prev <= ma + 1e-9
for g, s in (("格一", dj), ("格二", dy), ("格三", dj & dy)):
    q = s.to_numpy(); ix = [allc.index(d) for d in cal]; h = np.array([q[i - 1] for i in ix]); v, n = sw_book(h, LG, .0005); row(g, "a 每天判（乙用過去130日平均）", .0005, stat(v, [A] + cal), n, h[1:].mean())
for g, m in (("格二", y52), ("格三", jia & y52)): h = day(m); v, n = sw_book(h, LG, .0005); row(g, "b 52週平均", .0005, stat(v, [A] + cal), n, h[1:].mean())
for g, m in G.items(): h = day(m); v, n = sw_book(h, LT, .0005); row(g, "d 不平靜改國庫券", .0005, stat(v, [A] + cal), n, h[1:].mean())
# c：格二 1990-01～2007-12，2 倍腿＝^SP500TR 合成（A1 seq3：2r −(DTB3前日/100＋0.25%)/252 − 0.89%/252），1 倍腿＝^SP500TR；開盤用 ^GSPC 開收比
cc = [d for d in TR.index if "1990-01-02" <= d <= A]; wkp = pd.to_datetime(cc).to_period("W-FRI"); li = [i for i in range(len(cc) - 1) if wkp[i] != wkp[i + 1]]
bd = pd.Series([BA.index[BA.index.searchsorted(d) - 1] for d in cc], index=cc); bv = pd.Series([BA[k] for k in bd], index=cc)
pre = [d for d in BA.index if d < cc[0]]; wp = pd.Series(pre, index=pd.to_datetime(pre).to_period("W-FRI")).groupby(level=0).last(); hist = [BA[[x for x in pre if x < d][-1]] for d in wp.iloc[-26:-1]]      # 1990 前的週：以當週最後一個 BAA 日代替交易日、取前一日
S_ = pd.Series(hist + [bv.iloc[i] for i in li]); st = (S_ <= S_.rolling(26).mean() + 1e-9).to_numpy()[len(hist):]; xs = np.array([i + 1 for i in li]); h = np.zeros(len(cc), bool)
for k, i in enumerate(xs): h[i:] = st[k]
t = TR.adjclose.loc[cc].to_numpy(); r = np.r_[0, t[1:] / t[:-1] - 1]; go = (GS.open / GS.close).reindex(cc).to_numpy(); on = np.r_[1.0, t[1:] * go[1:] / t[:-1]]; tb = TB.reindex(sorted(set(TB.index) | set(cc))).ffill().loc[cc].to_numpy()
tot = 1 + 2 * r - np.r_[0, (tb[:-1] / 100 + .0025) / 252 + .0089 / 252]; u1 = 1 + 2 * (on - 1); LS = ((u1, tot / u1), (on, (1 + r) / on)); LS[0][1][0] = LS[1][1][0] = 1.0
v, n = sw_book(h, LS, .0005); x = stat(v, [cc[0]] + cc); z = stat(t, cc); row("格二", "c 1990-01～2007-12（合成2倍）", .0005, x, n, h[1:].mean(), 固定年化=z[0], 固定回落=z[1], 固定比值=z[2]); R[-1]["第1條"] = "描述（後三欄＝同窗^SP500TR）"
R, D = pd.DataFrame(R), pd.DataFrame(D); R.round(6).to_csv(f"{OUT}/B16_result.csv", index=False, encoding="utf-8-sig"); D.round(6).to_csv(f"{OUT}/B16_drawdown_segments.csv", index=False, encoding="utf-8-sig")
pd.set_option("display.width", 300, "display.max_columns", 40); print("B16", "乾跑" if DRY else "正式", cal[0], cal[-1], len(cal), "日｜基準 年化 %.4f 回落 %.4f 比值 %.4f" % b0); print(R.round(4).T.to_string()); print(D.round(4).to_string())
