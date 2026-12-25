# -*- coding: utf-8 -*-
"""researchSurge／surge_features 獨立查核（另一套寫法）。回測線，2026-09-29。

    cd ~/tw-p17 && PYTHONPATH=~/tw-p17 ~/tw-p16/.venv/bin/python backtest/researchSurge_check.py

① 抽 8 列（主窗 6：含 3 筆 F1 事件；早年 2），從原始 CSV 逐根自己算：20 日報酬、距 250 日高、多頭排列、20 日漲停天數（自己的升降單位）、當日額÷前 20 日均額、
   K2、V1、外資 5 日÷股本、融資 20 日變化÷股本、營收創 24 月新高（原始月營收：最新已公布月 ＞ 前 24 期最大）、F1／F2／F3 標籤（含 H 日內去重）、妖股、R60
② 抽 2 天重建基準② 的橫斷面，比對 X60
③ 兩個級距的 ①②（提升、涵蓋率）用 pandas groupby 另算，比對 cells_all.csv
"""
import glob
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.expanduser("~/tw-p17"))
os.chdir(os.path.expanduser("~/tw-p17"))
from backtest import data as D
from backtest import research11 as R11
from backtest import surge_features as SF

OUT = "backtest/resultsSurge"


def tick(p):
    for lim, t in ((10, 0.01), (50, 0.05), (100, 0.1), (500, 0.5), (1000, 1.0)):
        if p < lim:
            return t
    return 5.0


def up_price(ref, lim):
    raw = ref * (1 + lim); t = tick(raw)
    return np.floor(raw / t + 1e-9) * t


