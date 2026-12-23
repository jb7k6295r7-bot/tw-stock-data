# -*- coding: utf-8 -*-
"""USREG-B18（sha 27d6c40ceb149db5）半年季節性報酬。裁定 seq551 §五（三處讀法核）。用法：python <本檔> <us-stock-data commit> <輸出夾> [dry]
1990-10-31 收盤持 1 倍腿起步（進場付一次），11 月第一個交易日開盤換 2 倍、5 月第一個交易日開盤換回；到 2026-10 最後交易日收盤。
1 倍腿：^SP500TR 到 1993-01-29，之後 SPY；2 倍腿：^SP500TR 合成（A1 seq3 式）到 2006-06-30，之後真實 SSO；接縫不計成本。^SP500TR 的開盤＝收盤 × ^GSPC 開收比。
②固定 50／50 每週第一個交易日開盤再平衡、按買賣金額付成本；③每個 11～10 月年度隨機挑 6 個月，200 次（default_rng(5)），成本照付。dry＝亂數價。"""
import io, os, subprocess, sys
import numpy as np, pandas as pd
C, OUT = sys.argv[1:3]; DRY = "dry" in sys.argv; os.makedirs(OUT, exist_ok=True); A, Z = "1990-10-31", "2026-10-30"
rd = lambda p: pd.read_csv(io.BytesIO(subprocess.run(["git", "-C", os.path.expanduser("~/us-stock-data"), "show", f"{C}:data/macro/{p}.csv"], capture_output=True, check=True).stdout), dtype={"date": str}, float_precision="round_trip").set_index("date")
def px(k, s):
    v = rd("yahoo_" + k)
    if DRY: r = np.random.default_rng(s).normal(.0002, .006 * (1 + (k == "SSO")), (len(v), 2)); c = 100 * np.exp(np.cumsum(r.sum(1))); v = pd.DataFrame({"open": c / np.exp(r[:, 1]), "close": c, "adjclose": c}, index=v.index)
    return v
SPY, SSO, TR, GS = px("SPY", 1), px("SSO", 2), px("SP500TR", 3), px("GSPC", 3); TB = pd.to_numeric(rd("fred_DTB3").value, errors="coerce").dropna()
cal = [d for d in TR.index if A <= d <= Z]; n = len(cal); assert cal[0] == A and cal[-1] == Z and all(d in GS.index for d in cal) and all(d in SPY.index for d in cal if d >= "1993-01-29") and all(d in SSO.index for d in cal if d >= "2006-06-21")
def legs(v): v = v.reindex(cal); k = v.adjclose / v.close; o, c = v.open * k, v.adjclose; return (o / c.shift()).to_numpy(), (c / o).to_numpy()
t = TR.adjclose.loc[cal].to_numpy(); go = (GS.open / GS.close).loc[cal].to_numpy(); on = np.r_[1.0, t[1:] * go[1:] / t[:-1]]; r = np.r_[0, t[1:] / t[:-1] - 1]
tb = TB.reindex(sorted(set(TB.index) | set(cal))).ffill().loc[cal].to_numpy(); tot = 1 + 2 * r - np.r_[0, (tb[:-1] / 100 + .0025) / 252 + .0089 / 252]; u = 1 + 2 * (on - 1)
D = np.array(cal); s1, s2 = D > "1993-01-29", D > "2006-06-30"; p, q = legs(SPY), legs(SSO)
ONE = (np.where(s1, p[0], on), np.where(s1, p[1], (1 + r) / on)); TWO = (np.where(s2, q[0], u), np.where(s2, q[1], tot / u)); dd = np.array([(pd.Timestamp(a) - pd.Timestamp(b)).days for a, b in zip(cal[1:], cal[:-1])]); CASH = (np.r_[1.0, 1 + tb[:-1] / 100 * dd / 360], np.ones(n))
assert np.isfinite(np.r_[ONE[0], ONE[1], TWO[0], TWO[1]]).all()
def stat(v, a=0, b=None):                  # v 長度 n（收盤淨值）；段 [a,b]
    b = n - 1 if b is None else b; z = v[a:b + 1]; y = (pd.Timestamp(cal[b]) - pd.Timestamp(cal[a])).days / 365.25; c = (z[-1] / z[0]) ** (1 / y) - 1; m = (z / np.maximum.accumulate(z) - 1).min(); return c, m, c / -m
