# -*- coding: utf-8 -*-
"""PREREGC19 v2 附臂（最強 6 幣 − 最弱 6 幣；只描述、N＋0）。讀法見 researchC19 ⑫；由 `python -m backtest.researchC19 --annex` 呼叫。
永續資料：fapi.binance.com klines 1d 與 fundingRate，存 ~/c19data/20261226/perp（只存本機）。"""
from __future__ import annotations

import json
import os

import numpy as np

from .researchC19 import DATA, NTOP, OUT, SWAP, ann, book, boot, dn, nw, top
from .researchC19_prep import DAY


def run(K, W, T):
    P = {}
    for f in os.listdir(f"{DATA}/perp"):
        if f.endswith(".k.json"):
            s = f[:-7]; k = json.load(open(f"{DATA}/perp/{f}")); fr = json.load(open(f"{DATA}/perp/{s}.f.json"))
            P[s] = {"o": {int(x[0]) // DAY: float(x[1]) for x in k}, "c": {int(x[0]) // DAY: float(x[2]) for x in k}, "ft": np.array([int(x[0]) for x in fr], dtype=np.int64), "fr": np.array([float(x[1]) for x in fr])}
    full, miss, diff, sub = [], 0, [], 0; rows = []
    for w, z in enumerate(W):
        t0 = dn(z["T"]); sig = z["sig"][2]; v = np.where(np.isnan(sig), np.inf, sig); pick = []; rank = 0
        for j in np.lexsort((np.arange(len(v)), v)):
            b = K[z["u"][j]]["s"][:-4]; rank += 1; pp = None
            for c in ([b, "1000" + b, "1000000" + b, "1M" + b] if not (b == "LUNA" and t0 >= dn("2022-05-28")) else ["LUNA2"]):
                if c + "USDT" in P and t0 in P[c + "USDT"]["o"]:
                    pp = c + "USDT"; break
            if pp is None:
                continue
            q = P[pp]; o = q["o"][t0]
            e = q["o"][t0 + 7] if t0 + 7 in q["o"] else q["c"][max(d for d in q["c"] if d < t0 + 7)]
            r = e / o - 1; a = q["ft"] / DAY; m = (a > t0 + 1 / 1440) & (a <= t0 + 7 + 1 / 1440); fd = float(q["fr"][m].sum()); miss += max(0, 21 - int(m.sum()))
            if abs(r - z["r"][j]) > .2:
                diff.append((z["T"], pp, round(r, 3), round(float(z["r"][j]), 3)))
            pick.append((j, r, fd, t0 + 7 not in q["o"])); sub += rank > len(pick)
            if len(pick) == NTOP:
                break
        full.append(len(pick) == NTOP); rows.append(pick)
    s = full.index(True); ok = np.array(full[s:]); WW, FD = [], []
    for z, p in zip(W[s:], rows[s:]):
        r = np.zeros(len(z["u"])); e = np.zeros(len(z["u"]), bool); g = np.zeros((1, len(z["u"])))
        for j, x, fd, en in p:
            r[j], e[j], g[0, j] = x, en, 1 / NTOP
        WW.append({**z, "r": r, "end": e, "ok": np.ones(len(r), bool), "g": g}); FD.append(sum(x[2] for x in p) / NTOP)
    FD = np.array(FD); L = W[s:]; TT = T[s:]; R = {"起": str(TT[0]), "週數": int(ok.sum()), "湊不滿 6 檔的週（起點後）": int((~ok).sum()), "遞補次數": sub, "資金費缺期（以每週 21 期計）": miss, "永續與現貨週報酬差>20點": diff}

    def tl(w):
        g = np.zeros((1, len(L[w]["u"]))); g[0, top(L[w]["sig"][2])] = 1 / NTOP; return g
    for fee, fn in ((.001, "0.10%"), (.0005, "0.05%")):
        lo = book(L, len(K), tl, fee)[0][0]; _, gs, tv = book(WW, len(K), lambda w: WW[w]["g"], fee); sh = -gs[0] - fee * tv[0] + FD; x = (lo + sh)[ok]; e = TT[ok] <= "2023-12-31"
        R[fn] = {"多空週平均": float(x.mean()), "NW": nw(x), "整塊重抽95%": boot(x), "2019-2023": nw(x[e]), "2024起": nw(x[~e]), "多方週平均": float(lo[ok].mean()), "空方週平均（含資金費）": float(sh[ok].mean()), "其中資金費週平均": float(FD[ok].mean()), "多空年化": ann(x)}
    json.dump(R, open(f"{OUT}/annex.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1); print(json.dumps(R, ensure_ascii=False, indent=1))
