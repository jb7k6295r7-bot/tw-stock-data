# -*- coding: utf-8 -*-
"""USREG-B13（sha 5de69813bc5e07d7）、B14（sha 35e9779c688c97fb）頻率表＋B10（sha 846822d04385b1ff）資料盤點。裁定 seq545 §三：核了才跑報酬。
⛔ 不算任何事件後報酬、組合淨值。用法：python us_freq.py <us-stock-data commit> <tw-stock-data commit> <輸出夾>"""
import io, os, subprocess, sys
import numpy as np, pandas as pd
US, TW = os.path.expanduser("~/us-stock-data"), os.path.expanduser("~/tw-stock-data")
CU, CT, OUT = sys.argv[1:4]; os.makedirs(OUT, exist_ok=True)
def rd(p, r=US, c=CU, **k): return pd.read_csv(io.BytesIO(subprocess.run(["git", "-C", r, "show", f"{c}:{p}"], capture_output=True, check=True).stdout), **k)
def runs(mask, lab):
    o = []; s = None
    for i, m in enumerate(list(mask) + [False]):
        if m and s is None: s = i
        if not m and s is not None: o.append((lab[s], lab[i - 1], i - s)); s = None
    return o

print("═══ B13"); x = rd("data/intel_feed/insider_form4_market_daily.csv", dtype={"filing_date": str}); x["ym"] = x.filing_date.str[:7]
print("列", len(x), x.filing_date.min(), x.filing_date.max(), "重複日", x.filing_date.duplicated().sum(), "空值", x[["n_issuers_P", "n_issuers_S"]].isna().sum().tolist())
g = x.groupby("ym")[["n_form4", "n_filings_P", "n_filings_S", "n_issuers_P", "n_issuers_S"]].sum(); g["days"] = x.groupby("ym").size()
g["NPR"] = (g.n_issuers_P - g.n_issuers_S) / (g.n_issuers_P + g.n_issuers_S); g["NPR_filings"] = (g.n_filings_P - g.n_filings_S) / (g.n_filings_P + g.n_filings_S)
assert list(g.index) == [str(p) for p in pd.period_range(g.index[0], g.index[-1], freq="M")]
def pct(s, L):   # 過去 L 個月（不含當月）裡 ＜ 當月的比例，同分算一半
    v = s.to_numpy(); return np.array([np.nan if i < L else 100 * ((v[i-L:i] < v[i]).sum() + .5 * (v[i-L:i] == v[i]).sum()) / L for i in range(len(v))])
def tab(p, hi, lo, a, tag):
    m = g.index >= a; lab = list(g.index[m]); q = p[m]; B, S = q >= hi, q <= lo; rb, rs = runs(B, lab), runs(S, lab)
    print(f"{tag}｜窗 {lab[0]}～{lab[-1]} {len(lab)} 月｜買多 {B.sum()} 月 {len(rb)} 段｜賣多 {S.sum()} 月 {len(rs)} 段｜中性 {(~B & ~S).sum()} 月"); return rb, rs
g["pct36"] = pct(g.NPR, 36); rb, rs = tab(g.pct36.to_numpy(), 80, 20, "2009-01", "主")
print("買多段", rb); print("賣多段", rs)
pd.DataFrame([("買多", *r) for r in rb] + [("賣多", *r) for r in rs], columns=["組", "起", "迄", "月數"]).to_csv(f"{OUT}/B13_segments.csv", index=False, encoding="utf-8-sig")
tab(g.pct36.to_numpy(), 90, 10, "2009-01", "a 90／10"); tab(pct(g.NPR, 60), 80, 20, "2011-01", "b 60月"); tab(pct(g.NPR_filings, 36), 80, 20, "2009-01", "c 份數")
g.round(4).to_csv(f"{OUT}/B13_monthly.csv", encoding="utf-8-sig")
yy = g.groupby(g.index.str[:4])[["n_form4", "n_filings_P", "n_filings_S", "n_issuers_P", "n_issuers_S", "days"]].sum(); yy["NPR月中位"] = g.groupby(g.index.str[:4]).NPR.median().round(3); print(yy.to_string()); yy.to_csv(f"{OUT}/B13_yearly.csv", encoding="utf-8-sig")
z = g[g.index >= "2009-01"]; h = pd.DataFrame({"買多": z.pct36 >= 80, "賣多": z.pct36 <= 20}).groupby(z.index.str[:4]).sum(); print(h.T.to_string())

