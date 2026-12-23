# -*- coding: utf-8 -*-
"""單因子第三批 fixture：不 import factors，直接讀原始 CSV 手算，對照 factors_b3.py 的值（⛔ 不碰報酬）。輸出 $SCAN_BASE/fixture_b3.csv。"""
import os
import pandas as pd, numpy as np
R = os.path.expanduser("~/scanb3_data/data/"); B = os.path.expanduser("~/scanadd/b3/"); rd = lambda p: pd.read_csv(R + p, dtype=str)
fac = {c: pd.read_parquet(B + f"factors/{c}.parquet") for c in ("S68", "S69", "S71a", "S71b")}
cal = sorted(rd("meta/calendar_twse.csv").iloc[:, 0]); out = []
div = pd.concat([rd("meta/dividend_split/twse.csv")[["date", "stock_id", "cash_div"]], rd("meta/dividend_split/tpex.csv")[["date", "stock_id", "cash_div"]]])
for s, sub in (("2330", "daytrade"), ("2412", "daytrade"), ("5347", "otcdaytrade"), ("6488", "otcdaytrade")):
    vol = rd(f"stocks/{s}.csv").set_index("date").volume.astype(float); d = div[div.stock_id == s]; y = d.cash_div.astype(float).groupby(d.date.str[:4]).sum()
    for me in ("2019-08-30", "2023-12-29", "2026-07-31"):
        assert me in fac["S68"].index
        k = cal.index(me); win = cal[k - 21:k - 1]; assert len(win) == 20 and win[-1] == cal[k - 2]
        a = b = 0.0; n = 0
        for w in win:
            x = rd(f"universe/{sub}/{w}.csv").set_index("stock_id")
            if s in x.index: a += float(x.shares[s]); b += vol[w]; n += 1
        v68 = a / b if n >= 15 else np.nan
        f = rd(f"meta/revenue_filed/{me[:7]}.csv"); per = str(pd.Period(me[:7]) - 1); f = f[(f.stock_id == s) & (f.period == per)]
        v69 = (pd.Timestamp(f.filed_date.iloc[0] + " " + f.filed_time.iloc[0]) - pd.Timestamp(me[:7] + "-01")).total_seconds() if len(f) and int(f.filed_date.iloc[0][8:]) <= 16 else np.nan
        K = int(me[:4]) - (me[5:7] != "12"); n71 = 0
        while n71 < 8 and y.get(str(K - n71), 0) > y.get(str(K - n71 - 1), 0) + 1e-9 and y.get(str(K - n71 - 1), 0) > 0: n71 += 1
        e = rd(f"mops/fin_hist/{K-1}Q4.csv"); e = e[(e.stock_id == s)].sort_values("report").eps_ytd.astype(float).iloc[0]
        v71 = y.get(str(K), 0) / e if e > 0 else np.nan
        for c, v in (("S68", v68), ("S69", v69), ("S71a", n71), ("S71b", v71)):
            g = float(fac[c].loc[me, s]); ok = (np.isnan(g) and np.isnan(v)) or abs(g - v) <= 1e-5 * max(1, abs(v)); out.append((s, me, c, v, g, ok))
o = pd.DataFrame(out, columns=["代號", "月底", "因子", "手算", "程式", "相符"]); o.to_csv(B + "fixture_b3.csv", index=False, encoding="utf-8-sig"); print(o.pivot_table(index=["代號", "月底"], columns="因子", values="程式").to_string()); print("相符", o.相符.sum(), "／", len(o)); print(o[~o.相符])
d4 = div[div.stock_id.str.fullmatch(r"\d{4}")]; print(d4[d4.duplicated(["stock_id", "date"], keep=False)])
m = pd.read_csv(B + "freqmonthly/S71a.csv"); m = m[m.seg.notna()]; print("S71a 前組最小年數 逐年:", m.groupby(m.form.str[:4]).agg(門檻=("top_min", "median"), 前組=("ntop", "median"), 有值=("nval", "median")).T.to_string())
