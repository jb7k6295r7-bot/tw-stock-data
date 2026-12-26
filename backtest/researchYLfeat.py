# -*- coding: utf-8 -*-
"""營量買進、抱滿 60 日、營收又創高的公司：第 60 日當下的狀態，後來 60 日上漲的跟下跌的差在哪（使用者 2026-12-26 直接問；⛔ 描述、不判、不計 N、不是新策略）。回測線。

    cd ~/tw-p17 && PYTHONPATH=~/tw-p17 ~/tw-p16/.venv/bin/python -m backtest.researchYLfeat --build | --analyze

═══ 讀法（⭐ 看任何結果前寫死）═══
 樣本：營量 v1 全部訊號，不管檔數上限；同一檔持有中（60 日內）又出訊號不重買。第 60 日營收又創 24 個月新高 ＝ researchYLext.flags 同一條。61～120 日有硬斷點的剔除並計數。
 後續 ＝ 第 60 日收盤到第 120 日收盤的還原報酬（價格用最新 main）；上漲 ＝ ＞0。另看大漲（≥ +20%）對大跌（≤ −10%）。
 狀態只用第 60 日收盤後查得到的：集保週資料 日期＜當日；財報用上傳時戳＜當日；內部人用 published＜當日；外資持股比日期＜當日；營收用同一條可用日。
 每項：上漲組與下跌組的中位數；最高三分之一與最低三分之一各自的上漲比例；AUC ＝ 隨便抽一檔上漲、一檔下跌，上漲那檔數值較高的機率（50% ＝ 沒差）。
 公司狀態用「同一個月內比」的 AUC（避免把大盤好壞算到公司頭上）；缺值給該月中間名次、另報缺幾筆。
 是不是碰巧：把同月內的後續報酬洗牌 5,000 次，看全部項目裡最大的差距碰巧會有多大（最大值檢定）。大盤狀態整月同值，不能同月洗，用月為單位重抽 95% 區間另列。
 「決定性」＝ 過最大值檢定，且 2017–2021 與 2022–2026 同方向，且高低三分之一上漲比例差 ≥ 20 點。
 合在一起：全部公司狀態排名後丟嶺迴歸式邏輯迴歸（懲罰 n/10 固定不調），只用測試年之前已經結束的筆訓練，2020 年起逐年測，報樣本外同月 AUC。"""
from __future__ import annotations

import argparse
import glob
import json
import os
from multiprocessing import Pool

import numpy as np
import pandas as pd

from . import data as D

HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "resultsYLfeat"); FD = os.path.expanduser("~/h2data/ylfeat/data"); POP = os.path.expanduser("~/runlogs/ylfeat_pop.pkl")
ELEC = ["半導體業", "電腦及週邊設備業", "光電業", "通信網路業", "電子零組件業", "電子通路業", "資訊服務業", "其他電子業"]
LAB = {"r60": "買進到第 60 日漲幅", "p5": "近 5 日漲幅", "p20": "近 20 日漲幅", "p60": "近 60 日漲幅", "p120": "近 120 日漲幅", "p250": "近 250 日漲幅", "dhi": "離一年最高收盤", "dlo": "離一年最低收盤", "ddb": "買進後最深回落", "hold_hi": "離買進後最高收盤", "b20": "離 20 日均線", "b60": "離 60 日均線", "b120": "離 120 日均線", "s60": "60 日均線 20 日斜率", "stack": "均線多頭排列", "vol": "近 60 日波動", "lu20": "近 20 日漲停次數", "ld20": "近 20 日跌停次數", "vr5": "5 日量÷60 日量", "vr20": "20 日量÷120 日量", "turn": "20 日平均週轉率", "amt": "20 日平均成交額", "px": "股價", "cap": "市值", "relvol": "買進訊號當時量能倍數",
       "yoy": "最新月營收年增率", "yoy3": "近 3 月營收年增率", "yoy12": "近 12 月營收年增率", "mom": "最新月營收月增率", "over": "超過前 24 月高點幅度", "nh6": "近 6 個月創高次數", "nhs": "買進後創高次數", "dyoy": "年增率比買進時增加", "rgrow": "營收比買進時成長", "rvol": "營收波動", "indnh": "同產業創高公司比例", "indyoy": "同產業年增率中位",
       "f5": "外資近 5 日買超占股本", "f20": "外資近 20 日買超占股本", "f60": "外資近 60 日買超占股本", "t20": "投信近 20 日買超占股本", "t60": "投信近 60 日買超占股本", "fpct": "外資持股比", "fpctd": "外資持股比 3 個月變化", "mbal": "融資餘額占股本", "mchg": "融資 20 日增減占股本", "muse": "融資使用率", "sr": "券資比", "big4": "400 張以上大戶持股比", "big10": "1000 張以上大戶持股比", "big4d": "400 張大戶 4 週變化", "big10d": "1000 張大戶 4 週變化", "ppl": "股東人數 4 週變化", "ppl12": "股東人數 12 週變化", "ins": "董監持股比", "pled": "董監質押比", "insd": "董監持股 3 個月變化",
       "per": "本益比", "pbr": "股價淨值比", "dy": "殖利率", "per_r": "本益比在自己一年內位置", "psr": "市值營收比", "gm": "毛利率", "gmd": "毛利率年變化", "gmq": "毛利率季變化", "om": "營業利益率", "omd": "營業利益率年變化", "eps": "近四季每股盈餘", "epsg": "單季獲利年變化占營收", "loss": "近四季虧損", "roe": "近四季股東權益報酬率", "debt": "負債比", "cur": "流動比", "nonop": "業外占稅前獲利",
       "att": "近 60 日列注意次數", "dis": "近 60 日曾處置", "elec": "電子股", "semi": "半導體", "tpex": "上櫃", "b60m": "大盤近 60 日漲幅", "bma": "大盤在 60 日均線上", "b120m": "大盤近 120 日漲幅"}