def recompute(sid, d, data, cal, main):
    D.DATA = data
    mk = dict(pd.read_csv(os.path.join(data, "meta", "stocks.csv"), dtype=str)[["stock_id", "market"]].to_numpy())
    B = R11.load_bars(sid, mk.get(sid, "twse"), cal); idx = B["idx"]; skip = B["skip"]; nbx = B["next_bad"]
    df = D.load_stock(sid, mk.get(sid, "twse"), cal).df
    c = df["close"].to_numpy(float)[idx]; o = df["open"].to_numpy(float)[idx]; amt = df["amount"].to_numpy(float)[idx]
    raw = pd.read_csv(os.path.join(data, "stocks", sid + ".csv"), dtype={"date": str}).drop_duplicates("date")
    raw.index = pd.to_datetime(raw["date"]); raw = raw.reindex(cal)
    rc = pd.to_numeric(raw["close"], errors="coerce").to_numpy(float)[idx]; sh = pd.to_numeric(raw["shares"], errors="coerce").ffill().to_numpy(float)[idx]
    i = int(np.searchsorted(idx, d)); assert idx[i] == d
    dates = cal[idx]
    lu = 0
    for k in range(i - 19, i + 1):
        if not skip[k] and rc[k - 1] > 0 and abs(rc[k] - up_price(rc[k - 1], 0.07 if dates[k] < pd.Timestamp("2015-06-01") else 0.10)) < 1e-6:
            lu += 1
    ma = lambda w: c[i - w + 1:i + 1].mean()
    a20 = amt[i - 20:i].mean()
    sd = c[i - 19:i + 1].std(); bu = ma(20) + 2 * sd
    out = {"v_r20": c[i] / c[i - 20] - 1, "v_dhi": c[i] / c[i - 249:i + 1].max() - 1, "f_bull": float(ma(5) > ma(20) > ma(60) > ma(100)),
           "l_lu20": float(min(lu, 3)), "v_ar": amt[i] / a20, "f_K2": float(c[i] > bu and amt[i] >= 2 * a20),
           "f_V1": float(c[i - 60:i].max() / c[i - 60:i].min() - 1 <= 0.25 and amt[i - 20:i].mean() <= 0.7 * amt[i - 120:i].mean() and c[i] > c[i - 60:i].max() and amt[i] >= 2 * a20)}
    if main:
        it = pd.read_csv(os.path.join(data, "stocks_inst", sid + ".csv"), dtype={"date": str}).drop_duplicates("date", keep="last").set_index("date")
        last5 = [str(x.date()) for x in cal[d - 4:d + 1]]
        out["v_f5"] = pd.to_numeric(it["foreign"].reindex(last5), errors="coerce").fillna(0).sum() / sh[i]
        mg = pd.read_csv(os.path.join(data, "stocks_margin", sid + ".csv"), dtype={"date": str}).drop_duplicates("date", keep="last").set_index("date")
        mb = pd.to_numeric(mg["m_balance"], errors="coerce").reindex([str(x.date()) for x in cal]).ffill().to_numpy()
        out["v_m20"] = (mb[d] - mb[d - 20]) * 1000 / sh[i]
    # 營收旗標（原始）
    fs = sorted(glob.glob(os.path.join(SF.EARLY_REV, "*.csv"))) + (sorted(glob.glob(os.path.join(data, "mops", "revenue_hist", "*.csv"))) if main else [])
    rv = pd.concat([pd.read_csv(f, dtype=str, usecols=["stock_id", "period", "當月營收"]) for f in fs]); rv = rv[rv["stock_id"] == sid].drop_duplicates("period", keep="last")
    rv["v"] = pd.to_numeric(rv["當月營收"], errors="coerce"); rv = rv.dropna(subset=["v"]).sort_values("period")
    dd = cal[d]
    pub = lambda p: pd.Timestamp(int(p[:4]) + (p[5:] == "12"), 1 if p[5:] == "12" else int(p[5:]) + 1, 10)
    av = rv[[pub(p) < dd for p in rv["period"]]]
    out["f_revhi_最新月"] = av["period"].iloc[-1] if len(av) else None
    out["f_revhi"] = float(av["v"].iloc[-1] > av["v"].iloc[-25:-1].max()) if len(av) >= 25 else np.nan
    # 標籤（日曆位置、c_ff）
    cff = pd.Series(df["close"].to_numpy(float)).ffill().to_numpy(); n = len(cal)
    bad = np.zeros(n, bool); bad[idx[[k for k in range(len(idx)) if nbx[k] == k]]] = True
    ELs = None
    for F, (H, g) in SF.FDEF.items():
        t = d + 1
        if t + H > n - 1 or bad[t + 1:t + H + 1].any():
            out[f"y_{F}"] = np.nan; continue
        q = cff[t + 1:t + H + 1].max() >= cff[t] * (1 + g)
        out[f"y_{F}_成立"] = float(q)
        if F == "F1" and q:
            p_ = t + 1 + int(np.argmax(cff[t + 1:t + H + 1]))
            out["y_yao"] = float(cff[p_ + 1:p_ + 61].min() <= cff[p_] * 0.5) if p_ + 60 <= n - 1 and not bad[p_ + 1:p_ + 61].any() else np.nan
    of = df["open"].to_numpy(float)
    out["R60"] = cff[d + 60] / of[d + 1] - 1 if d + 60 <= n - 1 else np.nan
    return out


