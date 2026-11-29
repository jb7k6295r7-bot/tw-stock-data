# -*- coding: utf-8 -*-
"""單因子第二批：頻率表＋等價／退化檢查（登錄第五節；seq377）。⛔ 不碰任何報酬、超額、IC。
讀 $SCAN_BASE/factors（factors_b2.py 產出）。輸出 $SCAN_BASE/freq_b2.csv、freqmonthly/<S號>.csv、degen_b2.csv。"""
import os
import numpy as np, pandas as pd
import snap
D = snap.fix()

BASE = snap.BASE; FAC = os.path.join(BASE, "factors"); CACHE = os.path.join(BASE, "cache")
os.makedirs(os.path.join(BASE, "freqmonthly"), exist_ok=True)
U_df = pd.read_parquet(os.path.join(FAC, "universe.parquet"))
U = U_df.to_numpy(bool); sids = list(U_df.columns); me = pd.DatetimeIndex(pd.to_datetime(U_df.index))
hold = np.array([str(d.to_period("M") + 1) for d in me])
seg = np.where((hold >= "2017-03") & (hold <= "2021-12"), "探索", np.where((hold >= "2022-01") & (hold <= "2026-08"), "確認", ""))
MIN_VAL = 50
meta = pd.read_csv(os.path.join(CACHE, "universe_meta.csv"), dtype=str).set_index("stock_id").loc[sids]
OTC = (meta["market"].to_numpy() == "tpex")


def rd(code):
    return pd.read_parquet(os.path.join(FAC, f"{code}.parquet")).reindex(index=U_df.index, columns=sids).to_numpy(float)


def monthly(V, dirn="high"):
    rows = []; prev = None; pok = False
    for i in range(len(me)):
        u = U[i]; v = V[i]; ok = u & np.isfinite(v); nv = int(ok.sum())
        sv = v if dirn == "high" else -v
        pct = pd.Series(np.where(ok, sv, np.nan)).rank(pct=True, method="average").to_numpy()
        top = ok & (pct > 0.8); ntop = int(top.sum()); usable = nv >= MIN_VAL and ntop > 0
        to = 1 - (top & prev).sum() / ntop if (usable and pok and ntop > 0) else np.nan
        vv = v[ok]
        tie = float(pd.Series(vv).duplicated(keep=False).mean()) if nv else np.nan
        # 前組切點同分：值等於前組最小值、卻沒進前組的檔數
        cut_tie = int((ok & ~top & (sv == sv[top].min())).sum()) if ntop else 0
        rows.append(dict(form=str(me[i].date()), hold=hold[i], seg=seg[i], nuni=int(u.sum()), nval=nv, ntop=ntop, usable=usable, turnover=to,
                         zero=float((vv == 0).mean()) if nv else np.nan, pos=float((vv > 0).mean()) if nv else np.nan,
                         neg=float((vv < 0).mean()) if nv else np.nan, tie=tie, cut_tie=cut_tie,
                         nuni_twse=int((u & ~OTC).sum()), nval_twse=int((ok & ~OTC).sum()), nuni_tpex=int((u & OTC).sum()), nval_tpex=int((ok & OTC).sum()),
                         top_neg=int((top & (v < 0)).sum()), top_zero=int((top & (v == 0)).sum())))
        prev, pok = top, usable
    return pd.DataFrame(rows)


SPEC = [("S31", "借券賣出餘額占股本", "月底 sbl_balance（借券賣出當日餘額，股）÷ 同日 shares；不在 sbl／otcsbl 表內＝缺值；取高", "資料日當天收盤後（TWT93U 23:59 收）"),
        ("S51", "自由現金流殖利率", "近四季（單季 operating_cash_flow_ytd＋單季 capex_ytd）合計 ÷ 月底市值（未還原收盤×shares）；四季連續有值；取高", "上傳時戳 t57sb01（AI1 優先、否則最早文件）＜ 月底隔天 00:00，且 ≥ 法定期限已過最近一季 − 1"),
        ("S89", "資本支出強度", "近四季資本支出合計（−單季 capex_ytd）÷ 最近一季期末 total_assets；四季連續有值；取高", "同 S51")]