print("═══ B14"); m = rd("data/intel_feed/us_margin_debt_monthly.csv", dtype={"ym": str}).set_index("ym"); M = pd.to_numeric(m.debit_balances_musd)
sp = rd("data/macro/yahoo_GSPC.csv"); P = sp.groupby(sp.date.str[:7]).close.last()
idx = [str(p) for p in pd.period_range("1997-01", "2026-10", freq="M")]; print("融資缺月", [i for i in idx if i not in M.index or pd.isna(M.get(i))], "來源", m.source.value_counts().to_dict())
M, P = M.reindex(idx), P.reindex(idx); dm, dp = M / M.rolling(12).max() - 1, P / P.rolling(12).max() - 1
def ev(mask):
    o = []; last = None                                    # 第一次成立；之後 3 個月內同組再成立不算新事件
    for i, k in enumerate(idx):
        if k >= "1998-01" and mask.iloc[i]:
            if last is None or i - last > 3: o.append(k)
            last = i if (last is None or i - last > 3) else last
    return o
def ab(tm, tp): return (dm <= -tm + 1e-12) & (dp <= -tp + 1e-12), (dp <= -tp + 1e-12) & (dm > -tm + 1e-12)
rows = []
for tm, tp in ((.25, .20), (.20, .20), (.30, .20), (.25, .15), (.25, .25)):
    A, B = ab(tm, tp); a, b = ev(A), ev(B); w = pd.Series(idx) >= "1998-01"
    ra, rb_ = runs(A.to_numpy(), idx), runs(B.to_numpy(), idx)
    print(f"融資−{tm:.0%} 跌深−{tp:.0%}｜A 成立 {int(A.sum())} 月、連續段 {len(ra)}、事件 {len(a)} {a}｜B 成立 {int(B.sum())} 月、連續段 {len(rb_)}、事件 {len(b)} {b}")
    if (tm, tp) == (.25, .20):
        print("A 段", ra, "\nB 段", rb_)
        for t, L in (("A", a), ("B", b)):
            for k in L: rows.append(dict(組=t, 事件月=k, 融資對12月高=round(dm[k], 4), 指數對12月高=round(dp[k], 4), 主進場月=str(pd.Period(k) + 2)))
        pd.DataFrame({"融資": M, "對12月高": dm.round(4), "SP500": P.round(2), "指數對12月高": dp.round(4), "A": A, "B": B}).to_csv(f"{OUT}/B14_monthly.csv", encoding="utf-8-sig")
e = pd.DataFrame(rows); print(e.to_string()); e.to_csv(f"{OUT}/B14_events.csv", index=False, encoding="utf-8-sig")

print("═══ B10"); fx = rd("data/macro/cbc_BP01D01_NTD.csv").set_index("date").ntd_per_usd
S = {k: rd(f"data/macro/yahoo_{k}.csv").set_index("date") for k in ("SPY", "QQQ", "SSO")}
tw = rd("data/stocks/0050.csv", TW, CT).set_index("date"); L2 = rd("data/stocks/00631L.csv", TW, CT).set_index("date")
early = subprocess.run(["git", "-C", TW, "ls-tree", "-r", "--name-only", CT, "data/early"], capture_output=True, text=True).stdout.split("\n"); print("早年 0050 檔", [p for p in early if "0050." in p])
cal = [d for d in rd("data/meta/calendar_twse.csv", TW, CT, dtype=str).iloc[:, 0] if "2017-03-02" <= d <= "2026-08-24"]
print("主窗台股交易日", len(cal), "0050 缺", sum(d not in tw.index for d in cal), "匯率當日缺", sum(d not in fx.index for d in cal), [d for d in cal if d not in fx.index][:12])
for k, v in S.items():
    w = v[(v.index >= "2007-01-02") & (v.index <= "2026-09-30")]; f = w.adjclose / w.close; dv = (f / f.shift() - 1); print(k, w.index[0], w.index[-1], len(w), "空值", int(w[["close", "adjclose"]].isna().sum().sum()), "可由 adjclose 反推的除息次數", int((dv > 2e-5).sum()))
print("00631L 起", L2.index[0]); u = np.array(sorted(S["SPY"].index)); c = pd.Series([u[np.searchsorted(u, d) - 1] for d in cal], index=cal); print("主窗台股日配到的美股收盤重複（美股休市）", int(c.duplicated().sum()), "最舊落後日曆天", max((pd.Timestamp(a) - pd.Timestamp(b)).days for a, b in c.items()))
print("每年第一個交易日再平衡次數", len({d[:4] for d in cal}) - 1)