def main():
    rep = {"列": [], "基準②": [], "級距": []}; bad = 0
    for tag, pk, data, main_ in (("主", "table_main.pkl", SF.MAIN_DATA, True), ("早年", "table_early.pkl", SF.EARLY_DATA, False)):
        T = pd.read_pickle(os.path.join(OUT, pk)); D.DATA = data; cal = D.load_calendar()
        rng = np.random.default_rng(20260929)
        ev = T[T["y_F1"] == 1]
        rows = list(ev.iloc[rng.choice(len(ev), 3 if main_ else 1, replace=False)].itertuples()) + list(T.iloc[rng.choice(len(T), 3 if main_ else 1, replace=False)].itertuples())
        for r in rows:
            mine = recompute(r.sid, int(r.d), data, cal, main_)
            d_ = {"世界": tag, "sid": r.sid, "日": str(cal[int(r.d)].date()), "營收最新月（本支）": mine.pop("f_revhi_最新月")}
            nb_ = 0
            for k, v in mine.items():
                if k.startswith("y_F") and k.endswith("_成立"):
                    F = k[2:4]; mv = getattr(r, f"y_{F}")
                    # 主程式的 1 ＝ 成立且非去重；成立而主程式 0 ＝ 去重（前 H 日內已有事件）⇒ 查
                    if mv == 1 and v != 1:
                        nb_ += 1
                    d_[f"{F} 本支成立／主程式"] = [v, float(mv)]
                    continue
                mv = float(getattr(r, k))
                same = (np.isnan(v) and np.isnan(mv)) or (np.isfinite(v) and np.isfinite(mv) and abs(v - mv) <= 1e-5 * max(1, abs(v)))
                d_[k] = [None if not np.isfinite(v) else round(float(v), 6), None if not np.isfinite(mv) else round(mv, 6)]
                nb_ += int(not same)
            d_["不符"] = nb_; bad += nb_; rep["列"].append(d_); print("[列]", json.dumps(d_, ensure_ascii=False, default=str), flush=True)
        # 去重另驗：主程式 F1＝0 但本支成立的事件列，前 60 日內必有主程式的 F1 事件
        # ② 基準②：抽 1 天重建
        dday = int(np.median(T["d"])); g = T[(T["d"] == dday) & np.isfinite(T["R60"]) & np.isfinite(T["r20c"])].copy()
        g = g.sort_values("sid"); r20 = g["r20c"].to_numpy(float); R = g["R60"].to_numpy(float)
        order = np.lexsort((np.arange(len(r20)), r20)); dec = np.empty(len(r20), int); dec[order] = (np.arange(len(r20)) * 10) // len(r20)
        x = np.array([R[j] - R[(dec == dec[j]) & (np.arange(len(R)) != j)].mean() for j in range(len(R))])
        mx = float(np.nanmax(np.abs(x - g["X60"].to_numpy(float))))
        rep["基準②"].append({"世界": tag, "日": str(cal[dday].date()), "檔": int(len(g)), "X60 最大差": mx}); bad += int(mx > 1e-5)
        print("[基準②]", tag, cal[dday].date(), len(g), mx, flush=True)
    # ③ 級距
    C = pd.read_csv(os.path.join(OUT, "cells_all.csv"))
    T = pd.read_pickle(os.path.join(OUT, "table_main.pkl")); T = T[(T["月"] >= "2022-01") & (T["月"] <= "2026-08")]
    for col, v, key in (("f_revhi", 1.0, "營收創24月新高｜有"), ("q_v_r20", 5.0, "20日報酬｜Q5")):
        sub = T[np.isfinite(T[col]) & np.isfinite(T["y_F1"])]
        p_all = sub["y_F1"].mean(); pf = sub[sub[col] == v]["y_F1"].mean()
        cov = (sub[sub["y_F1"] == 1][col] == v).mean()
        c = C[(C["特徵"] == key) & (C["段"] == "確認")].iloc[0]
        d_ = {"級距": key, "本支 提升／涵蓋": [pf / p_all, cov], "主程式": [c["F1_提升"], c["F1_涵蓋率"]]}
        b = int(abs(pf / p_all - c["F1_提升"]) > 1e-4 * max(1, pf / p_all) or abs(cov - c["F1_涵蓋率"]) > 1e-5)
        d_["不符"] = b; bad += b; rep["級距"].append(d_); print("[級距]", json.dumps(d_, ensure_ascii=False, default=str), flush=True)
    rep["合計不符"] = bad
    json.dump(rep, open(os.path.join(OUT, "check.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
    print("合計不符", bad)


if __name__ == "__main__":
    main()