def full(v, c0): b = np.r_[1.0, v]; y = (pd.Timestamp(Z) - pd.Timestamp(A)).days / 365.25; c = b[-1] ** (1 / y) - 1; m = (b / np.maximum.accumulate(b) - 1).min(); return c, m, c / -m
def sw(h, lo, c):
    pv = np.r_[False, h[:-1]]; x = np.where(pv, TWO[0], lo[0]) * np.where(h, TWO[1], lo[1]); s = h != pv; x = x * np.where(s, (1 - c) ** (1 if lo is CASH else 2), 1.0); x[0] = 1 - c; return np.cumprod(x), int(s.sum())
def fix(w, c):
    wk = pd.to_datetime(cal).to_period("W-FRI"); a, b = w * (1 - c), (1 - w) * (1 - c); V = [a + b]
    for i in range(1, n):
        a *= TWO[0][i]; b *= ONE[0][i]
        if wk[i] != wk[i - 1]: T = a + b; T -= abs(a - w * T) * 2 * c; a, b = w * T, (1 - w) * T
        a *= TWO[1][i]; b *= ONE[1][i]; V.append(a + b)
    return np.array(V)
mo = np.array([int(d[5:7]) for d in cal]); yy = np.array([int(d[:4]) for d in cal]); fy = np.where(mo >= 11, yy, yy - 1) - 1990; mi = (mo - 11) % 12; h = np.isin(mo, (11, 12, 1, 2, 3, 4)); assert not h[0]; pre = np.arange(n) == 0; fy[0] = -1
b0 = stat(t); c1 = lambda x, b=b0: "過" if x[0] > b[0] and x[2] >= b[2] else "只年化較高" if x[0] > b[0] else "沒過"
R = []; add = lambda arm, c, x, b, nn=None, **k: R.append(dict(臂=arm, 每邊成本=c, 年化=x[0], 回落=x[1], 比值=x[2], 基準年化=b[0], 基準回落=b[1], 基準比值=b[2], 第1條=c1(x, b), 換手=nn, **k))
rg = np.random.default_rng(5); MM = [np.array([rg.permutation(12) < 6 for _ in range(36)]) for _ in range(200)]; assert all((m.sum(1) == 6).all() for m in MM)
hm = lambda m: np.where(pre, False, m[np.maximum(fy, 0), mi])
def pct(c): x = full(sw(h, ONE, c)[0], c); f = np.array([full(sw(hm(m), ONE, c)[0], c) for m in MM]); return x, f, 100 * (f[:, 2] < x[2]).mean(), 100 * (f[:, 0] < x[0]).mean()
for c in (.0005, .0002, .0010):
    v, k = sw(h, ONE, c); x = full(v, c); f = full(fix(.5, c), c); z = dict(固定50年化=f[0], 固定50回落=f[1], 固定50比值=f[2])
    if c == .0005:
        MAIN = v; _, F, pc, pa = pct(c); _, F0, pc0, _ = pct(0.0); ok = [c1(x) == "過", x[2] > f[2], pc >= 95]
        z |= dict(隨機比值中位=np.median(F[:, 2]), 隨機比值95=np.quantile(F[:, 2], .95), 比值百分位=pc, 年化百分位=pa, 不計成本百分位=pc0, 隨機平均換手=np.mean([sw(hm(m), ONE, c)[1] for m in MM]), 三條="".join("✓" if q_ else "✗" for q_ in ok), 判="合格" if all(ok) else "另列" if ok[0] else "不合格")
    add("主", c, x, b0, k, **z)
