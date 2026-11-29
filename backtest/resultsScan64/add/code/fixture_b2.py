# -*- coding: utf-8 -*-
"""單因子第二批 fixture：直接讀原始 CSV 手算，對照 factors_b2.py 的值（⛔ 不碰報酬）。
  S51／S89：2330（上市）、5347（上櫃）；1 季（2023Q2）＋前後月底，驗單季化（_ytd 減前季、Q1 不減）、四季合計、可用日（t57sb01 上傳時戳）。
  S31：同兩檔 2023-08-31。
輸出 $SCAN_BASE/fixture_b2.csv。"""
import os, glob
import numpy as np, pandas as pd
import snap

FD = snap.SNAP; BASE = snap.BASE; FAC = os.path.join(BASE, "factors")
PX = os.path.expanduser("~/scanadd_data/data/stocks")     # 價量快照（面板同源 dcefaa4ef3）
SIDS = ["2330", "5347"]
fac = {c: pd.read_parquet(os.path.join(FAC, f"{c}.parquet")) for c in ("S31", "S51", "S89", "aux_b2_kq")}

X = pd.concat([pd.read_csv(f, dtype={"stock_id": str}) for f in glob.glob(os.path.join(FD, "meta", "fs_xbrl", "fs_xbrl_202[23].csv"))])
X = X[X.stock_id.isin(SIDS)]
X["_r"] = (X.report != "cr").astype(int); X = X.sort_values(["stock_id", "period", "_r"]).drop_duplicates(["stock_id", "period"])
fdt = pd.read_csv(os.path.join(FD, "meta", "filing_dates.csv"), dtype=str)
fdt = fdt[fdt.stock_id.isin(SIDS) & fdt.year.isin(["2022", "2023"])]


def ytd(s, per, col):
    r = X[(X.stock_id == s) & (X.period == per)]
    return float(r[col].iloc[0]) if len(r) and pd.notna(r[col].iloc[0]) else np.nan


def ttm_end(s, y, q, col):
    """近四季單季合計（手算）：結尾 y年q季；單季＝ytd − 前季 ytd（Q1 本身）。"""
    tot = 0.0; parts = []
    for k in range(4):
        yy, qq = (y, q - k) if q - k >= 1 else (y - 1, q - k + 4)
        cur = ytd(s, f"{yy}Q{qq}", col)
        single = cur if qq == 1 else cur - ytd(s, f"{yy}Q{qq - 1}", col)
        parts.append(f"{yy}Q{qq}={single:.0f}"); tot += single
    return tot, parts


def upload(s, y, q):
    r = fdt[(fdt.stock_id == s) & (fdt.year == str(y)) & (fdt.season == str(q))].copy()
    r["d"] = pd.to_datetime(r.uploaded_at, errors="coerce")
    a = r[r.doc_code == "AI1"]
    return (a.d.min(), "AI1") if len(a) else (r.d.min(), "最早文件")


def px(s, d):
    p = pd.read_csv(os.path.join(PX, f"{s}.csv"), dtype={"date": str}, usecols=["date", "close", "shares"])
    r = p[p.date == d]
    return float(r.close.iloc[0]), float(r.shares.iloc[0])


rows = []
for s in SIDS:
    for me, (y, q) in (("2023-05-31", (2023, 1)), ("2023-07-31", (2023, 1)), ("2023-08-31", (2023, 2))):
        # 可用季手算：該月底隔天 00:00 前已上傳的最新季
        cut = pd.Timestamp(me) + pd.Timedelta(days=1)
        cands = []
        for yy, qq in ((2022, 3), (2022, 4), (2023, 1), (2023, 2), (2023, 3)):
            u, src = upload(s, yy, qq)
            if pd.notna(u) and u < cut:
                cands.append((yy, qq, u, src))
        yy, qq, u, src = cands[-1]
        fcf, p1 = ttm_end(s, yy, qq, "operating_cash_flow_ytd")
        cx, p2 = ttm_end(s, yy, qq, "capex_ytd")
        c, sh = px(s, me)
        hand51 = (fcf + cx) / (c * sh)
        hand89 = -cx / ytd(s, f"{yy}Q{qq}", "total_assets")
        f51 = float(fac["S51"].loc[me, s]); f89 = float(fac["S89"].loc[me, s]); kq = int(fac["aux_b2_kq"].loc[me, s])
        u_next, src_next = upload(s, 2023, 2)
        rows.append(dict(檢查="S51/S89", stock_id=s, 月底=me, 手算可用季=f"{yy}Q{qq}", 上傳時戳=str(u), 來源=src,
                         程式可用季=f"{kq // 4}Q{kq % 4 + 1}", 備註_2023Q2上傳=str(u_next),
                         單季OCF=";".join(p1), 單季capex=";".join(p2), 收盤=c, 股數=sh,
                         手算S51=hand51, 程式S51=f51, S51相對差=abs(f51 / hand51 - 1), 手算S89=hand89, 程式S89=f89, S89相對差=abs(f89 / hand89 - 1)))
    d = "2023-08-31"
    p = None
    for sub in ("sbl", "otcsbl"):
        x = pd.read_csv(os.path.join(FD, "universe", sub, f"{d}.csv"), dtype={"stock_id": str})
        if (x.stock_id == s).any():
            p = (sub, float(x.loc[x.stock_id == s, "sbl_balance"].iloc[0]))
    c, sh = px(s, d)
    f31 = float(fac["S31"].loc[d, s])
    rows.append(dict(檢查="S31", stock_id=s, 月底=d, 來源=p[0], sbl_balance=p[1], 股數=sh, 手算S31=p[1] / sh, 程式S31=f31, S31相對差=abs(f31 / (p[1] / sh) - 1)))
out = pd.DataFrame(rows)
out.to_csv(os.path.join(BASE, "fixture_b2.csv"), index=False, encoding="utf-8-sig")
pd.set_option("display.width", 250)
print(out.T.to_string())
rel = out[[c for c in out.columns if c.endswith("相對差")]].to_numpy(float)
ok = np.nanmax(rel) < 1e-6 and (out.dropna(subset=["手算可用季"]).手算可用季 == out.dropna(subset=["手算可用季"]).程式可用季).all()
print("fixture 全部相符：", ok, "最大相對差", np.nanmax(rel))