MKT = ["b60m", "bma", "b120m"]


def pit(g, d, col="_d"):
    return g[g[col] < d]


def one(args):
    sid, rows = args; D.DATA = FD; cal = D.load_calendar(); n = len(cal); mk = _W["mk"].get(sid, "twse"); st = D.load_stock(sid, mk, cal); df = st.df; c = df["close"].ffill(); C = c.to_numpy(float); op = df["open"].to_numpy(float); tr = df["traded"].to_numpy(bool); vol = pd.to_numeric(df["volume"], errors="coerce").fillna(0).to_numpy(float); amt = pd.to_numeric(df["amount"], errors="coerce").fillna(0).to_numpy(float)
    raw = pd.read_csv(f"{FD}/stocks/{sid}.csv", dtype=str).drop_duplicates("date").set_index("date"); raw.index = pd.to_datetime(raw.index); rc = pd.to_numeric(raw["close"], errors="coerce").reindex(cal).ffill().to_numpy(float); sh = pd.to_numeric(raw["shares"], errors="coerce").where(lambda x: x > 0).reindex(cal).ffill().to_numpy(float)
    rd = lambda k: (pd.read_csv(f"{FD}/{k}/{sid}.csv", dtype=str).drop_duplicates("date").set_index("date") if os.path.exists(f"{FD}/{k}/{sid}.csv") else None)
    def al(x, col, fill=None):
        if x is None or col not in x: return np.full(n, np.nan)
        s = pd.to_numeric(x[col], errors="coerce"); s.index = pd.to_datetime(s.index); s = s.reindex(cal); return (s.fillna(fill) if fill is not None else s.ffill(limit=5)).to_numpy(float)
    ins, mar, per = rd("stocks_inst"), rd("stocks_margin"), rd("stocks_per"); fo, tru = al(ins, "foreign", 0), al(ins, "trust", 0); mb, ml, sb = al(mar, "m_balance"), al(mar, "m_limit"), al(mar, "s_balance"); pe, pb, dy = al(per, "per"), al(per, "pbr"), al(per, "yield_pct")
    bad = [b["pos"] for b in D.breakpoints(df, st.event_dates) if D.applies(b)]; ret = np.r_[np.nan, C[1:] / C[:-1] - 1]; tix = np.flatnonzero(tr); rv = _W["rev"].get(sid); td = _W["td"].get(sid); fh = _W["fh"].get(sid); ih = _W["ih"].get(sid); fs = _W["fs"].get(sid); at, di = _W["att"].get(sid, []), _W["dis"].get(sid, []); out = []
    for r in rows:
        x, e = int(cal.get_loc(r["x60d"])), int(cal.get_loc(r["ed"])); d = cal[x]; f = {"sid": sid, "ed": r["ed"], "x60d": d}; i0 = int(np.searchsorted(tix, e)) + 119; y = int(tix[i0]) if i0 < len(tix) else n   # 第 120 根＝實際有成交的根，跟引擎同
        if y >= n: f["skip"] = "還沒滿 120 日"; out.append(f); continue
        if any(x < b <= y for b in bad) or (tix[1:][(np.diff(tix) > 5) & (tix[1:] > x) & (tix[1:] <= y)]).size: f["skip"] = "61～120 日硬斷點"; out.append(f); continue
        f["r2"] = C[y] / C[x] - 1; f["r2_old"] = r["r2"] if r["tag"] == "續抱" else np.nan; f["maxup"] = np.nanmax(C[x:y + 1]) / C[x] - 1; f["maxdn"] = np.nanmin(C[x:y + 1]) / C[x] - 1
        f["r60"] = C[x] / op[e] - 1; fut = [i for i, s in _W["av"].items() if x < s <= y and i < len(rv)]; f["fut_n"] = len(fut); f["fut_nh"] = sum(bool(i >= 24 and rv[i] >= np.nanmax(rv[i - 24:i])) for i in fut); f["fut_mkt"] = _W["mc"][y] / _W["mc"][x] - 1
        for k in (5, 20, 60, 120, 250): f[f"p{k}"] = C[x] / C[x - k] - 1 if x >= k else np.nan
        w = C[max(0, x - 249):x + 1]; f["dhi"], f["dlo"] = C[x] / np.nanmax(w) - 1, C[x] / np.nanmin(w) - 1; h = C[e:x + 1]; f["ddb"] = (h / np.maximum.accumulate(h) - 1).min(); f["hold_hi"] = C[x] / h.max() - 1
        m = {k: C[x - k + 1:x + 1].mean() for k in (20, 60, 120)}; m60p = C[x - 79:x - 19].mean()
        f.update(b20=C[x] / m[20] - 1, b60=C[x] / m[60] - 1, b120=C[x] / m[120] - 1, s60=m[60] / m60p - 1, stack=float(C[x] > m[20] > m[60] > m[120]), vol=np.nanstd(ret[x - 59:x + 1]) * 245 ** .5, lu20=float((ret[x - 19:x + 1] > .095).sum()), ld20=float((ret[x - 19:x + 1] < -.095).sum()))
        A = lambda k: amt[x - k + 1:x + 1].mean(); f.update(vr5=A(5) / A(60), vr20=A(20) / A(120), amt=A(20), px=rc[x], relvol=r["relvol"]); S = sh[x]; f["turn"] = vol[x - 19:x + 1].mean() / S; f["cap"] = S * rc[x]
        for k in (5, 20, 60): f[f"f{k}"] = fo[x - k + 1:x + 1].sum() / S if ins is not None else np.nan
        for k in (20, 60): f[f"t{k}"] = tru[x - k + 1:x + 1].sum() / S if ins is not None else np.nan
        f.update(mbal=mb[x] * 1000 / S, mchg=(mb[x] - mb[x - 20]) * 1000 / S, muse=mb[x] / ml[x] if ml[x] > 0 else np.nan, sr=sb[x] / mb[x] if mb[x] > 0 else np.nan, per=pe[x] if pe[x] > 0 else np.nan, pbr=pb[x], dy=dy[x]); q = pe[max(0, x - 249):x + 1]; q = q[q > 0]; f["per_r"] = float((q < pe[x]).mean()) if pe[x] > 0 and len(q) > 100 else np.nan
        # 營收（期別沿用次數表那支）
        P = _W["per"]; k = P.index(r["period"]); ke = max(i for i, s in _W["av"].items() if s < r["entry_pos"]); g = lambda i, z=0: rv[i - z]; Y = lambda i: rv[i] / rv[i - 12] - 1 if i >= 12 and rv[i - 12] > 0 else np.nan
        nh = lambda i: i >= 24 and rv[i] >= np.nanmax(rv[i - 24:i]); s3, l3 = rv[k - 2:k + 1].sum(), rv[k - 14:k - 11].sum(); s12, l12 = rv[k - 11:k + 1].sum(), rv[k - 23:k - 11].sum()
        f.update(yoy=Y(k), yoy3=s3 / l3 - 1, yoy12=s12 / l12 - 1, mom=rv[k] / rv[k - 1] - 1, over=rv[k] / np.nanmax(rv[k - 24:k]) - 1, nh6=float(sum(nh(i) for i in range(k - 5, k + 1))), nhs=float(sum(nh(i) for i in range(ke + 1, k + 1))), dyoy=Y(k) - Y(ke), rgrow=rv[k] / rv[ke] - 1, rvol=np.nanstd(np.diff(np.log(np.maximum(rv[k - 12:k + 1], 1)))), psr=f["cap"] / (s12 * 1000))
        ind = _W["ind"].get(sid, ""); f["indnh"], f["indyoy"] = _W["indnh"].get((ind, k), np.nan), _W["indyoy"].get((ind, k), np.nan); f["elec"], f["semi"], f["tpex"], f["ind"] = float(ind in ELEC), float(ind == "半導體業"), float(mk == "tpex"), ind
        if td is not None:
            z = td[td["date"] < d]
            if len(z) > 13 and (d - z["date"].iloc[-1]).days <= 15:
                a = z.iloc[-1]; b4, b12 = z.iloc[-5], z.iloc[-13]; f.update(big4=a.b4, big10=a.b10, big4d=a.b4 - b4.b4, big10d=a.b10 - b4.b10, ppl=a.ppl / b4.ppl - 1, ppl12=a.ppl / b12.ppl - 1)
        if fh is not None:
            z = fh[(fh["_d"] < d) & (fh["_d"] >= d - pd.Timedelta(days=150))]
            if len(z): f["fpct"] = z["foreign_pct"].iloc[-1]; f["fpctd"] = z["foreign_pct"].iloc[-1] - z["foreign_pct"].iloc[-4] if len(z) >= 4 else np.nan
        if ih is not None:
            z = pit(ih, d)
            if len(z) > 3: a, b = z.iloc[-1], z.iloc[-4]; f.update(ins=a.ds_shares / S, pled=a.ds_pledged_pct, insd=(a.ds_shares - b.ds_shares) / S)
        if fs is not None:
            z = fs[fs["_d"] < d]
            if len(z) and (d - z["_d"].iloc[-1]).days < 200:
                a = z.iloc[-1]; F = {i: v for i, v in zip(fs.index, fs.to_dict("records"))}; q = a.name; b, p = F.get(q - 4, {}), F.get(q - 1, {}); gg = lambda u, v: u.get(v, np.nan); T4 = [F.get(q - i, {}) for i in range(4)]; ni4 = sum(gg(u, "ni") for u in T4); ep4 = sum(gg(u, "eps") for u in T4)
                f.update(gm=a.gp / a.rv, gmd=a.gp / a.rv - gg(b, "gp") / gg(b, "rv"), gmq=a.gp / a.rv - gg(p, "gp") / gg(p, "rv"), om=a.oi / a.rv, omd=a.oi / a.rv - gg(b, "oi") / gg(b, "rv"), eps=ep4, epsg=(a.ni - gg(b, "ni")) / a.rv, loss=float(ep4 < 0) if np.isfinite(ep4) else np.nan, roe=ni4 / a["eq"], debt=a.li / a.ta, cur=a.ca / a.cl, nonop=a.no / a.pt if a.pt > 0 else np.nan)
        lo = cal[x - 59]; f["att"] = float(sum(lo <= u <= d for u in at)); f["dis"] = float(any(s <= d and t >= lo for s, t in di)); f.update(b60m=r["b60"], bma=float(r["bma"]), b120m=r["b120_"]); out.append(f)
    return out


