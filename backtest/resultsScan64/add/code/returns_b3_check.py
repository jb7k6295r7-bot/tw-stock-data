# -*- coding: utf-8 -*-
"""第三批報酬獨立核對：不用 returns_b3 的函式，用 pandas 逐月重算四格前組月超額、換手與扣成本後平均。"""
import os, sys, numpy as np, pandas as pd
B = os.environ["SCAN_BASE"]; P = np.load(B + "/cache/panel.npz"); cal = pd.to_datetime(P["cal"]); sid = [str(s) for s in P["sids"]]
ok = P["VALID"] == 1; C = pd.DataFrame(np.where(ok, P["C"], np.nan), cal, sid); F = C.ffill(); bad = pd.DataFrame(np.nan_to_num(P["BAD"]) > 0, cal, sid)
U = pd.read_parquet(B + "/factors/universe.parquet"); U.index = pd.to_datetime(U.index); R = pd.read_csv(B + "/returns_real/result_b3.csv", encoding="utf-8-sig"); err = 0
for code in ("S68", "S69", "S71a", "S71b"):
    V = pd.read_parquet(f"{B}/factors/{code}.parquet"); V.index = pd.to_datetime(V.index); out = []; pt = None
    for a, b in zip(U.index[:-1], U.index[1:]):
        i, j = cal.get_loc(a) + 1, cal.get_loc(b); r = F.iloc[j] / C.iloc[i] - 1; r[bad.iloc[i + 1:j + 1].any()] = np.nan
        u = U.loc[a].astype(bool); v = V.loc[a].reindex(sid)[u].dropna(); v = -v if code == "S69" else v; top = set(v.index[v.rank(pct=True) > .8])
        base = r[v.index] if code == "S69" else r[u]; t = 1 - len(top & pt) / len(top) if pt is not None else np.nan; pt = top; out.append((str((a.to_period("M") + 1)), r[list(top)].mean() - base.mean(), t))
    d = pd.DataFrame(out, columns=["m", "ex", "t"]).set_index("m")
    for sg, p, q in (("探索", "2017-03", "2021-12"), ("確認", "2022-01", "2026-08")):
        z = d[p:q]; o = R[(R.S號 == code) & (R.段 == sg)].iloc[0]; net = (z.ex - z.t.fillna(1) * .00585).mean(); g = [abs(z.ex.mean() - o["前五分之一月超額"]) < 6e-6, abs(z.t.mean() - o["換手"]) < 6e-4, abs(net - o["扣成本後超額"]) < 6e-6, len(z) == o["可用月"]]; err += 4 - sum(g); print(code, sg, len(z), "%.5f" % z.ex.mean(), "%.3f" % z.t.mean(), "%.5f" % net, g)
print("不符", err); sys.exit(err > 0)