out = []; MON = {}
for code, name, defn, avail in SPEC:
    d = monthly(rd(code)); MON[code] = d
    d.to_csv(os.path.join(BASE, "freqmonthly", f"{code}.csv"), index=False)
    r = dict(S號=code, 因子=name, 定義=defn)
    for sg in ("探索", "確認"):
        x = d[d.seg == sg]
        r[f"可用月{sg}"] = int(x.usable.sum()); r[f"形成月數{sg}"] = len(x)
        r[f"母體中位{sg}"] = float(x.nuni.median()); r[f"有值中位{sg}"] = float(x.nval.median())
        r[f"有值最少{sg}"] = int(x.nval.min())
        r[f"可算比例中位{sg}"] = round(float((x.nval / x.nuni).median()), 4)
        r[f"上市可算比例中位{sg}"] = round(float((x.nval_twse / x.nuni_twse).median()), 4)
        r[f"上櫃可算比例中位{sg}"] = round(float((x.nval_tpex / x.nuni_tpex).median()), 4)
        r[f"前組檔數中位{sg}"] = float(x.loc[x.usable, "ntop"].median()) if x.usable.any() else np.nan
        r[f"前組檔數最少{sg}"] = int(x.loc[x.usable, "ntop"].min()) if x.usable.any() else np.nan
        r[f"月換手中位{sg}"] = round(float(x.turnover.median()), 3) if x.turnover.notna().any() else np.nan
        r[f"值＝0比例中位{sg}"] = round(float(x.zero.median()), 4)
        r[f"值＝0比例最大{sg}"] = round(float(x.zero.max()), 4)
        r[f"值>0比例中位{sg}"] = round(float(x.pos.median()), 4); r[f"值<0比例中位{sg}"] = round(float(x.neg.median()), 4)
        r[f"同分比例中位{sg}"] = round(float(x.tie.median()), 4); r[f"前組切點同分檔數最大{sg}"] = int(x.cut_tie.max())
        r[f"前組含負值檔數中位{sg}"] = float(x.top_neg.median()); r[f"前組含0檔數最大{sg}"] = int(x.top_zero.max())
    r["可用日規則"] = avail
    out.append(r)
fq = pd.DataFrame(out)
fq.to_csv(os.path.join(BASE, "freq_b2.csv"), index=False, encoding="utf-8-sig")
print(fq.T.to_string())

# ───── 等價／退化檢查（只用因子值與母體） ─────
V = {c: rd(c) for c in ("S31", "S51", "S89", "S54", "S56", "S57", "S90", "S24", "S25", "aux_S31_sbal_over_shares")}
DIRN = {"S31": 1, "S51": 1, "S89": 1, "S54": 1, "S56": -1, "S57": -1, "S90": 1, "S24": 1, "S25": 1, "aux_S31_sbal_over_shares": 1}   # 64 格登錄方向；aux 取高
PAIRS = [("S51", "S54"), ("S51", "S56"), ("S51", "S57"), ("S51", "S89"), ("S89", "S90"), ("S89", "S57"),
         ("S31", "aux_S31_sbal_over_shares"), ("S31", "S25"), ("S31", "S24"), ("S31", "S57")]


def front(v, u, d):
    ok = u & np.isfinite(v)
    pct = pd.Series(np.where(ok, d * v, np.nan)).rank(pct=True).to_numpy()
    return ok & (pct > 0.8)


rows = []
for i in range(len(me)):
    if not seg[i]:
        continue
    u = U[i]; r = dict(form=str(me[i].date()), seg=seg[i])
    for a, b in PAIRS:
        va, vb = V[a][i], V[b][i]
        m = u & np.isfinite(va) & np.isfinite(vb)
        r[f"rho_{a}_{b}"] = pd.Series(va[m]).rank().corr(pd.Series(vb[m]).rank()) if m.sum() > 10 else np.nan
        r[f"n_{a}_{b}"] = int(m.sum())
        ta_, tb = front(va, u, DIRN[a]), front(vb, u, DIRN[b])
        r[f"ovl_{a}_in_{b}"] = (ta_ & tb).sum() / ta_.sum() if ta_.sum() else np.nan     # a 前組落在 b 前組（b 依 64 格登錄方向）的比例
    rows.append(r)
dg = pd.DataFrame(rows); dg.to_csv(os.path.join(BASE, "degen_b2.csv"), index=False)
summ = []
for a, b in PAIRS:
    for sg in ("探索", "確認"):
        x = dg[dg.seg == sg]
        summ.append(dict(對=f"{a}×{b}", 段=sg, Spearman中位=round(x[f"rho_{a}_{b}"].median(), 3), Spearman最小=round(x[f"rho_{a}_{b}"].min(), 3),
                         Spearman最大=round(x[f"rho_{a}_{b}"].max(), 3), 前組重疊中位=round(x[f"ovl_{a}_in_{b}"].median(), 3),
                         隨機基準=0.2, 共同有值中位=int(x[f"n_{a}_{b}"].median())))
sm = pd.DataFrame(summ)
sm.to_csv(os.path.join(BASE, "degen_b2_summary.csv"), index=False, encoding="utf-8-sig")
print(sm.to_string())
