"""美股 C3s 用不同快照重算（裁定 seq551 §三：只重算、不另開比較）。用法：python <本檔> <世界檔夾> <標籤> <輸出 json>"""
import json, os, sys
import numpy as np
sys.path.insert(0, os.path.expanduser("~/tw-p17")); W, TAG, OUT = sys.argv[1:4]
from backtest import researchUSA4 as A4; A4.WORK = W
from backtest import researchUSC as K, researchUSC_c3 as C3, researchUSC3s_ops as O
R = K.rworld(); cal = R["cal"]; tick = R["Wd"]["tick"]; S = C3.mom_scores(); B, Kp, _ = K.rank_tables(S, R["memb"]["只500"]); w1 = R["w1"]; a = int(cal.searchsorted(__import__("pandas").Timestamp("2016-12-30"))); es = [e for e in S if a < e <= w1]
Kp = {e: v for e, v in Kp.items() if e > a}; B = {e: v for e, v in B.items() if e > a}; res, tr, s, bm = K.rank_main(Kp, B, a + 1, w1, a, w1); y = {}
for yr in range(2017, 2027): i = max(a, int(cal.searchsorted(__import__("pandas").Timestamp(f"{yr - 1}-12-31"), side="right")) - 1); j = min(w1, int(cal.searchsorted(__import__("pandas").Timestamp(f"{yr}-12-31"), side="right")) - 1); y[yr] = round(float(res["eq"][j] / res["eq"][i] - 1), 4)
V = O.tables(cal[-1].strftime("%m-%d") == "11-30"); od = {}
for e, b in V["BUY"].items():
    m = str(cal[e - 1])[:7]
    if m >= "2026-09": od[m] = [str(tick[j]) for j in b[:10]] + ["前20%檔數", len(V["KEEP"][e])]
P = {}
for e, h in res["holds"].items(): P[str(cal[e])[:7]] = sorted(str(tick[j]) for j in h)
json.dump(dict(標籤=TAG, 年化=s["年化"], 回落=s["回落"], 比值=s["比值"], 基準=bm, 出場筆=len(tr), 逐年=y, 前十=od, 持股=P), open(OUT, "w"), ensure_ascii=False)