_W: dict = {}


def build():
    T = pd.read_pickle(POP); T = T[T.keep & T.tag.str.contains("創高") & (T.tag != "沒創高") | T.keep & T.tag.str.startswith("續抱")]; T = T.drop_duplicates(["sid", "entry_pos"]); ids = set(T.sid); D.DATA = FD
    from . import research34 as R34
    old = D.DATA; rev, _, ind = R34.load_revenue(); cal = D.load_calendar(); per = list(rev.index); d10, d15 = R34.rebalance_dates(per, cal, 10), R34.rebalance_dates(per, cal, 15); av = {k: (d15 if p >= "2026-01" else d10)[p][0] for k, p in enumerate(per) if p in (d15 if p >= "2026-01" else d10)}
    V = rev.to_numpy(float); hi = np.full(V.shape, np.nan); yy = np.full(V.shape, np.nan)
    for k in range(24, len(per)):
        w = V[k - 24:k]; ok = np.isfinite(w).all(0) & np.isfinite(V[k]); hi[k, ok] = V[k, ok] >= w[:, ok].max(0); b = V[k - 12]; o2 = np.isfinite(V[k]) & (b > 0); yy[k, o2] = V[k, o2] / b[o2] - 1
    ig = np.array([ind.get(s, "") for s in rev.columns]); nhI, yyI = {}, {}
    for g in set(ig[[s in ids for s in rev.columns]]):
        m = ig == g
        for k in range(24, len(per)): nhI[(g, k)] = float(np.nanmean(hi[k, m])) if np.isfinite(hi[k, m]).any() else np.nan; yyI[(g, k)] = float(np.nanmedian(yy[k, m])) if np.isfinite(yy[k, m]).any() else np.nan
    td = []
    for f in sorted(glob.glob(f"{FD}/tdcc_hist/*.parquet")):
        x = pd.read_parquet(f, columns=["date", "stock_id", "level", "people", "pct"], filters=[("stock_id", "in", sorted(ids)), ("level", "in", [12, 13, 14, 15, 17])]); x["date"] = pd.to_datetime(x["date"]); x["pct"] = x["pct"].astype(float); g = x.groupby(["stock_id", "date"]); td.append(pd.DataFrame({"b4": x[x.level.between(12, 15)].groupby(["stock_id", "date"]).pct.sum(), "b10": x[x.level == 15].groupby(["stock_id", "date"]).pct.sum(), "ppl": x[x.level == 17].groupby(["stock_id", "date"]).people.sum()}))
    td = pd.concat(td).reset_index(); td = td[td.ppl > 0]
    fh = pd.concat([pd.read_csv(f, dtype={"stock_id": str}, usecols=["date", "stock_id", "foreign_pct"]) for f in sorted(glob.glob(f"{FD}/meta/foreign_holding/*.csv"))]); fh = fh[fh.stock_id.isin(ids)]; fh["_d"] = pd.to_datetime(fh["date"])
    ih = pd.concat([pd.read_csv(f, dtype={"stock_id": str}, usecols=["data_ym", "published", "stock_id", "ds_shares", "ds_pledged_pct"]) for f in sorted(glob.glob(f"{FD}/meta/insider_holding/irb130_*.csv"))]); ih = ih[ih.stock_id.isin(ids)]; ih["_d"] = pd.to_datetime(ih["published"], errors="coerce")
    for c in ("ds_shares", "ds_pledged_pct"): ih[c] = pd.to_numeric(ih[c], errors="coerce")
    from .researchLongPool import load_filing, qkey
    fd, _ = load_filing(FD); X = []
    for f in sorted(glob.glob(f"{FD}/mops/fs_hist/*_ci_*.csv")):
        p = os.path.basename(f)[:6]; q = qkey(p[:4], p[5]); a = pd.read_csv(f, dtype={"stock_id": str}); b = pd.read_csv(f.replace("fs_hist", "bs_hist"), dtype={"stock_id": str}); a, b = a[a.stock_id.isin(ids)], b[b.stock_id.isin(ids)]; num = lambda t, *c: pd.to_numeric(t[next(k for k in c if k in t)], errors="coerce")
        a = pd.DataFrame({"sid": a.stock_id, "rv": num(a, "營業收入"), "gp": num(a, "營業毛利（毛損）淨額", "營業毛利（毛損）"), "oi": num(a, "營業利益（損失）"), "no": num(a, "營業外收入及支出"), "pt": num(a, "稅前淨利（淨損）"), "ni": num(a, "淨利（淨損）歸屬於母公司業主"), "eps": num(a, "基本每股盈餘（元）")}); b = pd.DataFrame({"sid": b.stock_id, "ca": num(b, "流動資產"), "cl": num(b, "流動負債"), "ta": num(b, "資產總計", "資產總額"), "li": num(b, "負債總計", "負債總額"), "eq": num(b, "歸屬於母公司業主之權益合計", "權益總計", "權益總額")}); z = a.merge(b, on="sid", how="left"); z["q"] = q; X.append(z)
    X = pd.concat(X).drop_duplicates(["sid", "q"], keep="last").set_index(["sid", "q"]).sort_index(); FS = {}
    for s, g in X.groupby(level=0):
        g = g.droplevel(0).copy()
        for c in ("rv", "gp", "oi", "no", "pt", "ni", "eps"):
            v = g[c].to_dict(); g[c] = [v[q] if q % 4 == 0 else v[q] - v.get(q - 1, np.nan) for q in g.index]
        g["rv"] = g["rv"].where(g["rv"] > 0)
        g["_d"] = [fd.get((s, q), pd.NaT) for q in g.index]; g["_d"] = pd.to_datetime(g["_d"]).dt.normalize(); FS[s] = g
    att = pd.read_csv(f"{FD}/meta/attention.csv", dtype=str); att = att[att.stock_id.isin(ids)]; dis = pd.read_csv(f"{FD}/meta/disposal.csv", dtype=str); dis = dis[dis.stock_id.isin(ids)]; uni = pd.read_csv(f"{FD}/meta/stocks.csv", dtype=str).set_index("stock_id")["market"]
    by = lambda t, k="stock_id": {s: g.sort_values("_d" if "_d" in g else "date") for s, g in t.groupby(k)}
    mc = D.load_stock("0050", "twse", cal).df["close"].ffill().to_numpy(float); _W.update(mc=mc, mk=uni.to_dict(), rev={s: rev[s].to_numpy(float) for s in ids}, per=per, av=av, ind=ind.to_dict(), indnh=nhI, indyoy=yyI, td=by(td), fh=by(fh), ih=by(ih), fs=FS, att={s: sorted(set(pd.to_datetime(g.date))) for s, g in att.groupby("stock_id")}, dis={s: list(zip(pd.to_datetime(g.start_date), pd.to_datetime(g.end_date))) for s, g in dis.groupby("stock_id")})
    J = [(s, g.to_dict("records")) for s, g in T.groupby("sid")]
    with Pool(3) as p: R = pd.DataFrame([u for v in p.map(one, J, chunksize=8) for u in v])
    os.makedirs(OUT, exist_ok=True); R.to_csv(f"{OUT}/rows.csv.gz", index=False); print("筆", len(R), "剔除", R.get("skip", pd.Series(dtype=str)).value_counts().to_dict()); a = R.r2_old.notna(); print("跟舊快照比 後續報酬最大差", (R.r2 - R.r2_old)[a].abs().max(), "≥1e-4 筆數", ((R.r2 - R.r2_old)[a].abs() > 1e-4).sum(), "/", a.sum()); print("缺值比例>10%", {LAB[k]: round(float(R[k].isna().mean()), 2) for k in LAB if R[k].isna().mean() > .1})


