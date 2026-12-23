# -*- coding: utf-8 -*-
"""USREG-B13／B14 獨立核對：不用主程式函式。B13 乙：逐月（第一個交易日開盤到下個月第一個交易日開盤）複利重算年化；甲：六個月差；B14：六次事件 6 個月報酬。"""
import io, os, subprocess, sys, pandas as pd, numpy as np
CP, CI, OUT = sys.argv[1:4]; R = lambda c, p: pd.read_csv(io.StringIO(subprocess.check_output(["git", "-C", os.path.expanduser("~/us-stock-data"), "show", f"{c}:{p}"], text=True)))
i = R(CI, "data/intel_feed/insider_form4_market_daily.csv"); i["m"] = pd.PeriodIndex(i.filing_date, freq="M"); t = i.groupby("m")[["n_issuers_P", "n_issuers_S"]].sum(); n = (t.n_issuers_P - t.n_issuers_S) / (t.n_issuers_P + t.n_issuers_S)
q = n.rolling(37).apply(lambda w: 100 * ((w[:-1] < w[-1]).mean() + (w[:-1] == w[-1]).mean() / 2), raw=True)["2009-01":"2026-09"]; buy, sell = set(q.index[q >= 80]), set(q.index[q <= 20])
def oc(k): v = R(CP, f"data/macro/yahoo_{k}.csv"); v["date"] = pd.to_datetime(v.date); v = v.set_index("date"); return pd.DataFrame({"o": v.open * v.adjclose / v.close, "c": v.adjclose})
S, L = oc("SPY"), oc("SSO"); tb = R(CP, "data/macro/fred_DTB3.csv"); tb = pd.to_numeric(tb.set_index(pd.to_datetime(tb.date)).value, errors="coerce").dropna(); T = R(CP, "data/macro/yahoo_SP500TR.csv").set_index("date").close
mf = {m: g.index[0] for m, g in S.groupby(S.index.to_period("M"))}; ms = pd.period_range("2009-01", "2026-09", freq="M"); end = pd.Timestamp("2026-09-30"); bad = 0
Y = pd.read_csv(f"{OUT}/B13_yi.csv"); yr = (end - pd.Timestamp("2008-12-31")).days / 365.25
for tag, sig, k in (("乙1 賣多避開", sell, "TB"), ("乙2 買多加碼", buy, "L")):
    v = (1 - .0005) * S.o[mf[ms[0]]] / S.c["2008-12-31"]; st = "S"
    for m in ms:
        w = k if (m - 1) in sig else "S"
        if w != st: v *= .9995 ** (1 if k == "TB" else 2)
        a = mf[m]; X = S if w == "S" else L; last = m == ms[-1]; b = end if last else mf[m + 1]
        if w == "TB":
            ds = S.index[(S.index >= a) & (S.index <= b)]
            for x, y in zip(ds[:-1], ds[1:]): v *= 1 + tb.asof(x) / 100 * (y - x).days / 360
        else: v *= (X.c[b] if last else X.o[b]) / X.o[a]
        st = w
    an = v ** (1 / yr) - 1; o = Y[(Y.格 == tag) & (Y.每邊成本 == .0005)].年化.iloc[0]; ok = abs(an - o) < 2e-6; bad += not ok; print(tag, "核對 %.6f 主程式 %.6f" % (an, o), ok)
me = T.groupby(T.index.str[:7]).last(); f = pd.Series({m: me.get(str(m + 6), np.nan) / me[str(m)] - 1 if str(m + 6) <= "2026-11" else np.nan for m in q.index}); J = pd.read_csv(f"{OUT}/B13_jia.csv")
for nm, s in (("買多", buy), ("賣多", sell)):
    d = f[[m in s for m in f.index]].mean() - f[[m not in buy | sell for m in f.index]].mean(); o = J[(J.臂 == "主") & (J.組 == nm) & (J.持有月 == 6)].差.iloc[0]; ok = abs(d - o) < 2e-6; bad += not ok; print("甲", nm, "核對 %.6f 主程式 %.6f" % (d, o), ok)
E = pd.read_csv(f"{OUT}/B14_event_returns.csv"); G = R(CP, "data/macro/yahoo_GSPC.csv").set_index("date"); fd = pd.Series(G.index, G.index.str[:7]).groupby(level=0).first()
for _, e in E.iterrows():
    p = pd.Period(e.事件月, "M"); a, b = fd[str(p + 2)], fd[str(p + 8)]; op = lambda d: T[d] * G.open[d] / G.close[d]; r = op(b) / op(a) - 1; ok = abs(r - e.r6) < 1e-4 and e.進場日 == a; bad += not ok
print("B14 事件", len(E), "累計不符", bad); sys.exit(bad > 0)
