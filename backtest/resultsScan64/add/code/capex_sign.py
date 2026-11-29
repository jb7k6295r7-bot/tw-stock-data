# -*- coding: utf-8 -*-
"""裁定 seq535 §四：capex 正負號先驗。數 fs_xbrl capex_ytd 正、負、0、空白各幾筆（全期、按年）。⛔ 不碰任何報酬。
三種範圍：
  all   ＝fs_xbrl 全部列（同季合併優先去重後；含未上市櫃公開發行公司）
  panel ＝本研究面板的 4 碼普通股（~/scanadd/cache/universe_meta.csv，上市＋上櫃）
另附 panel 的「單季化後」capex（Q2～Q4 減前季；Q1 本身）正負，只描述。輸出 $SCAN_BASE/capex_sign.csv。"""
import os, glob
import numpy as np, pandas as pd
import snap

FD = snap.SNAP
L = [pd.read_csv(f, dtype={"stock_id": str}, usecols=["period", "stock_id", "report", "capex_ytd"]) for f in sorted(glob.glob(os.path.join(FD, "meta", "fs_xbrl", "fs_xbrl_*.csv")))]
X = pd.concat(L); X["_r"] = (X["report"] != "cr").astype(int)
X = X.sort_values(["stock_id", "period", "_r"]).drop_duplicates(["stock_id", "period"], keep="first")
X["capex"] = pd.to_numeric(X["capex_ytd"], errors="coerce")
X["year"] = X["period"].str[:4]
meta = pd.read_csv(os.path.join(snap.BASE, "cache", "universe_meta.csv"), dtype=str)
panel = set(meta.loc[meta.stock_id.str.fullmatch(r"\d{4}"), "stock_id"])

# 單季化（panel）：同檔同年 Q2～Q4 減前季累計
P = X[X.stock_id.isin(panel)].copy()
P["y"] = P.period.str[:4].astype(int); P["q"] = P.period.str[-1].astype(int)
P = P.sort_values(["stock_id", "y", "q"])
prev = P.groupby(["stock_id", "y"])["capex"].shift(1)
prevq = P.groupby(["stock_id", "y"])["q"].shift(1)
P["cq"] = np.where(P.q == 1, P.capex, np.where(prevq == P.q - 1, P.capex - prev, np.nan))


def cnt(s, scope, yr, kind):
    n = len(s); v = s.dropna()
    return dict(範圍=scope, 年=yr, 口徑=kind, 列數=n, 有值=len(v), 負=int((v < 0).sum()), 零=int((v == 0).sum()), 正=int((v > 0).sum()), 空白=int(s.isna().sum()),
                負比例=round((v < 0).mean(), 4) if len(v) else np.nan, 零比例=round((v == 0).mean(), 4) if len(v) else np.nan,
                正比例=round((v > 0).mean(), 4) if len(v) else np.nan)


rows = []
for scope, df in (("all", X), ("panel", X[X.stock_id.isin(panel)])):
    rows.append(cnt(df.capex, scope, "全期", "capex_ytd"))
    for y, g in df.groupby("year"):
        rows.append(cnt(g.capex, scope, y, "capex_ytd"))
rows.append(cnt(P.cq, "panel", "全期", "單季化"))
for y, g in P.groupby("y"):
    rows.append(cnt(g.cq, "panel", str(y), "單季化"))
out = pd.DataFrame(rows)
out.to_csv(os.path.join(snap.BASE, "capex_sign.csv"), index=False, encoding="utf-8-sig")
print(out.to_string())
# 正值樣本（panel capex_ytd > 0）：列出前 15 筆供人工看
pos = X[X.stock_id.isin(panel) & (X.capex > 0)][["stock_id", "period", "report", "capex_ytd"]]
print("panel capex_ytd>0 筆數", len(pos)); print(pos.head(15).to_string())
pos.to_csv(os.path.join(snap.BASE, "capex_sign_positive_rows.csv"), index=False)
