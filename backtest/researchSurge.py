# -*- coding: utf-8 -*-
"""PREREG飆股回推 seq4（台股策略線 登錄 sha abe83459d08eca7a；裁定 seq273 §五 發號、seq274 §一 seq4 定稿凍結；N_單筆 ＋15）——回測線。

    建表：cd ~/tw-p17 && PYTHONPATH=~/tw-p17 ~/tw-p16/.venv/bin/python -m backtest.researchSurge --stage build [--procs 2]
    分析：cd ~/tw-p17 && PYTHONPATH=~/tw-p17 ~/tw-p16/.venv/bin/python -m backtest.researchSurge --stage analyze [--reps 1000]
    獨立查核：~/tw-p16/.venv/bin/python backtest/researchSurge_check.py

⭐ 開跑時間：2026-09-29 15:35（台北）；所用登錄：seq4（sha abe83459d08eca7a，去 pw1 行驗過）；自此凍結（seq274），之後使用者新給的特徵只做描述臂、⛔ 不進「選前 15」
使用者原話（逐字，登錄 §依據）：「飆股有甚麼特徵，你現在可以做更全面的分析比對了嗎?還是還有缺資料?」⇒「好」
特徵、標籤、報酬、母體口徑 ＝ backtest/surge_features.py 開頭（可 import，§九 另一子代理沿用）
═══ 量什麼（登錄 §三）＋ 本線讀法（S 標，⭐ 看任何本件數字前寫死）═══
 S1 每個特徵級距（二元 ＝ 1；五等分 1～5；事先寫死級距）逐段報：
    ① 提升倍數 ＝ 有特徵者飆股比例 ÷ 同段「該特徵有值」全體飆股比例；CI ＝ 有特徵者比例的曆月分群 CR0 ÷ 全體比例（全體視為已知）
    ② 涵蓋率 ＝ 飆股（該特徵有值者）中有此特徵的比例；另報 盛行率 ＝ 母體股-日中有此特徵的比例
    ③ 可交易性 ＝ 有特徵者 t 開盤買（d＋1）、抱 20／60／120 日，對基準② 超額 X 的平均（曆月 CR0）；成本帶 ±0.585%：下緣 − 0.585% ＞ 0 ⇒ 測得出（＋），上緣 ＋ 0.585% ＜ 0 ⇒ 測得出（−），否則測不出
    妖股：F1 事件內，有特徵者「後來崩 50%」比例 ÷ 全部 F1 事件崩 50% 比例
 S2 選前 15（探索段 2017-03～2021-12，F1 為主）：盛行率 ＜ 1% 的級距標「樣本少」、⛔ 不參與挑選（K7；seq273「提升倍數須附涵蓋率」）；
    ① 點估計前 10（同一特徵可有多個級距入選，照點估計排，⛔ 不另設限）＋ 前 10 兩兩配對（同一特徵的不同級距互斥、不配）⇒ 盛行率 ≥ 1% 者取 ① 前 5
    平手：涵蓋率高者先、再依特徵表順序
 S3 確認段 2022-01～2026-08 只驗這 15 個：「站得住」＝ ① Bonferroni（15）下緣 ＞ 1 且 ③（60 日，F1 同長）Bonferroni 下緣 − 0.585% ＞ 0；③ 20／120 日並報
    早年 2005～2014（只上市）：15 個裡可算的照驗（95% CI），方向相反寫出來；早年無資料的標「無資料」
 S4 假訊號（K4）：15 個的 ③（60 日）：每筆換成同一天母體（X60 有限）隨機一檔（可重複），1,000 次；p ＝ 隨機平均 ≥ 真平均的比例；rng default_rng([20260928, 項序, 段])
 S5 多元模型（羅吉斯）只當描述 ⇒ 本件未做（寫明）；§九（量縮描述、熊狗四條、新聞代理）另一子代理做
 ⛔ 做不到：分點主力（官方無歷史，剔除）；財報 A2 暫定（A0 落地後重跑）
 集保欄：tdcc_hist 是 parquet ⇒ pyarrow 安裝後接上（09-29 使用者同意），⭐ 仍在挑選前、本線當時未看任何提升倍數；探索段只 2019-01～2021-12 有值、早年無資料
輸出 backtest/resultsSurge/
"""
from __future__ import annotations

