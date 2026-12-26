# -*- coding: utf-8 -*-
"""接 researchYLfeat：同一批 567 筆，補看沒看過的「可能領先」財報細項（使用者 2026-12-26 問還有沒有可分析的；⛔ 描述、不判、不計 N）。回測線。

    cd ~/tw-p17 && PYTHONPATH=~/tw-p17 ~/tw-p16/.venv/bin/python -m backtest.researchYLlead

═══ 讀法（⭐ 看結果前寫死）═══
 第 60 日前（上傳時戳＜當日、200 日內）最新一季 fs_xbrl。q ＝ 該季、b ＝ 去年同季、p ＝ 前一季；近四季營收 R4 由累計還原。
 合約負債（2018 起才有科目；流動＋非流動，兩格都空 ⇒ 視為該公司沒有這科目 ⇒ 缺值）：占 R4、年增減占 R4、季增減占 R4。
 存貨：年增率減 R 單季營收年增率、季增減占 R4、占 R4。應收（帳款＋關係人＋票據）：同三項前兩項。營業現金流近四季占 R4、減淨利占 R4。資本支出近四季占 R4、比前四季增減。
 結果：A ＝ 第 60～120 日漲跌（同前件）；B ＝ 第 60 日後公布的新月營收至少兩次再創高（公布 ≥2 次的筆）。B 另外把前件的營收四項（買進後創高次數、近 6 個月創高次數、超過前高幅度、年增率）一起列。
 同月 AUC、洗牌 5,000 次、本件全部項目的最大值檢定；最高與最低三分之一各自的比例。"""
from __future__ import annotations

import glob
import json
import os

import numpy as np
import pandas as pd

from .researchLongPool import load_filing, qkey
from .researchYLfeat import FD, OUT, mrank, strat

LAB = {"cl": "合約負債占營收", "cly": "合約負債年增減", "clq": "合約負債季增減", "ivg": "存貨增速減營收增速", "ivq": "存貨季增減", "iv": "存貨占營收", "arg": "應收增速減營收增速", "arq": "應收季增減", "ocf": "營業現金流占營收", "ocn": "現金流減淨利", "cx": "資本支出占營收", "cxd": "資本支出比前一年增減"}
REV = {"nhs": "買進後創高次數", "nh6": "近 6 個月創高次數", "over": "超過前高幅度", "yoy": "最新月營收年增率"}


