# -*- coding: utf-8 -*-
"""單因子第三批：頻率表＋等價／退化檢查（登錄 1223-1254 第五節；seq544、seq377）。⛔ 不碰任何報酬、超額、IC。
monthly 的寫法照 freq_b2.py（該檔 import 就會跑，所以照抄）；S69 方向取低（早交）。輸出 $SCAN_BASE/freq_b3.csv、freqmonthly/、degen_b3.csv、degen_b3_summary.csv。"""
import os
import numpy as np, pandas as pd
import snap
D = snap.fix()
BASE = snap.BASE; FAC = os.path.join(BASE, "factors"); CACHE = os.path.join(BASE, "cache"); B2F = os.path.expanduser("~/scanadd/b2/factors")
os.makedirs(os.path.join(BASE, "freqmonthly"), exist_ok=True)
U_df = pd.read_parquet(os.path.join(FAC, "universe.parquet")); U = U_df.to_numpy(bool); sids = list(U_df.columns)
me = pd.DatetimeIndex(pd.to_datetime(U_df.index)); hold = np.array([str(d.to_period("M") + 1) for d in me])
seg = np.where((hold >= "2017-03") & (hold <= "2021-12"), "探索", np.where((hold >= "2022-01") & (hold <= "2026-08"), "確認", ""))
OTC = pd.read_csv(os.path.join(CACHE, "universe_meta.csv"), dtype=str).set_index("stock_id").loc[sids]["market"].to_numpy() == "tpex"
SRC = {"S42": B2F, "S57": B2F, "S70": B2F}        # 財報類比較因子：第二批同面板月底值


def rd(c):
    return pd.read_parquet(os.path.join(SRC.get(c, FAC), f"{c}.parquet")).reindex(index=U_df.index, columns=sids).to_numpy(float)


def front(v, u, d):
    ok = u & np.isfinite(v)
    pct = pd.Series(np.where(ok, d * v, np.nan)).rank(pct=True, method="average").to_numpy()
    return ok & (pct > 0.8)


def monthly(V, d):
    rows = []; prev = None; pok = False
    for i in range(len(me)):
        u, v = U[i], V[i]; ok = u & np.isfinite(v); nv = int(ok.sum()); sv = d * v
        top = front(v, u, d); nt = int(top.sum()); us = nv >= 50 and nt > 0; vv = v[ok]
        rows.append(dict(form=str(me[i].date()), hold=hold[i], seg=seg[i], nuni=int(u.sum()), nval=nv, ntop=nt, usable=us,
                         turnover=1 - (top & prev).sum() / nt if us and pok else np.nan, zero=float((vv == 0).mean()) if nv else np.nan,
                         tie=float(pd.Series(vv).duplicated(keep=False).mean()) if nv else np.nan,
                         cut_tie=int((ok & ~top & (sv == sv[top].min())).sum()) if nt else 0,
                         top_min=float(vv.size and v[top].min()) if nt else np.nan, top_max=float(v[top].max()) if nt else np.nan, med=float(np.median(vv)) if nv else np.nan,
                         nuni_twse=int((u & ~OTC).sum()), nval_twse=int((ok & ~OTC).sum()), nuni_tpex=int((u & OTC).sum()), nval_tpex=int((ok & OTC).sum())))
        prev, pok = top, us
    return pd.DataFrame(rows)


SPEC = [("S68", "當沖比率", 1), ("S69", "營收公布早晚（早交）", -1), ("S71a", "現金股利連續成長年數", 1), ("S71b", "配發率", 1)]
out = []
for c, name, d in SPEC:
    m = monthly(rd(c), d); m.to_csv(os.path.join(BASE, "freqmonthly", f"{c}.csv"), index=False)
    r = dict(S號=c, 因子=name, 方向="取高" if d > 0 else "取低")
    for sg in ("探索", "確認"):
        x = m[m.seg == sg]; q = lambda k, n=1: round(float(x[k].median()), n)
        r.update({f"可用月／形成月{sg}": f"{int(x.usable.sum())}／{len(x)}", f"母體中位{sg}": q("nuni"), f"有值中位{sg}": q("nval"), f"有值最少{sg}": int(x.nval.min()),
                  f"可算比例上市{sg}": round(float((x.nval_twse / x.nuni_twse).median()), 4), f"可算比例上櫃{sg}": round(float((x.nval_tpex / x.nuni_tpex).median()), 4),
                  f"前組檔數中位{sg}": q("ntop"), f"前組檔數最少{sg}": int(x.ntop.min()), f"前組檔數最多{sg}": int(x.ntop.max()), f"前組占有值中位{sg}": round(float((x.ntop / x.nval).median()), 4),
                  f"月換手中位{sg}": q("turnover", 3), f"值＝0比例中位{sg}": q("zero", 4), f"同分比例中位{sg}": q("tie", 4), f"切點同分沒進前組檔數中位{sg}": q("cut_tie"),
                  f"前組最小值中位{sg}": q("top_min", 4), f"前組最大值中位{sg}": q("top_max", 4), f"全體中位{sg}": q("med", 4)})
    out.append(r)
fq = pd.DataFrame(out); fq.to_csv(os.path.join(BASE, "freq_b3.csv"), index=False, encoding="utf-8-sig"); print(fq.set_index("S號").T.to_string())

DIRN = {"S68": 1, "S69": -1, "S71a": 1, "S71b": 1, "S07": 1, "S10": 1, "S81": -1, "S70": -1, "S57": -1, "S42": 1, "S08": -1}   # 64 格登錄方向
PAIRS = [("S68", "S07"), ("S68", "S10"), ("S68", "S81"), ("S69", "S70"), ("S69", "S57"), ("S71a", "S71b"), ("S71a", "S42"), ("S71a", "S08"), ("S71b", "S42"), ("S71b", "S08")]
V = {c: rd(c) for c in DIRN}; rows = []
for i in np.flatnonzero(seg != ""):
    r = dict(form=str(me[i].date()), seg=seg[i])
    for a, b in PAIRS:
        va, vb = V[a][i], V[b][i]; m = U[i] & np.isfinite(va) & np.isfinite(vb)
        r[f"rho_{a}_{b}"] = pd.Series(va[m]).rank().corr(pd.Series(vb[m]).rank()) if m.sum() > 10 else np.nan; r[f"n_{a}_{b}"] = int(m.sum())
        ta, tb = front(va, U[i], DIRN[a]), front(vb, U[i], DIRN[b]); tr = front(vb, U[i], -DIRN[b])
        r[f"ovl_{a}_{b}"] = (ta & tb).sum() / max(ta.sum(), 1); r[f"ovlr_{a}_{b}"] = (ta & tr).sum() / max(ta.sum(), 1)
    rows.append(r)
dg = pd.DataFrame(rows); dg.to_csv(os.path.join(BASE, "degen_b3.csv"), index=False)
sm = pd.DataFrame([dict(對=f"{a}×{b}", 段=sg, Spearman中位=round(x[f"rho_{a}_{b}"].median(), 3), 最小=round(x[f"rho_{a}_{b}"].min(), 3), 最大=round(x[f"rho_{a}_{b}"].max(), 3),
                        前組重疊中位=round(x[f"ovl_{a}_{b}"].median(), 3), 對反向前組重疊中位=round(x[f"ovlr_{a}_{b}"].median(), 3), 共同有值中位=int(x[f"n_{a}_{b}"].median()))
                   for a, b in PAIRS for sg in ("探索", "確認") for x in [dg[dg.seg == sg]]])
sm.to_csv(os.path.join(BASE, "degen_b3_summary.csv"), index=False, encoding="utf-8-sig"); print(sm.to_string())
