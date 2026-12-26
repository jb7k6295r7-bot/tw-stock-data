# -*- coding: utf-8 -*-
"""營量 v1／營飆 v1 停用門檻：比較對象 0050 → 大盤報酬指數（裁定 seq565 一；台股 seq608 §二-1）——回測線，2026-12-26。

    cd ~/tw-p17 && PYTHONPATH=~/tw-p17 ~/tw-p16/.venv/bin/python -m backtest.researchStopRule_tri <market_tri.csv>

同一個算法（researchStopRule §S2～S5 的 month_ends／path_stats／pct5／levels 原樣 import，⛔ 不另寫），只換基準序列；監控規則、⛔ 不計 N。
⛔ 只用歷史段：早年 2005-02-01～2014-12-31、主窗 2017-03-02～2026-08-24（最後月底 2026-07-31）；2026-09 起一天都不讀。
淨值 ＝ resultsBenchRejudge/eq_*.npz（eq_sha 逐條對過 resultsYL_integrate）；營量 1 條、營飆 200 顆取中位。
只有 x（近 12 個月輸給基準的第 5 百分位）和基準有關；Dmax、警戒線只看策略自己的淨值 ⇒ 依構造不變。
閘：用原 levels_monthly.csv 反推 0050 的 12 個月報酬 ⇒ 同一條路重算出舊 x（−0.188685、−0.255803）。
"""
import sys, json, os
import numpy as np, pandas as pd
from backtest import researchStopRule as S
OUT = "backtest/resultsStopRule_tri"; os.makedirs(OUT, exist_ok=True)
WIN = {"早年": ("2005-02-01", "2014-12-31"), "主": ("2017-03-02", "2026-08-24")}
tri = pd.read_csv(sys.argv[1]); tri = tri[tri["date"] <= "2026-08-24"].set_index("date").iloc[:, 0].astype(float)
OLD = pd.read_csv("backtest/resultsStopRule/levels_monthly.csv", usecols=["策略", "r", "段", "月底日", "月序", "R12", "D", "判後級", "判前級"], float_precision="round_trip")
J0 = json.load(open("backtest/resultsStopRule/stop_rule.json"))
ST = {}; gate = {"月底日不同": 0, "回落最大差": 0.0, "0050 反推最大離差": 0.0, "指數補值日": 0}
for wn, (a, b) in WIN.items():
    z = np.load(f"backtest/resultsBenchRejudge/eq_{wn}.npz"); cal = pd.DatetimeIndex(z["dates"]); w0, w1 = int(cal.searchsorted(pd.Timestamp(a))), int(cal.searchsorted(pd.Timestamp(b), side="right")) - 1
    ds = pd.Index(z["dates"]); B = tri.reindex(ds); gate["指數補值日"] += int(B.iloc[w0:w1 + 1].isna().sum()); B = B.ffill().to_numpy(float)
    ME = S.month_ends(cal, w0, w1); bret = {}
    for sn, k in (("營量 v1", "YL"), ("營飆 v1", "YF")):
        for r in range(z[k].shape[0]):
            eq = z[k][r]; s = S.path_stats(eq[:len(cal)], B, w0, w1, ME); ST[(wn, sn, r)] = s
            o = OLD[(OLD["策略"] == sn) & (OLD["r"] == r) & (OLD["段"] == wn)].sort_values("月序")
            gate["月底日不同"] += int((o["月底日"].to_numpy() != np.array([str(cal[m].date()) for m in ME])).sum()); gate["回落最大差"] = max(gate["回落最大差"], float(np.abs(o["D"].to_numpy() - s["D"]).max()))
            E = s["E"]; own = np.array([E[j] / E[j - 12] - 1 for j in range(12, len(E))]); br = own - o["R12"].to_numpy()[11:]
            bret.setdefault("v", br); gate["0050 反推最大離差"] = max(gate["0050 反推最大離差"], float(np.abs(br - bret["v"]).max())); s["old"] = own - bret["v"]
RES = {}
for sn in S.STRATS:
    n = 1 if sn == "營量 v1" else 200; f = lambda k, wns: [S.pct5(np.concatenate([ST[(w, sn, r)][k] for w in wns])) for r in range(n)]
    x = f("R12", ["早年", "主"]); xo = f("old", ["早年", "主"]); xm = float(np.median(x)); Dm = J0["①"][sn]["Dmax"]
    d = {"舊 x（對 0050）": J0["①"][sn]["x"], "閘：重算舊 x": float(np.median(xo)), "新 x（對大盤）": xm, "新 x 早年段": float(np.median(f("R12", ["早年"]))), "新 x 主窗段": float(np.median(f("R12", ["主"]))), "Dmax（不變）": Dm, "警戒 0.8×Dmax（不變）": 0.8 * Dm}
    if n > 1: d["新 x p10～p90"] = [float(np.quantile(x, .1)), float(np.quantile(x, .9))]
    per = []
    for r in range(n):
        n1 = n2 = 0; K = 0; bear = {2008: 0, 2022: 0}; ev = []
        for wn in WIN:
            s = ST[(wn, sn, r)]; lv = S.levels(s["RJ"], s["D"], xm, Dm); K += len(lv); z = np.load(f"backtest/resultsBenchRejudge/eq_{wn}.npz") if r == 0 else None
            o = OLD[(OLD["策略"] == sn) & (OLD["r"] == r) & (OLD["段"] == wn)].sort_values("月序")["月底日"].to_numpy()
            for m, v in zip(o, lv):
                if v["L"] >= 1 and int(m[:4]) in bear: bear[int(m[:4])] = 1
                if v["L"] == 1 and v["prev"] == 0: n1 += 1; ev.append(f"{m} 進級1 {v['why']}")
                if v["L"] == 2 and v["prev"] != 2: n2 += 1; ev.append(f"{m} 進級2 {v['why']}")
        per.append((n1, n2, 12 * n2 / K, bear[2008], bear[2022])); 
        if r == 0: d["歷史觸發（第 0 條）"] = ev
    P = np.array(per, float); d.update({"歷史進級1 次數（中位）": float(np.median(P[:, 0])), "歷史進級2 次數（中位）": float(np.median(P[:, 1])), "進級2 每年": float(np.median(P[:, 2])), "2008 有觸發比例": float(P[:, 3].mean()), "2022 有觸發比例": float(P[:, 4].mean())}); RES[sn] = d
RES["閘"] = gate; json.dump(RES, open(f"{OUT}/stop_rule_tri.json", "w"), ensure_ascii=False, indent=1); print(json.dumps(RES, ensure_ascii=False, indent=1))
