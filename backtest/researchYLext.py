# -*- coding: utf-8 -*-
"""營量 v1「到期看新營收續抱」——第一步：續抱次數表（台股策略線 seq604 甲＋seq607/606 §二；裁定 seq561、seq562；N_組合 +1）。回測線，2026-12-26。
⛔ 本檔只出次數，不印、不存任何報酬；裁定核了次數表才寫報酬那一步。

    cd ~/tw-p17 && PYTHONPATH=~/tw-p17 ~/tw-p16/.venv/bin/python -m backtest.researchYLext

═══ 落地讀法（⛔ 看任何報酬前寫死）═══
 ① 版本 ＝ resultsSlip「現實版＋C5 低消 20 元」營量 v1（r＝0）；引擎、排序、成本全部不動，只換訊號的出場根。
 ② 可用日照原版 research34.rebalance_dates：期別 ≤2025-12 用次月 10 日、≥2026-01 用 15 日；那天（或之前最後一個交易日）收盤可用 ＝ signal_pos。
 ③ 第 60 日 ＝ 原版出場根 x。取 signal_pos ≤ x 的最新一期；那期必須 signal_pos ≥ 買進日，否則不續抱。
 ④ 創 24 個月新高 ＝ 原版同式：當期 ≥ 前 24 期最高，24 期都要有值；當期缺值或歷史不足 ⇒ 不成立。⛔ 不套原版選股面板的流動性／處置閘（登錄只寫營收定義）。
 ⑤ 成立 ⇒ 出場根改成第 120 根（原版 xpos_H120）。算不出第 120 根有兩種：
    (a) 資料尾之前還沒滿 120 根 ⇒ 抱到資料尾，次數照算續抱；(b) 61～120 日內有硬斷點 ⇒ 照原版第 60 日賣，另外計數、請裁定確認。
 ⑥ 續抱比例的年 ＝ 第 60 日所在日曆年；分母 ＝ 改版實際持有、且第 60 日在主窗（2017-03-02～2026-08-24）內的筆。
 ⑦ 少買次數 ＝ 引擎記「名額滿」的訊號數，改版減原版；另列原版買了而改版沒買、改版多買的筆數。
"""
from __future__ import annotations

import argparse
import json
import os
from collections import Counter

import numpy as np
import pandas as pd

from . import research11 as R
from . import research34 as R34
from . import researchSlip as S
from .researchYLKpick import SPEC, ARM

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "resultsYLext")


def flags(sig, cal):
    rev, _, _ = R34.load_revenue(); per = list(rev.index)
    d10, d15 = R34.rebalance_dates(per, cal, 10), R34.rebalance_dates(per, cal, 15)
    av = [(k, (d15 if p >= "2026-01" else d10).get(p)) for k, p in enumerate(per)]
    av = [(k, v[0]) for k, v in av if v is not None]
    ks = np.array([k for k, _ in av]); sp = np.array([s for _, s in av]); assert (np.diff(sp) > 0).all()
    out = []
    for sid, e, x in zip(sig["sid"], sig["entry_pos"].astype(int), sig["xpos_H60"].astype(int)):
        j = int(np.searchsorted(sp, x, side="right")) - 1
        if j < 0 or sp[j] < e:
            out.append(("沒有買進後的新一期", "")); continue
        k = ks[j]; p = per[k]
        if sid not in rev.columns or np.isnan(rev[sid].iloc[k]):
            out.append(("當期營收缺", p)); continue
        h = rev[sid].iloc[max(0, k - 24):k]
        if len(h) < 24 or h.isna().any():
            out.append(("歷史不足 24 期", p)); continue
        out.append(("創高" if rev[sid].iloc[k] >= h.max() else "沒創高", p))
    return out


def extend(sig, cal, closes, opens):
    """回傳 (改版訊號, 每筆標記)。"""
    s = sig.copy().reset_index(drop=True); fl = flags(s, cal); n = len(cal); tag = []
    x = s["xpos_H60"].to_numpy(int).copy(); g = s["g_H60"].to_numpy(float).copy()
    for i, (why, _) in enumerate(fl):
        if why != "創高" or not np.isfinite(g[i]) or x[i] < 0:
            tag.append(why); continue
        if np.isfinite(s.at[i, "g_H120"]) and s.at[i, "xpos_H120"] >= 0:
            x[i] = int(s.at[i, "xpos_H120"]); g[i] = float(s.at[i, "g_H120"]); tag.append("續抱")
        elif int(s.at[i, "entry_pos"]) + 119 > n - 1:
            c = closes[s.at[i, "sid"]][:n]; L = int(np.flatnonzero(np.isfinite(c))[-1])
            x[i] = max(L, x[i]); g[i] = c[x[i]] / opens[s.at[i, "sid"]][int(s.at[i, "entry_pos"])] - 1.0; tag.append("續抱（到資料尾）")
        else:
            tag.append("創高但 61～120 日有硬斷點")
    x60 = s["xpos_H60"].to_numpy(int); s["xpos_H60"] = x; s["g_H60"] = g
    return s, pd.DataFrame({"sid": s["sid"], "entry_pos": s["entry_pos"].astype(int), "x60": x60, "tag": tag, "period": [p for _, p in fl]})