def auc(v, y):
    k = np.isfinite(v); v, y = v[k], y[k]; a, b = y.sum(), (~y).sum(); return (pd.Series(v).rank().to_numpy()[y].sum() - a * (a + 1) / 2) / (a * b) if a and b else np.nan


def mrank(v, mon):
    """同月內名次置中（缺值 ⇒ 0 ＝ 該月中間）。"""
    s = pd.Series(v); g = s.groupby(mon); return (g.rank() - (g.transform("count") + 1) / 2).fillna(0).to_numpy()


def strat(RM, Y, mon):
    """同月配對 AUC；RM (n,F)、Y (B,n)。"""
    c = pd.Series(1, index=range(len(mon))).groupby(mon).transform("size").to_numpy(); up = pd.DataFrame(Y.T.astype(float)).groupby(mon).sum().to_numpy(); sz = pd.Series(mon).value_counts().sort_index().to_numpy()[:, None]; den = (up * (sz - up)).sum(0); return .5 + (Y.astype(float) @ RM) / den[:, None]


def analyze():
    R = pd.read_csv(f"{OUT}/rows.csv.gz", dtype={"sid": str}); R = R[R.r2.notna()].reset_index(drop=True); mon = R.x60d.str[:7].to_numpy(); y = (R.r2 > 0).to_numpy(); yr = R.x60d.str[:4].astype(int).to_numpy(); rng = np.random.default_rng(20261226); FE = [k for k in LAB if k not in MKT]; X = R[list(LAB)].to_numpy(float); RM = np.column_stack([mrank(R[k].to_numpy(float), mon) for k in FE]); obs = strat(RM, y[None], mon)[0]
    B = 5000; r = R.r2.to_numpy(); order = np.argsort(mon, kind="stable"); YP = np.empty((B, len(y)), bool); st = np.unique(mon[order], return_index=True)[1]
    key = rng.random((B, len(y))) + pd.factorize(mon, sort=True)[0]; YP = np.empty((B, len(y)), bool); YP[:, order] = y[np.argsort(key, axis=1)]; PM = strat(RM, YP, mon); mx = np.abs(PM - .5).max(1)
    uq = np.unique(mon); ix = {m: np.flatnonzero(mon == m) for m in uq}; L = []; e1, e2 = yr <= 2021, yr >= 2022
    big = np.where(r >= .2, 1, np.where(r <= -.1, 0, -1)); bk = big >= 0
    for j, k in enumerate(LAB):
        v = X[:, j]; f = np.isfinite(v); lo, hi = np.nanpercentile(v, [100 / 3, 200 / 3]); H, Lw = f & (v >= hi) if len(np.unique(v[f])) > 5 else f & (v > np.nanmin(v)), f & (v <= lo) if len(np.unique(v[f])) > 5 else f & (v == np.nanmin(v)); d = {"項目": LAB[k], "k": k, "有值": int(f.sum()), "上漲組中位": np.nanmedian(v[y]), "下跌組中位": np.nanmedian(v[~y]), "高組筆": int(H.sum()), "高組上漲比": y[H].mean(), "低組筆": int(Lw.sum()), "低組上漲比": y[Lw].mean(), "高組平均": r[H].mean(), "低組平均": r[Lw].mean(), "AUC": auc(v, y), "大漲對大跌AUC": auc(v[bk], big[bk] == 1), "AUC 2017-21": auc(v[e1], y[e1]), "AUC 2022-26": auc(v[e2], y[e2])}
        if k in FE: i = FE.index(k); s1, s2 = strat(mrank(v[e1], mon[e1])[:, None], y[e1][None], mon[e1])[0, 0], strat(mrank(v[e2], mon[e2])[:, None], y[e2][None], mon[e2])[0, 0]; d.update({"同月AUC": obs[i], "單項p": float((np.abs(PM[:, i] - .5) >= abs(obs[i] - .5)).mean()), "最大值p": float((mx >= abs(obs[i] - .5)).mean()), "同月 2017-21": s1, "同月 2022-26": s2})
        bs = [];
        for _ in range(300): t = np.concatenate([ix[m] for m in rng.choice(uq, len(uq))]); bs.append(auc(v[t], y[t]))
        d["月重抽低"], d["月重抽高"] = np.nanpercentile(bs, [2.5, 97.5]); L.append(d)
    T = pd.DataFrame(L); T["高低差"] = T["高組上漲比"] - T["低組上漲比"]; T["決定性"] = (T["最大值p"] < .05) & ((T["同月 2017-21"] - .5) * (T["同月 2022-26"] - .5) > 0) & (T["高低差"].abs() >= .2); T.to_csv(f"{OUT}/table.csv", index=False)
    # 合在一起，樣本外
    Z = np.column_stack([(pd.Series(R[k]).rank(pct=True) - .5).fillna(0) for k in FE]); xe = pd.to_datetime(R.x60d) + pd.Timedelta(days=92); sc = np.full(len(y), np.nan)
    for Yr in range(2020, 2027):
        tr, te = (xe < pd.Timestamp(f"{Yr}-01-01")).to_numpy(), yr == Yr; A = np.c_[np.ones(tr.sum()), Z[tr]]; w = np.zeros(A.shape[1]); lam = np.r_[1e-6, np.full(Z.shape[1], tr.sum() / 10)]
        for _ in range(50): p = 1 / (1 + np.exp(-A @ w)); w = w - np.linalg.solve(A.T @ (A * (p * (1 - p))[:, None]) + np.diag(lam), A.T @ (p - y[tr]) + lam * w)
        sc[te] = Z[te] @ w[1:]
    t = np.isfinite(sc); so = strat(mrank(sc[t], mon[t])[:, None], y[t][None], mon[t])[0, 0]; bo = []; ut = np.unique(mon[t])
    kt = rng.random((2000, t.sum())); yt, mt = y[t], mon[t]; ot = np.argsort(mt, kind="stable"); q = np.empty((2000, t.sum()), bool); q[:, ot] = yt[np.argsort(kt + pd.factorize(mt, sort=True)[0], axis=1)]; pn = strat(mrank(sc[t], mt)[:, None], q, mt)[:, 0]; third = pd.Series(sc[t]).groupby(mt).rank(pct=True).to_numpy()
    J = {"筆": len(y), "檔": int(R.sid.nunique()), "月": len(uq), "上漲": int(y.sum()), "平均": float(r.mean()), "中位": float(np.median(r)), "大漲≥20%": int((r >= .2).sum()), "大跌≤-10%": int((r <= -.1).sum()), "碰巧最大差距 中位/95%": [float(np.percentile(mx, 50)), float(np.percentile(mx, 95))], "單項p<5% 項數": int((T["單項p"] < .05).sum()), "公司狀態項數": len(FE), "同月差距最大": float(np.abs(obs - .5).max()), "決定性": T.loc[T["決定性"], "項目"].tolist(), "合併樣本外": {"筆": int(t.sum()), "同月AUC": float(so), "洗牌95%": [float(np.percentile(pn, 2.5)), float(np.percentile(pn, 97.5))], "混合AUC": auc(sc[t], yt), "前半上漲比": float(yt[third > .5].mean()), "後半上漲比": float(yt[third <= .5].mean())},
         "逐年": {int(a): [int((yr == a).sum()), float(y[yr == a].mean()), float(r[yr == a].mean())] for a in np.unique(yr)}}
    bm = mon[bk]; by = big[bk] == 1; BR = np.column_stack([mrank(R[k].to_numpy(float)[bk], bm) for k in FE]); bo = strat(BR, by[None], bm)[0]; ob = np.argsort(bm, kind="stable"); q = np.empty((B, len(by)), bool); q[:, ob] = by[np.argsort(rng.random((B, len(by))) + pd.factorize(bm, sort=True)[0], axis=1)]; bx = np.abs(strat(BR, q, bm) - .5).max(1); top = np.argsort(-np.abs(bo - .5))[:5]
    J["大漲對大跌 同月"] = {"前五": [[LAB[FE[i]], round(float(bo[i]), 3), float((bx >= abs(bo[i] - .5)).mean())] for i in top], "碰巧最大 中位/95%": [float(np.percentile(bx, 50)), float(np.percentile(bx, 95))]}
    fr = R[R.fut_n >= 2]; J["第60日之後"] = {"再創高次數 上漲/下跌 平均": [float(fr.fut_nh[fr.r2 > 0].mean()), float(fr.fut_nh[fr.r2 <= 0].mean())], "依之後創高次數": {int(a): [len(g), float((g.r2 > 0).mean()), float(g.r2.mean()), float(g.r2.median())] for a, g in fr.groupby("fut_nh")}, "同期 0050 上漲/下跌": [float(R.fut_mkt[y].mean()), float(R.fut_mkt[~y].mean())], "0050 漲時 上漲比": [int((R.fut_mkt > 0).sum()), float(y[R.fut_mkt > 0].mean())], "0050 跌時 上漲比": [int((R.fut_mkt <= 0).sum()), float(y[R.fut_mkt <= 0].mean())]}
    J["買進後創高次數"] = {int(a): [len(g), float((g.r2 > 0).mean()), float(g.r2.mean())] for a, g in R.groupby("nhs")}
    json.dump(J, open(f"{OUT}/summary.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1); print(json.dumps(J, ensure_ascii=False)); pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30); pd.set_option("display.unicode.east_asian_width", True)
    c = ["項目", "有值", "上漲組中位", "下跌組中位", "高組上漲比", "低組上漲比", "高低差", "高組平均", "低組平均", "同月AUC", "單項p", "最大值p", "同月 2017-21", "同月 2022-26", "大漲對大跌AUC"]; T["_"] = (T["同月AUC"] - .5).abs(); print(T.sort_values("_", ascending=False).head(14)[c].round(3).to_string(index=False)); print(T[T.k.isin(MKT)][["項目", "AUC", "月重抽低", "月重抽高", "AUC 2017-21", "AUC 2022-26"]].round(3).to_string(index=False))


if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("--build", action="store_true"); a.add_argument("--analyze", action="store_true"); a = a.parse_args()
    if a.build: build()
    if a.analyze: analyze()
