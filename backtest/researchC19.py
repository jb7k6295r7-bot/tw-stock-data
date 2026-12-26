# -*- coding: utf-8 -*-
"""PREREGC19 v2 前 30 大幣橫斷面動能（加密策略線，全檔 sha 1d22842d62359194；裁定 seq562 發號 N_組合 ＋1、附臂 ＋0；seq563 §一 核可跑）。回測線，2026-12-26。

    ~/tw-p16/.venv/bin/python -m backtest.researchC19 [--annex]        # --annex ＝ 多空附臂（要先有永續資料）

═══ 落地讀法（⛔ 跑任何報酬前寫死；登錄沒寫到的才列）═══
 ① 母體照 researchC19_prep，另加 seq563：2026-06-01 起上架、字尾 B 的股票／ETF 代幣全排除；BNX 2023-02-22、BTCST 2021-03-19、COCOS 2021-01-23、SUN 2021-06-18 當天起切成新幣。
 ② 週一 T：訊號日 ＝ T−1（週日）收盤；3 週報酬 ＝ 訊號日收盤 ÷ 往回第 21 根收盤 − 1（同段；1、2、4 週 ＝ 7、14、28 根，28 根要 29 根 K，不足者該週該表不排）。同分依交易對字母序。
 ③ 最強 6 幣固定 6 檔（母體不足 30 檔的週也是 6 檔）。買在 T 的開盤、賣在 T＋7 的開盤。
 ④ 持有中該段中斷（T＋7 那天不在同段）⇒ 用該段最後一根收盤賣出、扣賣出成本，剩下幾天持現金 0%。段還在、只是 T＋7 缺 K ⇒ 用之前最後一根收盤估值並計數。T 當天沒有 K ⇒ 買不到，那一格持現金並計數。
 ⑤ 最後一個建倉週 ＝ 2026-12-14（12-21 開盤出場；12-21 那週要到 12-28 才出場，資料只到 12-25）⇒ 415 週。
 ⑥ 成本 ＝ 每邊費率 × Σ|新目標權重 − 漂移後舊權重|，兩臂同式；週淨報酬 ＝ (1−成本)×(1＋毛報酬)−1。判定量 ＝ 主臂淨 − 對照臂淨（週）。
 ⑦ 區間：移動整塊重抽（塊長 4 週、可重疊起點、10,000 次、種子 20261226）百分位 95%；Newey-West 落後 4（Bartlett）並報。Bonferroni：本件判定 1 格 ⇒ 門檻就是 95%；照加密線前例按件內格數計（researchC13～C16），另報 p 值供裁定對累計 N。
 ⑧ 假訊號組：每週把 3 週報酬在當週母體內隨機打亂（＝隨機挑 6 檔），1,000 次、種子 20261227，成本照 ⑥。⚠ 隨機組換手較高、成本較重，會讓真實訊號占便宜 ⇒ 同時報「不扣成本」的百分位；判定照登錄用扣成本的。
 ⑨ 兩段：建倉日 ≤2023-12-31／≥2024-01-01。同號 ＝ 兩段平均週超額同為正。合格方向 ＝ 正。
 ⑩ 最大回落 ＝ 每日收盤估值（週一開盤成交後）。單幣最大權重 ＝ 每日收盤漂移後權重最大值。
 ⑪ 下市幣貢獻 ＝ 主臂每週 Σ 權重×報酬 中，段最後一根早於 2026-12-25 的幣合計（算術和，占全部比例）。
 ⑫ 附臂：空最弱 6 幣，永續 T 開盤到 T＋7 開盤；對應永續依序找 X、1000X、1000000X、1MX（LUNA 新幣用 LUNA2），T 當天有 K 才算有；沒有就往下一名遞補；資金費加總 (T, T＋7]、以起始名目計，正費率空方收；
    永續週報酬與現貨差 > 20 個百分點者列出（疑似對錯幣）；當週湊不滿 6 檔 ⇒ 該週不算，第一個湊滿的週起報。多空 ＝ 多方淨報酬 ＋ 空方報酬 − 空方成本（每週全數重估，換手同 ⑥）。
"""
from __future__ import annotations

import argparse
import json
import math
import os

import numpy as np
import pandas as pd

from .researchC19_prep import DAY, EX

HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "resultsC19"); DATA = os.path.expanduser("~/c19data/20261226")
SWAP = {"BNXUSDT": "2023-02-22", "BTCSTUSDT": "2021-03-19", "COCOSUSDT": "2021-01-23", "SUNUSDT": "2021-06-18"}
LEV = json.load(open(os.path.join(OUT, "prep", "summary.json"), encoding="utf-8"))["補入的歷史槓桿代幣"]
NTOP, NUNI = 6, 30


def dn(s):
    return int(pd.Timestamp(s).value // 10**9 // 86400)


LAST = dn("2026-12-25")


def load():
    L = json.load(open(f"{DATA}/list.json")); base = {s: b for s, (b, _) in L["info"].items()}; base.update({s: s[:-4] for s in L["vision"] if s not in base})
    drop = {b for v in EX.values() for b in v.split()} | set(LEV); K, stock = [], []
    for s in sorted(base):
        if base[s] in drop:
            continue
        d = pd.read_csv(f"{DATA}/k/{s}.csv"); t = d["open_time"].to_numpy() // DAY
        if base[s].endswith("B") and t[0] >= dn("2026-06-01"):
            stock.append(s); continue
        cut = set(np.flatnonzero(np.diff(t) >= 8) + 1)
        if s in SWAP:
            cut.add(int(np.flatnonzero(t == dn(SWAP[s]))[0]))
        for n, ix in enumerate(np.split(np.arange(len(t)), sorted(cut))):
            K.append({"s": s, "n": n, "t": t[ix], **{c: d[c].to_numpy(float)[ix] for c in ("open", "close")}, "q": d["quote_volume"].to_numpy(float)[ix], "dead": bool(t[ix[-1]] < LAST)})
    return K, stock


def weeks(K):
    """每週：母體（段編號）、1～4 週訊號、開到開報酬、是否中途中斷、每日收盤相對開盤。"""
    W, cnt = [], {"週一沒有K": 0, "下週一缺K（段還在）": 0, "持有中中斷": []}
    for T in pd.date_range("2019-01-07", "2026-12-14", freq="W-MON"):
        t0 = dn(T); c = []
        for k, z in enumerate(K):
            t = z["t"]
            if not (t[0] <= t0 - 1 <= t[-1]):
                continue
            i = int(np.searchsorted(t, t0 - 1))
            if t[i] == t0 - 1 and i >= 27:
                c.append((-z["q"][i - 27:i + 1].sum(), z["s"], k, i))
        c = sorted(c)[:NUNI]; c.sort(key=lambda x: x[1]); u = np.array([x[2] for x in c]); sig = np.full((4, len(c)), np.nan); r = np.zeros(len(c)); end = np.zeros(len(c), bool); ok = np.ones(len(c), bool); P = np.ones((len(c), 7))
        for j, (_, s, k, i) in enumerate(c):
            z = K[k]; t = z["t"]
            for w in range(1, 5):
                if i - 7 * w >= 0:
                    sig[w - 1, j] = z["close"][i] / z["close"][i - 7 * w] - 1
            if i + 1 >= len(t) or t[i + 1] != t0:
                ok[j] = False; cnt["週一沒有K"] += 1; continue
            o = z["open"][i + 1]; e = int(np.searchsorted(t, t0 + 7))
            if e < len(t) and t[e] == t0 + 7:
                r[j] = z["open"][e] / o - 1
            else:
                r[j] = z["close"][e - 1] / o - 1
                if e >= len(t):
                    end[j] = True; cnt["持有中中斷"].append((str(T.date()), s))
                else:
                    cnt["下週一缺K（段還在）"] += 1
            for d in range(7):
                P[j, d] = z["close"][int(np.searchsorted(t, t0 + d, side="right")) - 1] / o
        W.append({"T": str(T.date()), "u": u, "sig": sig, "r": r, "end": end, "ok": ok, "P": P})
    return W, cnt


def top(sig, m=NTOP):
    """最強 m 檔的位置（母體已依交易對字母序；NaN 不排）。"""
    v = np.where(np.isnan(sig), -np.inf, sig); o = np.lexsort((np.arange(len(v)), -v))[:m]; return o[np.isfinite(v[o])]


def book(W, nk, target, fee):
    """target(週序) → (D, 母體檔數) 權重；回 (D, 週) 淨、毛、換手。"""
    D = target(0).shape[0]; dr = np.zeros((D, nk)); net = np.zeros((D, len(W))); gro = net.copy(); trn = net.copy()
    for w, z in enumerate(W):
        g = target(w) * z["ok"]; full = np.zeros((D, nk)); full[:, z["u"]] = g
        tv = np.abs(full - dr).sum(1); rr = (g * z["r"]).sum(1); sell = (g * (1 + z["r"]) * z["end"]).sum(1)
        gro[:, w] = rr; trn[:, w] = tv; net[:, w] = (1 - fee * tv) * (1 + rr - fee * sell) - 1
        a = np.zeros((D, nk)); a[:, z["u"]] = g * (1 + z["r"]) * ~z["end"]; dr = a / (1 + rr)[:, None]
    return net, gro, trn


def nw(x, lag=4):
    x = np.asarray(x, float); n = len(x); e = x - x.mean(); s = e @ e / n + 2 * sum((1 - k / (lag + 1)) * (e[k:] @ e[:-k]) / n for k in range(1, lag + 1)); se = math.sqrt(s / n)
    t = x.mean() / se; return {"平均": x.mean(), "se": se, "t": t, "95%": [x.mean() - 1.96 * se, x.mean() + 1.96 * se], "p（雙尾）": math.erfc(abs(t) / math.sqrt(2))}


def boot(x, seed=20261226, B=10000, L=4):
    x = np.asarray(x, float); n = len(x); m = -(-n // L); st = np.random.default_rng(seed).integers(0, n - L + 1, (B, m)); ix = (st[:, :, None] + np.arange(L)).reshape(B, -1)[:, :n]
    return [float(v) for v in np.percentile(x[ix].mean(1), [2.5, 97.5])]


def daily(W, g, net):
    """每日收盤淨值（週內 1−成本 在週一扣）與單幣最大權重。"""
    v, eq, mx = 1.0, [1.0], 0.0
    for w, z in enumerate(W):
        a = g[w] * z["ok"]; cash = 1 - a.sum(); f = (1 + net[w]) / (1 + (a * z["r"]).sum())
        for d in range(7):
            p = a * z["P"][:, d]; tot = cash + p.sum(); eq.append(v * f * tot); mx = max(mx, float((p / tot).max()))
        v *= 1 + net[w]; eq.append(v)
    e = np.array(eq); return float((e / np.maximum.accumulate(e) - 1).min()), mx


def ann(x):
    return float(np.prod(1 + np.asarray(x)) ** (365 / 7 / len(x)) - 1)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--annex", action="store_true"); a = ap.parse_args(); K, stock = load(); W, cnt = weeks(K); nk = len(K); n = len(W); T = np.array([z["T"] for z in W])
    if a.annex:
        from .researchC19_annex import run
        return run(K, W, T)
    M0 = pd.read_csv(os.path.join(OUT, "prep", "members.csv.gz")); pre = {w: set(d["對"]) for w, d in M0.groupby("週一")}
    diff = {z["T"]: sorted({K[k]["s"] for k in z["u"]} ^ pre[z["T"]]) for z in W}; diff = {k: v for k, v in diff.items() if v}

    def tg(l):
        def f(w):
            z = W[w]; g = np.zeros((1, len(z["u"]))); g[0, top(z["sig"][l - 1])] = 1 / NTOP; return g
        return f
    ew = lambda w: np.full((1, len(W[w]["u"])), 1 / len(W[w]["u"])); early = T <= "2023-12-31"; S = {}; series = {"週一": T}
    for fee, fn in ((.001, "0.10%"), (.0005, "0.05%"), (.002, "0.20%"), (0.0, "0%")):
        c = book(W, nk, ew, fee)
        for l in (3, 1, 2, 4):
            m = book(W, nk, tg(l), fee); x = (m[0] - c[0])[0]
            S[f"{l}週_{fn}"] = {"平均週超額": float(x.mean()), "NW": nw(x), "整塊重抽95%": boot(x), "2019-2023": nw(x[early]), "2024起": nw(x[~early]), "主臂年化": ann(m[0][0]), "對照年化": ann(c[0][0]), "主臂週換手": float(m[2][0].mean()), "對照週換手": float(c[2][0].mean())}
            if l == 3:
                series[f"主臂淨_{fn}"], series[f"對照淨_{fn}"] = m[0][0], c[0][0]
    rng = np.random.default_rng(20261227); PK = []
    for z in W:
        q = np.argsort(rng.random((1000, len(z["u"]))), axis=1)[:, :NTOP]; g = np.zeros((1000, len(z["u"]))); np.put_along_axis(g, q, 1 / NTOP, axis=1); PK.append(g)
    fk = {}
    for fee, fn in ((.001, "0.10%"), (0.0, "0%")):
        x = (book(W, nk, lambda w: PK[w], fee)[0] - book(W, nk, ew, fee)[0]).mean(1); real = S[f"3週_{fn}"]["平均週超額"]
        fk[fn] = {"真實": real, "假訊號中位": float(np.median(x)), "假訊號95%": float(np.percentile(x, 95)), "真實百分位": float((x < real).mean() * 100)}
    g3 = [tg(3)(w)[0] for w in range(n)]; gc = [ew(w)[0] for w in range(n)]; mdd, mx = daily(W, g3, series["主臂淨_0.10%"]); mddc, _ = daily(W, gc, series["對照淨_0.10%"])
    con = np.array([[(g * z["r"])[[K[k]["dead"] == b for k in z["u"]]].sum() for b in (True, False)] for g, z in zip(g3, W)]); dead_pick = sum(int(K[k]["dead"]) for g, z in zip(g3, W) for k in z["u"][g > 0])
    m = S["3週_0.10%"]; two = m["2019-2023"]["平均"] > 0 and m["2024起"]["平均"] > 0; f95 = fk["0.10%"]["真實"] > fk["0.10%"]["假訊號95%"]
    J = {"①95%區間不含0且為正": bool(m["整塊重抽95%"][0] > 0), "②兩段同為正": bool(two), "③高於假訊號95百分位": bool(f95)}; J["合格"] = all(J.values())
    J["試單級"] = {"t>2（NW）": bool(m["NW"]["t"] > 2), "過假訊號組": bool(f95), "成本加倍仍為正": bool(S["3週_0.20%"]["平均週超額"] > 0), "2024起同號（正）": bool(m["2024起"]["平均"] > 0)}
    R = {"登錄": "PREREGC19 v2 1d22842d62359194；seq562、seq563", "週數": n, "期間": [T[0], T[-1]], "計數": cnt, "母體與盤點版不同的週數": len(diff), "母體不足30檔的週": int(sum(len(z["u"]) < 30 for z in W)), "排除的股票代幣": stock, "切開的換幣日": SWAP,
         "判定": J, "格": S, "假訊號組": fk, "主臂最大回落（每日收盤）": mdd, "對照最大回落": mddc, "主臂單幣最大權重": mx, "下市幣": {"主臂選到的檔週": dead_pick, "全部檔週": n * NTOP, "算術貢獻和": float(con[:, 0].sum()), "其他幣貢獻和": float(con[:, 1].sum())}, "母體幣段數": len({k for z in W for k in z["u"]}), "其中後來下市或切開": len({k for z in W for k in z["u"] if K[k]["dead"]})}
    json.dump(R, open(f"{OUT}/summary.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1); pd.DataFrame(series).to_csv(f"{OUT}/weekly_returns.csv", index=False)
    pd.DataFrame([{"週一": z["T"], "母體": " ".join(K[k]["s"] for k in z["u"]), "主臂": " ".join(K[k]["s"] for k in z["u"][g > 0])} for z, g in zip(W, g3)]).to_csv(f"{OUT}/picks.csv.gz", index=False)
    print(json.dumps({k: v for k, v in R.items() if k not in ("格", "排除的股票代幣")}, ensure_ascii=False, indent=1)); print("股票代幣", len(stock), "母體不同的前幾週", list(diff.items())[:8])
    for k, v in S.items():
        print(k, "週超額 %.4f%% t=%.2f NW95[%.3f,%.3f]%% 重抽[%.3f,%.3f]%%｜前段 %.3f%% 後段 %.3f%%｜年化 主 %.1f%% 對照 %.1f%% 換手 %.2f/%.2f" % (v["平均週超額"] * 100, v["NW"]["t"], *[x * 100 for x in v["NW"]["95%"]], *[x * 100 for x in v["整塊重抽95%"]], v["2019-2023"]["平均"] * 100, v["2024起"]["平均"] * 100, v["主臂年化"] * 100, v["對照年化"] * 100, v["主臂週換手"], v["對照週換手"]))


if __name__ == "__main__":
    main()