ix = lambda d: max(i for i, x in enumerate(cal) if x <= d)
for nm, a, b in (("a 真實SSO 2006-07～2026-10", ix("2006-06-30"), n - 1), ("b 1990-11～2007-12", 0, ix("2007-12-31")), ("b 2008-01～2026-10", ix("2007-12-31"), n - 1)): add(nm, .0005, stat(MAIN, a, b), stat(t, a, b))
v, k = sw(h, CASH, .0005); v[0] = 1.0; add("c 5～10月改國庫券", .0005, full(v, .0005), b0, k)
# d 與必報：以月底收盤切
me = {(y, m): i for i, (y, m) in enumerate(zip(yy, mo))}; E = []
for j in range(36):
    y = 1990 + j; o, a, e = me[y, 10], me[y + 1, 4], me[y + 1, 10]; E.append(dict(年度=f"{y}-11～{y + 1}-10", TR_11到4月=t[a] / t[o] - 1, TR_5到10月=t[e] / t[a] - 1, 策略_11到4月=MAIN[a] / MAIN[o] - 1, 策略_5到10月=MAIN[e] / MAIN[a] - 1))
E = pd.DataFrame(E); E["差"] = E.TR_11到4月 - E.TR_5到10月; g = np.random.default_rng(5).integers(0, 36, (4000, 36)); ci = np.quantile(E.差.to_numpy()[g].mean(1), [.025, .975])
i = int(np.argmin(MAIN / np.maximum.accumulate(MAIN))); hi = int(np.argmax(MAIN[:i + 1])); lost = {k: float(np.log(np.where(m, np.r_[1, MAIN[1:] / MAIN[:-1]], 1))[hi + 1:i + 1].sum()) for k, m in (("11到4月", h), ("5到10月", ~h))}
seg = lambda v, a, b: (lambda z: (z / np.maximum.accumulate(z) - 1).min())(v[ix(a):ix(b) + 1]); R = pd.DataFrame(R)
info = dict(差平均=E.差.mean(), 差95下=ci[0], 差95上=ci[1], 冬半年較高年數=int((E.差 > 0).sum()), 冬平均=E.TR_11到4月.mean(), 夏平均=E.TR_5到10月.mean(), 差平均_1990到2007=E.差[:18].mean(), 差平均_2008後=E.差[18:].mean(), 最大回落起=cal[hi], 最大回落底=cal[i], 回落中_11到4月累計=np.exp(lost["11到4月"]) - 1, 回落中_5到10月累計=np.exp(lost["5到10月"]) - 1,
    策略_2008冬最大跌=seg(MAIN, "2008-10-31", "2009-04-30"), 大盤_2008冬最大跌=seg(t, "2008-10-31", "2009-04-30"), 策略_2008冬報酬=E.策略_11到4月[18], 大盤_2008冬報酬=E.TR_11到4月[18], 策略_2020最大跌=seg(MAIN, "2020-01-31", "2020-04-30"), 大盤_2020最大跌=seg(t, "2020-01-31", "2020-04-30"), 策略_2020三月報酬=MAIN[ix("2020-03-31")] / MAIN[ix("2020-02-28")] - 1, 大盤_2020三月報酬=t[ix("2020-03-31")] / t[ix("2020-02-28")] - 1)
sv = lambda d, k: d.to_csv(f"{OUT}/B18_{k}.csv", index=False, encoding="utf-8-sig"); sv(R.round(6), "result"); sv(E.round(4), "halfyears"); sv(pd.DataFrame([info]).round(5), "info")
pd.set_option("display.width", 250, "display.max_columns", 40); print("B18", "乾跑" if DRY else "正式", cal[0], cal[-1], n, "日 換手", k); print(R.round(4).T.to_string()); print(pd.Series({k: round(x, 4) if isinstance(x, float) else x for k, x in info.items()}).to_string()); print("" if DRY else E.round(3).to_string())
