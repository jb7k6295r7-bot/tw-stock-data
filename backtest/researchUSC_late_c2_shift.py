"""C2 事件表：舊申報時刻（b33bde6814）對更正版（3d1cad8705）差多少。⛔ 不算報酬；事件規則呼叫 researchUSC_late_c2 原函式。"""
import gzip, io, os, subprocess, sys, tempfile
import numpy as np, pandas as pd
sys.path.insert(0, os.path.expanduser("~/tw-p17")); from backtest import researchUSC_late_c2 as M
meta, ST = M.C3.load_cache(); cal = meta["cal"]; cs = np.array([str(x.date()) for x in cal]); n = len(cal); sids = sorted(ST); ix = {s: i for i, s in enumerate(sids)}; O = np.column_stack([ST[s]["O"] for s in sids]); ok = np.column_stack([ST[s]["valid"] for s in sids]) & (np.nan_to_num(O) > 0); mb = np.column_stack([ST[s]["member"] for s in sids]); w0, wE = np.searchsorted(cs, M.W0), np.searchsorted(cs, M.AV_END, side="right") - 1; r = {}
for c in ("b33bde6814", "3d1cad8705"):
    d = os.path.expanduser(f"~/us_work/ins_{c}"); os.makedirs(d, exist_ok=True)
    for y in range(2013, 2027): open(f"{d}/form4_{y}.csv.gz", "wb").write(subprocess.run(["git", "-C", os.path.expanduser("~/us-stock-data"), "show", f"{c}:data/insider/form4_{y}.csv.gz"], capture_output=True, check=True).stdout)
    M.INS = d; F, _ = M.read_form4(); ys, yms = M.hist_sets(F); B, _ = M.build_buys(F, cs, ys, yms); t = []
    for tk, a in zip(B.ticker, B.av): t.append(next((s for s in sorted(tk.split(";")) if s in ix and mb[a, ix[s]] and ok[a, ix[s]]), None) if 0 <= a < n else None)
    B["sid"] = t; B["is_A"] = True; B["is_B"] = B.cls == "機會"; B["is_D"] = B.ceo; B["is_C"] = False; B.loc[M.cluster_events(B), "is_C"] = True; Q = B[(B.av >= w0) & (B.av <= wE) & B.sid.notna()]; E = {}
    for k in "ABCD":
        keep = []
        for _, g in Q[Q["is_" + k]].sort_values(["issuer_cik", "av", "sid", "owner1"]).groupby("issuer_cik", sort=False):
            z = -10 ** 9
            for i, a in zip(g.index, g.av):
                if not (z < a <= z + 20): keep.append(i); z = a
        E[k] = B.loc[keep]
    r[c] = (B, E)
(b0, e0), (b1, e1) = r.values(); k = ["issuer_cik", "owner1", "trans_date"]; m = b0[k + ["av"]].merge(b1[k + ["av"]], on=k, how="outer", suffixes=("0", "1"), indicator=True); print("A 級買進（合併後）", len(b0), len(b1), m._merge.value_counts().to_dict()); b = m[m._merge == "both"]; dv = (b.av1 - b.av0)[(b.av0 >= 0) & (b.av1 >= 0)]; print("可用日變動", dv.value_counts().to_dict(), "比例", round((dv != 0).mean(), 4))
for q in "ABCD":
    x = e0[q][k + ["av", "sid"]].merge(e1[q][k + ["av", "sid"]], on=k, how="left", suffixes=("", "1")); print(q, "事件", len(e0[q]), "→", len(e1[q]), "｜舊事件中：同筆晚 1 日", int((x.av1 == x.av + 1).sum()), "同日", int((x.av1 == x.av).sum()), "不再是事件", int(x.av1.isna().sum()), "其他", int((x.av1.notna() & ~x.av1.isin([0]) & (x.av1 != x.av) & (x.av1 != x.av + 1)).sum()), "｜晚 1 日比例", round((x.av1 == x.av + 1).mean(), 4))