import argparse
import html
import json
import os
import pickle
import sys
import time
from itertools import combinations
from statistics import NormalDist

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.expanduser("~/tw-p17")); sys.path.insert(0, os.path.expanduser("~/tw-p17/backtest"))
os.chdir(os.path.expanduser("~/tw-p17"))
from backtest import surge_features as SF

OUT = "backtest/resultsSurge"
START = "2026-09-29 15:35（台北）"
SEQ = "seq4（sha abe83459d08eca7a）"
COST = 0.00585
SEG = {"探索": ("2017-03", "2021-12"), "確認": ("2022-01", "2026-08"), "早年": ("2005-01", "2014-12")}
RAW = "飆股有甚麼特徵，你現在可以做更全面的分析比對了嗎?還是還有缺資料?"


def seg_of(T):
    m = T["月"].to_numpy()
    s = np.full(len(T), "", dtype=object)
    for k, (a, b) in SEG.items():
        s[(m >= a) & (m <= b)] = k
    return s


def cr0(y, mon):
    n = len(y)
    if n == 0:
        return np.nan, np.nan
    mu = float(np.mean(y)); s = pd.Series(y - mu).groupby(mon).sum().to_numpy()
    return mu, float(np.sqrt((s ** 2).sum()) / n)


def band(lo, hi):
    return "測得出（＋）" if lo - COST > 0 else ("測得出（−）" if hi + COST < 0 else "測不出")


def evaluate(T, mask, defined, z):
    """一個級距（或配對）在一段內的 ①②③ 與妖股。T 已限定段。"""
    out = {}
    mon = T["月"].to_numpy()
    out["盛行率"] = float(mask[defined].mean()) if defined.any() else np.nan
    out["股日"] = int(mask.sum())
    for F in ("F1", "F2", "F3"):
        y = T[f"y_{F}"].to_numpy(float); ok = defined & np.isfinite(y)
        base = y[ok].mean() if ok.any() else np.nan
        mm = ok & mask
        if mm.sum() == 0 or not base > 0:
            out[F] = {"事件": 0}
            continue
        p, se = cr0(y[mm], mon[mm])
        ev = y[ok] == 1
        out[F] = {"事件": int(y[mm].sum()), "比例": p, "全體比例": float(base), "提升": p / base, "lo": (p - z * se) / base, "hi": (p + z * se) / base,
                  "涵蓋率": float(mask[ok][ev].mean()) if ev.any() else np.nan}
    yao = T["y_yao"].to_numpy(float); oky = defined & np.isfinite(yao)
    if oky.any() and yao[oky].mean() > 0 and (oky & mask).sum() > 0:
        out["妖股"] = {"事件": int((oky & mask).sum()), "崩比例": float(yao[oky & mask].mean()), "全體崩比例": float(yao[oky].mean()),
                     "提升": float(yao[oky & mask].mean() / yao[oky].mean())}
    for h in SF.HS:
        x = T[f"X{h}"].to_numpy(float); mm = mask & np.isfinite(x)
        if mm.sum() < 2:
            out[f"③{h}"] = {"n": int(mm.sum())}; continue
        mu, se = cr0(x[mm], mon[mm])
        out[f"③{h}"] = {"n": int(mm.sum()), "X": mu, "lo": mu - z * se, "hi": mu + z * se, "結果": band(mu - z * se, mu + z * se)}
    return out