def main():
    R = pd.read_csv(f"{OUT}/rows.csv.gz", dtype={"sid": str}); R = R[R.r2.notna()].reset_index(drop=True); R["d"] = pd.to_datetime(R.x60d); ids = set(R.sid); fd, _ = load_filing(FD)
    X = pd.concat([pd.read_csv(f, dtype={"stock_id": str}) for f in sorted(glob.glob(f"{FD}/meta/fs_xbrl/fs_xbrl_*.csv")) if int(f[-8:-4]) >= 2015]); X = X[X.stock_id.isin(ids)].copy(); X["_r"] = (X.report != "cr").astype(int); X = X.sort_values(["stock_id", "period", "_r"]).drop_duplicates(["stock_id", "period"]); X["q"] = [qkey(p[:4], p[5]) for p in X.period]
    X["CL"] = X[["contract_liabilities_current", "contract_liabilities_noncurrent"]].sum(axis=1, min_count=1); X["AR"] = X[["accounts_receivable", "accounts_receivable_related", "notes_receivable"]].sum(axis=1, min_count=1); W = {}
    for s, g in X.groupby("stock_id"):
        g = g.set_index("q").sort_index(); o = pd.DataFrame({"CL": g.CL, "IV": g.inventories, "AR": g.AR})
        for a, c in (("rv", "revenue_ytd"), ("ni", "net_income_ytd"), ("oc", "operating_cash_flow_ytd"), ("cx", "capex_ytd")): v = g[c].to_dict(); o[a] = [v[q] if q % 4 == 0 else v[q] - v.get(q - 1, np.nan) for q in g.index]
        o["_d"] = [pd.Timestamp(fd[(s, q)]).normalize() if (s, q) in fd else pd.NaT for q in g.index]; W[s] = o
    rows = []
    for r in R.itertuples():
        f = {}; o = W.get(r.sid)
        if o is not None:
            z = o[o._d < r.d]
            if len(z) and (r.d - z._d.iloc[-1]).days < 200:
                q = z.index[-1]; G = lambda k, c: float(o.at[k, c]) if k in o.index else np.nan; S4 = lambda k, c: sum(G(k - i, c) for i in range(4)); r4 = S4(q, "rv"); rg = G(q, "rv") / G(q - 4, "rv") - 1 if G(q - 4, "rv") > 0 else np.nan
                if r4 > 0:
                    gr = lambda c: G(q, c) / G(q - 4, c) - 1 if G(q - 4, c) > 0 else np.nan
                    f = {"cl": G(q, "CL") / r4, "cly": (G(q, "CL") - G(q - 4, "CL")) / r4, "clq": (G(q, "CL") - G(q - 1, "CL")) / r4, "ivg": gr("IV") - rg, "ivq": (G(q, "IV") - G(q - 1, "IV")) / r4, "iv": G(q, "IV") / r4, "arg": gr("AR") - rg, "arq": (G(q, "AR") - G(q - 1, "AR")) / r4, "ocf": S4(q, "oc") / r4, "ocn": (S4(q, "oc") - S4(q, "ni")) / r4, "cx": -S4(q, "cx") / r4, "cxd": -(S4(q, "cx") - S4(q - 4, "cx")) / r4}
        rows.append(f)
    F = pd.concat([R[["sid", "x60d", "r2", "fut_n", "fut_nh", *REV]], pd.DataFrame(rows, columns=list(LAB))], axis=1); F.to_csv(f"{OUT}/lead_rows.csv.gz", index=False); rng = np.random.default_rng(20261228); O = []
    for nm, sel, y0, C in (("A 後續上漲", np.ones(len(F), bool), F.r2 > 0, LAB), ("B 營收再創高≥2次", (F.fut_n >= 2).to_numpy(), F.fut_nh >= 2, {**LAB, **REV})):
        G = F[sel]; y = y0[sel].to_numpy(); mon = G.x60d.str[:7].to_numpy(); r2 = G.r2.to_numpy(); early = (G.x60d < "2022").to_numpy(); order = np.argsort(mon, kind="stable"); q = np.empty((5000, len(y)), bool); q[:, order] = y[np.argsort(rng.random((5000, len(y))) + pd.factorize(mon, sort=True)[0], axis=1)]; V = G[list(C)].replace([np.inf, -np.inf], np.nan); RM = np.column_stack([mrank(V[c].to_numpy(float), mon) for c in C]); ob = strat(RM, y[None], mon)[0]; pm = strat(RM, q, mon); mx = np.abs(pm - .5).max(1); half = [strat(np.column_stack([mrank(V[c].to_numpy(float)[h], mon[h]) for c in C]), y[h][None], mon[h])[0] for h in (early, ~early)]
        for j, c in enumerate(C):
            v = V[c].to_numpy(float); a, b = np.nanpercentile(v, [100 / 3, 200 / 3]); H, L = v >= b, v <= a
            if c in ("nhs", "nh6"): H, L = v == np.nanmax(v), v == np.nanmin(v)
            O.append([nm, C[c], int(np.isfinite(v).sum()), int(H.sum()), y[H].mean(), int(L.sum()), y[L].mean(), r2[H].mean(), r2[L].mean(), np.median(r2[H]), np.median(r2[L]), ob[j], float((np.abs(pm[:, j] - .5) >= abs(ob[j] - .5)).mean()), float((mx >= abs(ob[j] - .5)).mean()), half[0][j], half[1][j]])
        print(nm, "筆", len(y), "基準", round(y.mean(), 3))
    T = pd.DataFrame(O, columns=["結果", "項目", "有值", "高_筆", "高_比例", "低_筆", "低_比例", "高_平均報酬", "低_平均報酬", "高_中位", "低_中位", "同月AUC", "單項p", "最大值p", "2017-21", "2022-26"]); T.to_csv(f"{OUT}/lead_table.csv", index=False); pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30); pd.set_option("display.unicode.east_asian_width", True); print(T.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