def simulate(sig):
    G = S._G; sg, op, cost, kw = S.arm_inputs(13, SPEC, sig, G["X"], G["closes"], G["opens"]); au, lg = [], []
    R.COST = cost
    try:
        R.simulate_mtm(sg, "H60", 20, np.random.default_rng(S.CELLS[13]["seed0"]), G["closes"], op, G["NP"], log=lg, d_max=None, pick="relvol", queue_days=0, return_equity=True, audit=au, **kw)
    finally:
        R.COST = S.BASE_COST
    return [(a["t"], a["sid"]) for a in au if a["side"] == "buy"], lg


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--procs", type=int, default=2); a = ap.parse_args(); os.makedirs(OUT, exist_ok=True)
    S.setup("main", a); G = S._G; cal, w0, w1 = G["cal"], G["w0"], G["w1"]; yr = cal.year
    s0 = G["SIG"][13].reset_index(drop=True); s1, T = extend(s0, cal, G["closes"], G["opens"])
    b0, l0 = simulate(s0); b1, l1 = simulate(s1)
    k = T.drop_duplicates(["entry_pos", "sid"]).set_index(["entry_pos", "sid"]); H = k.loc[b1].reset_index(); H0 = k.loc[b0].reset_index()
    H = H[H["x60"] <= w1]; H0 = H0[H0["x60"] <= w1]
    H["年"] = yr[H["x60"]]; H["續"] = H["tag"].str.startswith("續抱")
    A, B = set(b0), set(b1); rows = []
    rs0, rs1 = [Counter((int(yr[r["t"]]), r["reason"]) for r in l) for l in (l0, l1)]; reasons = sorted({q for _, q in list(rs0) + list(rs1)})
    for y in range(2017, 2027):
        h = H[H["年"] == y]; row = {"年": y, "改版到期筆數": len(h), "續抱": int(h["續"].sum()), "續抱比例": float(h["續"].mean()) if len(h) else np.nan,
                                    "原版買進": sum(yr[t] == y for t, _ in b0), "改版買進": sum(yr[t] == y for t, _ in b1),
                                    "原版有買、改版沒買": sum(yr[t] == y for t, s in A - B), "改版多買": sum(yr[t] == y for t, s in B - A)}
        for q in reasons:
            row[f"原版_{q}"], row[f"改版_{q}"] = rs0[(y, q)], rs1[(y, q)]
        rows.append(row)
    TB = pd.DataFrame(rows); TB.loc[len(TB)] = {"年": "合計", **{c: TB[c].sum() for c in TB.columns if c not in ("年", "續抱比例")}, "續抱比例": float(H["續"].mean())}
    TB.to_csv(os.path.join(OUT, "counts.csv"), index=False, encoding="utf-8")
    sm = {"版本": ARM, "全部訊號標記": T["tag"].value_counts().to_dict(), "改版實際到期筆數標記": H["tag"].value_counts().to_dict(),
          "原版實際持股套同一條件的標記": H0["tag"].value_counts().to_dict(), "原版買進": len(b0), "改版買進": len(b1),
          "續抱筆的不重複月份數": int(pd.PeriodIndex(cal[H.loc[H["續"], "x60"]], freq="M").nunique()), "不重疊 60 日窗數（主窗）": int((w1 - w0 + 1) // 60)}
    json.dump(sm, open(os.path.join(OUT, "counts.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    H[["entry_pos", "sid", "x60", "period", "tag"]].assign(買進日=[str(cal[i].date()) for i in H["entry_pos"]], 第60日=[str(cal[i].date()) for i in H["x60"]]).drop(columns=["entry_pos", "x60"]).to_csv(os.path.join(OUT, "held.csv"), index=False, encoding="utf-8")
    pd.set_option("display.width", 260); print(json.dumps(sm, ensure_ascii=False, indent=1)); print(TB.round(3).to_string())


if __name__ == "__main__":
    main()