def build(a):
    os.makedirs(OUT, exist_ok=True)
    logf = open(os.path.join(OUT, "build.log"), "w", encoding="utf-8"); T0 = time.time()

    def log(m):
        m = f"[{time.time() - T0:6.0f}s] {m}"; print(m, flush=True); logf.write(m + "\n"); logf.flush()
    log(f"===== researchSurge build ｜開跑 {START}｜{SEQ} =====")
    for tag in ("主", "早年"):
        W = SF.world(tag)
        T = SF.table(W, a.procs, log)
        T = SF.cross(T, W, log)
        T.to_pickle(os.path.join(OUT, f"table_{'main' if tag == '主' else 'early'}.pkl"))
        log(f"[{tag}] 存檔 {len(T):,} 列")


def analyze(a):
    os.makedirs(OUT, exist_ok=True)
    logf = open(os.path.join(OUT, "run.log"), "w", encoding="utf-8"); T0 = time.time()

    def log(m):
        m = f"[{time.time() - T0:6.0f}s] {m}"; print(m, flush=True); logf.write(m + "\n"); logf.flush()
    log(f"===== researchSurge analyze ｜開跑 {START}｜{SEQ} =====")
    S = {"開跑時間": START, "所用登錄": SEQ, "使用者原話": RAW, "凍結": "seq274：開跑後使用者新給的特徵只做描述臂、不進選前 15",
         "做不到": ["分點主力：官方無歷史 ⇒ 剔除", "多元模型（羅吉斯）描述：未做", "§九 另一子代理做"], "資料": {},
         "集保欄": "pyarrow 安裝後接上（協調者 09-29 使用者同意、uv 裝進 tw-p16 venv）、仍在挑選前（本線當時未看任何提升倍數）"}
    Tm = pd.read_pickle(os.path.join(OUT, "table_main.pkl")); Te = pd.read_pickle(os.path.join(OUT, "table_early.pkl"))
    # 集保（裁定 seq274 §一 1、2：連續序列 2019 起 ⇒ 探索段只用 2019-01～2021-12；邊界用 tdcc.level_of）
    from backtest import data as D_
    D_.DATA = SF.MAIN_DATA
    tv = SF.tdcc_feature(Tm, {"data": SF.MAIN_DATA, "cal": D_.load_calendar()}, log)
    if tv is not None:
        Tm["v_tdcc"] = tv.astype(np.float32); Te["v_tdcc"] = np.nan
        q = np.full(len(Tm), np.nan)
        for d, ix in Tm.groupby("d").indices.items():
            q[ix] = SF.q5(tv[ix])
        Tm["q_v_tdcc"] = q.astype(np.float32); Te["q_v_tdcc"] = np.nan
        SF.FEATS.append(("集保400張以上大戶持股比例4週變化", "集保", "q5", "v_tdcc", "2019", False, ""))
        S["集保"] = "納入（探索段只 2019-01～2021-12 有值；早年無資料）"
    else:
        S["做不到"].append("集保：本機無 parquet 讀取套件 ⇒ 剔除")
    Tm["段"] = seg_of(Tm); Te["段"] = seg_of(Te)
    Tm = Tm[Tm["段"] != ""].reset_index(drop=True); Te = Te[Te["段"] == "早年"].reset_index(drop=True)
    SEGT = {"探索": Tm[Tm["段"] == "探索"].reset_index(drop=True), "確認": Tm[Tm["段"] == "確認"].reset_index(drop=True), "早年": Te}
    for sg, T in SEGT.items():
        S["資料"][sg] = {"股日": int(len(T)), "檔": int(T["sid"].nunique()),
                        **{f"{F} 事件": int(np.nansum(T[f"y_{F}"])) for F in ("F1", "F2", "F3")},
                        **{f"{F} 全體比例": float(np.nanmean(T[f"y_{F}"])) for F in ("F1", "F2", "F3")},
                        **{f"{F} 資料尾或壞根不計（股日）": int(np.isnan(T[f"y_{F}"]).sum()) for F in ("F1", "F2", "F3")},
                        "F1 妖股比例": float(np.nanmean(T["y_yao"])), "F1 妖股可判事件": int(np.isfinite(T["y_yao"]).sum())}
    log(f"[資料] {S['資料']}")
    z95 = 1.959963984540054
    # ── 全部特徵、全部級距、三段
    rows = []; MASK = {}
    for fi, f in enumerate(SF.FEATS):
        col, vals = SF.level_col(f)
        for v in vals:
            key = f"{f[0]}｜{SF.LVL[col][int(v)] if col in SF.LVL else ('有' if f[2] == 'bin' else f'Q{int(v)}')}"
            for sg, T in SEGT.items():
                c = T[col].to_numpy(float); defined = np.isfinite(c)
                if not defined.any():
                    rows.append({"特徵": key, "名稱": f[0], "類別": f[1], "段": sg, "無資料": True}); continue
                mask = defined & (c == v)
                ev = evaluate(T, mask, defined, z95)
                rows.append({"特徵": key, "名稱": f[0], "類別": f[1], "段": sg, "fi": fi, "col": col, "v": v, "無資料": False, "舊結論": f[6], **flat(ev)})
    C = pd.DataFrame(rows)
    C.to_csv(os.path.join(OUT, "cells_all.csv"), index=False, float_format="%.6g")
    log(f"[全部] {C['特徵'].nunique()} 個級距 × 3 段")
    # ── 選前 15（探索、F1）
    E = C[(C["段"] == "探索") & ~C["無資料"]].copy()
    E["樣本少"] = E["盛行率"] < 0.01
    cand = E[~E["樣本少"] & np.isfinite(E["F1_提升"])].sort_values(["F1_提升", "F1_涵蓋率", "fi"], ascending=[False, False, True])
    top10 = cand.head(10)
    T = SEGT["探索"]
    pairs = []
    for (_, r1), (_, r2) in combinations(top10.iterrows(), 2):
        if r1["col"] == r2["col"]:
            continue
        c1, c2 = T[r1["col"]].to_numpy(float), T[r2["col"]].to_numpy(float)
        defined = np.isfinite(c1) & np.isfinite(c2); mask = defined & (c1 == r1["v"]) & (c2 == r2["v"])
        ev = flat(evaluate(T, mask, defined, z95))
        pairs.append({"特徵": f"{r1['特徵']} ＋ {r2['特徵']}", "a": r1["特徵"], "b": r2["特徵"], **ev})
    P = pd.DataFrame(pairs); P["樣本少"] = P["盛行率"] < 0.01
    P.to_csv(os.path.join(OUT, "pairs_explore.csv"), index=False, float_format="%.6g")
    top5 = P[~P["樣本少"] & np.isfinite(P["F1_提升"])].sort_values(["F1_提升", "F1_涵蓋率"], ascending=[False, False]).head(5)
    PICK = [("單", r["特徵"]) for _, r in top10.iterrows()] + [("配對", r["特徵"]) for _, r in top5.iterrows()]
    S["選前15"] = [f"{k}：{x}" for k, x in PICK]
    log(f"[選前 15] {S['選前15']}")
    # ── 確認段、早年
    zB = NormalDist().inv_cdf(1 - 0.025 / 15)
    spec = {r["特徵"]: (r["col"], r["v"]) for _, r in C[~C["無資料"]].drop_duplicates("特徵").iterrows()}
    J = []
    for i, (kind, key) in enumerate(PICK):
        parts = key.split(" ＋ ")
        row = {"項": i + 1, "種類": kind, "特徵": key, "舊結論": "；".join(sorted({x for x in C[C["特徵"].isin(parts)]["舊結論"].dropna() if x}))}
        for sg in ("探索", "確認", "早年"):
            T = SEGT[sg]; z = zB if sg == "確認" else z95
            defined = np.ones(len(T), bool); mask = np.ones(len(T), bool); nodata = False
            for p in parts:
                col, v = spec[p]; c = T[col].to_numpy(float)
                if not np.isfinite(c).any():
                    nodata = True
                defined &= np.isfinite(c); mask &= (c == v)
            mask &= defined
            if nodata:
                row[f"{sg}_無資料"] = True; continue
            ev = flat(evaluate(T, mask, defined, z))
            for k_, v_ in ev.items():
                row[f"{sg}_{k_}"] = v_
            if sg in ("確認", "早年"):
                x = T["X60"].to_numpy(float); ok = np.isfinite(x); d = T["d"].to_numpy()
                mm = mask & ok
                if mm.sum() > 0:
                    pool_d = d[ok]; pool_x = x[ok]; order = np.argsort(pool_d, kind="stable"); pool_d, pool_x = pool_d[order], pool_x[order]
                    ud, st_ = np.unique(pool_d, return_index=True); cnt = np.diff(np.r_[st_, len(pool_d)])
                    loc = np.searchsorted(ud, d[mm]); s0, c0 = st_[loc], cnt[loc]
                    rng = np.random.default_rng([20260928, i, 0 if sg == "確認" else 1])
                    fm = []
                    for b in range(0, a.reps, 50):
                        u = rng.random((min(50, a.reps - b), len(s0)))
                        fm.extend(pool_x[s0 + np.floor(u * c0).astype(int)].mean(axis=1).tolist())
                    row[f"{sg}_假訊號p"] = float(np.mean(np.array(fm) >= x[mm].mean())); row[f"{sg}_假訊號中位"] = float(np.median(fm))
        c_ok = (not row.get("確認_無資料")) and np.isfinite(row.get("確認_F1_lo", np.nan))
        row["站得住（確認）"] = bool(c_ok and row["確認_F1_lo"] > 1 and row.get("確認_③60_lo", -9) - COST > 0)
        if not row.get("早年_無資料") and np.isfinite(row.get("早年_F1_提升", np.nan)) and np.isfinite(row.get("確認_F1_提升", np.nan)):
            row["早年方向"] = "同向" if (row["早年_F1_提升"] > 1) == (row["確認_F1_提升"] > 1) else "相反"
        J.append(row)
    J = pd.DataFrame(J); J.to_csv(os.path.join(OUT, "top15.csv"), index=False, float_format="%.6g")
    S["確認段站得住"] = J[J["站得住（確認）"]]["特徵"].tolist()
    S["Bonferroni"] = {"k": 15, "z": zB}
    log(f"[確認] 站得住 {S['確認段站得住']}")
    # ── 妖股：探索段分得開的特徵（F1 事件內、盛行率 ≥ 1%、事件 ≥ 30）
    Y = C[(C["段"] == "探索") & ~C["無資料"] & (C["盛行率"] >= 0.01) & (C.get("妖股_事件", pd.Series(0, index=C.index)).fillna(0) >= 30)].copy()
    Y = Y.sort_values("妖股_提升", ascending=False)
    yk = pd.concat([Y.head(10), Y.tail(10)])
    cf = C[C["段"] == "確認"].set_index("特徵")
    yk = yk.assign(確認_妖股提升=[cf.loc[k, "妖股_提升"] if k in cf.index and "妖股_提升" in cf.columns else np.nan for k in yk["特徵"]],
                   確認_妖股事件=[cf.loc[k, "妖股_事件"] if k in cf.index and "妖股_事件" in cf.columns else np.nan for k in yk["特徵"]])
    yk[["特徵", "類別", "盛行率", "妖股_事件", "妖股_崩比例", "妖股_全體崩比例", "妖股_提升", "確認_妖股提升", "確認_妖股事件"]].to_csv(os.path.join(OUT, "yao_explore.csv"), index=False, float_format="%.6g")
    S["妖股分得開（探索前 5、後 5）"] = {"最容易崩": Y.head(5)["特徵"].tolist(), "最不容易崩": Y.tail(5)["特徵"].tolist()}
    json.dump(S, open(os.path.join(OUT, "summary.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=lambda z: z.item() if hasattr(z, "item") else str(z))
    report(S, C, J, yk); page(S, J, C)
    log(f"[完] {time.time() - T0:.0f}s")


def flat(ev):
    out = {}
    for k, v in ev.items():
        if isinstance(v, dict):
            for k2, v2 in v.items():
                out[f"{k}_{k2}"] = v2
        else:
            out[k] = v
    return out


P_ = lambda x, d=1: "—" if x is None or not isinstance(x, (int, float, np.floating)) or not np.isfinite(x) else f"{x * 100:+.{d}f}%"
R_ = lambda x: "—" if x is None or not isinstance(x, (int, float, np.floating)) or not np.isfinite(x) else f"{x:.2f}"
C_ = lambda x: "—" if x is None or not isinstance(x, (int, float, np.floating)) or not np.isfinite(x) else f"{x * 100:.1f}%"


def report(S, C, J, yk):
    NL = chr(10)
    L = ["# PREREG飆股回推 seq4：起漲前特徵與可交易性" + NL, f"使用者原話（逐字）：「{RAW}」" + NL,
         f"> ⭐ 開跑時間 {START}；所用登錄 {SEQ}；裁定 seq274 自此凍結（開跑後新特徵只做描述臂）｜N_單筆 ＋15（確認段 Bonferroni 15）｜"
         "財報 A2 暫定（A0 落地後重跑）｜分點主力剔除（官方無歷史）｜早年只上市｜本線讀法 S1～S5 見程式開頭、特徵口徑見 surge_features.py" + NL,
         f"資料：{S['資料']}" + NL,
         "## 選前 15（探索段 F1 提升倍數；盛行率 ＜ 1% 不挑）與確認、早年" + NL,
         "| # | 特徵 | 探索 提升〔95%〕 | 探索 涵蓋率 | 探索 ③60 | 確認 提升〔Bonf〕 | 確認 涵蓋率 | 確認 ③60〔Bonf〕 | 站得住 | 早年 提升 | 早年方向 | 假訊號 p（確認） | 舊結論 |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in J.to_dict("records"):
        L.append(f"| {r['項']} | {r['特徵']} | {R_(r.get('探索_F1_提升'))}〔{R_(r.get('探索_F1_lo'))}, {R_(r.get('探索_F1_hi'))}〕 | {C_(r.get('探索_F1_涵蓋率'))} | {P_(r.get('探索_③60_X'))} | "
                 f"{R_(r.get('確認_F1_提升'))}〔{R_(r.get('確認_F1_lo'))}, {R_(r.get('確認_F1_hi'))}〕 | {C_(r.get('確認_F1_涵蓋率'))} | {P_(r.get('確認_③60_X'))}〔{P_(r.get('確認_③60_lo'))}, {P_(r.get('確認_③60_hi'))}〕 | "
                 f"{'✅' if r['站得住（確認）'] else ''} | {'無資料' if r.get('早年_無資料') else R_(r.get('早年_F1_提升'))} | {r.get('早年方向', '—') if isinstance(r.get('早年方向'), str) else '—'} | "
                 f"{R_(r.get('確認_假訊號p'))} | {r['舊結論'] or ''} |")
    L.append(NL + f"確認段站得住：{S['確認段站得住'] or '無'}｜Bonferroni z＝{S['Bonferroni']['z']:.3f}" + NL)
    L.append("## 妖股：探索段 F1 事件內，最容易／最不容易後來崩 50% 的特徵（盛行率 ≥ 1%、事件 ≥ 30）" + NL)
    L.append("| 特徵 | 事件 | 崩比例 | 全體崩比例 | 提升 | 確認段提升 |"); L.append("|---|---|---|---|---|---|")
    for r in yk.to_dict("records"):
        L.append(f"| {r['特徵']} | {int(r['妖股_事件'])} | {C_(r['妖股_崩比例'])} | {C_(r['妖股_全體崩比例'])} | {R_(r['妖股_提升'])} | {R_(r['確認_妖股提升'])} |")
    L.append(NL + "全部特徵 × 全部級距 × 三段的 ①②③ 與妖股：cells_all.csv；配對 45 組：pairs_explore.csv；做不到：" + "；".join(S["做不到"]))
    open(os.path.join(OUT, "REPORT.md"), "w", encoding="utf-8").write(NL.join(L) + NL)


def page(S, J, C):
    CSS = open("backtest/list_yl13_hist.py", encoding="utf-8").read().split('CSS = """')[1].split('"""')[0] + "\n.ok{background:#e8f5e9}td.l,th.l{text-align:left}small{color:#666}"
    H = ['<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">',
         "<title>飆股回推</title>", f"<style>{CSS}</style></head><body><main>", "<h1>飆股回推：起漲前一天長什麼樣？</h1>",
         f"<p class='lead'>使用者原話：「{html.escape(RAW)}」<br>開跑 {START}，照登錄 {SEQ}（之後新特徵只當描述）。</p>",
         "<p class='note'>飆股 ＝ 之後 60 個交易日內收盤漲一倍。每個特徵看三件事：<b>提升倍數</b>（有這特徵的股票變飆股的機率是一般的幾倍）、"
         "<b>涵蓋率</b>（真正的飆股裡，起漲前一天有這特徵的佔幾成）、<b>買了賺不賺</b>（隔天開盤買、抱 60 天，比前 20 天漲跌差不多的股票多賺多少，要多過來回成本 0.585%）。"
         "2017～2021 挑出最像的 15 個，2022～2026 再驗；兩個都過才算站得住。</p>"]
    H.append("<h2>前 15 個</h2><div class='wrap'><table><tr><th class='l'>特徵</th><th>2017–21 提升／涵蓋</th><th>2022–26 提升</th><th>涵蓋</th><th>買了多賺（60 天）</th><th>站得住</th><th>2005–14 提升</th></tr>")
    for r in J.to_dict("records"):
        H.append(f"<tr class='{'ok' if r['站得住（確認）'] else ''}'><td class='l'>{html.escape(r['特徵'])}<br><small>{html.escape(r['舊結論'] or '')}</small></td>"
                 f"<td>{R_(r.get('探索_F1_提升'))}×／{C_(r.get('探索_F1_涵蓋率'))}</td><td>{R_(r.get('確認_F1_提升'))}×<br><small>〔{R_(r.get('確認_F1_lo'))}, {R_(r.get('確認_F1_hi'))}〕</small></td>"
                 f"<td>{C_(r.get('確認_F1_涵蓋率'))}</td><td>{P_(r.get('確認_③60_X'))}<br><small>〔{P_(r.get('確認_③60_lo'))}, {P_(r.get('確認_③60_hi'))}〕</small></td>"
                 f"<td>{'✅' if r['站得住（確認）'] else '✘'}</td><td>{'無資料' if r.get('早年_無資料') else R_(r.get('早年_F1_提升')) + '×'}</td></tr>")
    d = S["資料"]
    H.append(f"</table></div><p class='note'>一般股票任一天變飆股的比例：2017–21 {C_(d['探索']['F1 全體比例'])}、2022–26 {C_(d['確認']['F1 全體比例'])}、2005–14 {C_(d['早年']['F1 全體比例'])}。"
             f"2022–26 的區間是 15 個一起比的校正版（比較寬）。站得住：{('、'.join(S['確認段站得住']) or '沒有')}。</p>")
    H.append(f"<p class='note'>做不到：{html.escape('；'.join(S['做不到']))}。財報用暫定可用日（A2）。</p></main></body></html>")
    open(os.path.join(OUT, "飆股回推_20260929.html"), "w", encoding="utf-8").write("\n".join(H))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--stage", choices=("build", "analyze"), required=True)
    ap.add_argument("--procs", type=int, default=2); ap.add_argument("--reps", type=int, default=1000); a = ap.parse_args()
    build(a) if a.stage == "build" else analyze(a)


if __name__ == "__main__":
    main()
