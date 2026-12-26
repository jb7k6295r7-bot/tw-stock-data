# -*- coding: utf-8 -*-
"""PREREGC19 v2（加密策略線，全檔 sha 1d22842d62359194；裁定 seq562 發號）資料盤點與頻率表。回測線，2026-12-26。
⛔ 不含任何策略報酬；只列檔數、切開次數、下市幣、排除清單，以及「疑似換幣造成的跳價」（資料品質，不分策略）。

    ~/tw-p16/.venv/bin/python -m backtest.researchC19_prep [--data ~/c19data/20261226]

資料：幣安公開行情 data-api.binance.vision klines 1d（UTC），到 2026-12-25；名單 ＝ exchangeInfo ∪ data.binance.vision 月檔目錄。原始檔只存本機、不進 repo。
讀法：①「連續 7 天以上沒有日 K」＝ 相鄰兩根開盤時間差 ≥ 8 天（中間缺 ≥7 根）⇒ 切成新幣；上市不滿 28 根以切開後那一段算。
②每週一 T：訊號日 ＝ T−1（週日）；該段在訊號日要有日 K、訊號日往回 28 根都在同一段。③成交額 ＝ quote asset volume 28 根合計，同分交易對字母序。
④下市 ＝ 段的最後一根早於 2026-12-25。
"""
from __future__ import annotations

import argparse
import json
import os
import re

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "resultsC19", "prep")
EX = {"穩定幣": "USDC TUSD BUSD USDP PAX DAI FDUSD USDS USDSB USDE SUSD UST USTC XUSD USD1 BFUSD RLUSD U AEUR EURI", "法幣": "EUR GBP AUD",
      "包裝與質押憑證": "WBTC WBETH BETH BNSOL", "黃金代幣": "PAXG XAUT", "槓桿代幣": "BULL BEAR ETHBULL ETHBEAR EOSBULL EOSBEAR XRPBULL XRPBEAR BNBBULL BNBBEAR"}
DAY = 86_400_000


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--data", default="~/c19data/20261226"); a = ap.parse_args(); os.makedirs(OUT, exist_ok=True)
    D = os.path.expanduser(a.data); L = json.load(open(f"{D}/list.json")); info = json.load(open(f"{D}/exchangeInfo.json"))["symbols"]
    base = {s: b for s, (b, _) in L["info"].items()}; base.update({s: s[:-4] for s in L["vision"] if s not in base})
    ex = {b: k for k, v in EX.items() for b in v.split()}
    seg, zero, jump, empty = [], [], [], []
    K = {}
    for s in sorted(base):
        p = f"{D}/k/{s}.csv"
        d = pd.read_csv(p) if os.path.exists(p) else pd.DataFrame()
        if not len(d):
            empty.append(s); continue
        t = d["open_time"].to_numpy() // DAY; assert (np.diff(t) > 0).all(), s
        gap = np.diff(t); cut = np.flatnonzero(gap >= 8) + 1; ids = np.split(np.arange(len(t)), cut)
        c = d["close"].to_numpy(float); o = d["open"].to_numpy(float); r = c[1:] / c[:-1]
        for j in np.flatnonzero((r > 5) | (r < 0.2)):
            jump.append({"對": s, "日": str(pd.Timestamp(int(t[j + 1]), unit="D").date()), "前收": c[j], "當日開": o[j + 1], "當日收": c[j + 1], "倍數": r[j], "中間缺天": int(gap[j]) - 1, "已切開": bool(gap[j] >= 8)})
        for n, ix in enumerate(ids):
            seg.append({"對": s, "幣": base[s], "段": n, "起": int(t[ix[0]]), "迄": int(t[ix[-1]]), "根數": len(ix), "缺1到6天": int(sum(1 for x in np.diff(t[ix]) if x > 1)), "零成交根": int((d["quote_volume"].to_numpy(float)[ix] == 0).sum())})
            K[(s, n)] = (t[ix], d["quote_volume"].to_numpy(float)[ix])
    SG = pd.DataFrame(seg); last = int(pd.Timestamp("2026-12-25").value // 10**9 // 86400); SG["排除"] = SG["幣"].map(ex).fillna("")
    susp = sorted({b for b in base.values() if re.search(r"(UP|DOWN|BULL|BEAR)$", b) and b not in ex})
    lev = [b for b in susp if re.fullmatch(r"(BTC|ETH|ADA|LINK|BNB|XTZ|DOT|EOS|LTC|TRX|XRP|FIL|YFI|BCH|UNI|SXP|AAVE|SUSHI|XLM|1INCH)(UP|DOWN)", b)]
    stock = sorted({q["baseAsset"] for q in info if q["quoteAsset"] == "USDT" and q["baseAsset"].endswith("B") and len(q["baseAsset"]) > 3})
    W = pd.date_range("2019-01-07", "2026-12-21", freq="W-MON"); rows, mem = [], []
    drop = set(ex) | set(lev)
    for T in W:
        s0 = int(T.value // 10**9 // 86400) - 1; cand = []
        for (s, n), (t, q) in K.items():
            if base[s] in drop or not (t[0] <= s0 <= t[-1]):
                continue
            i = int(np.searchsorted(t, s0))
            if t[i] != s0 or i < 27:
                continue
            cand.append((-q[i - 27:i + 1].sum(), s, n, i))
        cand.sort(); top = cand[:30]
        nomon = sum(1 for _, s, n, i in top if i + 1 >= len(K[(s, n)][0]) or K[(s, n)][0][i + 1] != s0 + 1)
        endw = [s for _, s, n, i in top if K[(s, n)][0][-1] < min(s0 + 8, last)]
        dead = [s for _, s, n, i in top if K[(s, n)][0][-1] < last]
        rows.append({"週一": str(T.date()), "合格幣數": len(cand), "母體檔數": len(top), "週一沒有日K": nomon, "一週內下市或中斷": len(endw), "後來下市的幣": len(dead), "第30名28日成交額": -top[-1][0], "一週內下市名單": " ".join(endw)})
        mem += [(str(T.date()), k + 1, s, n) for k, (_, s, n, _) in enumerate(top)]
    R = pd.DataFrame(rows); M = pd.DataFrame(mem, columns=["週一", "名次", "對", "段"]); R["年"] = R["週一"].str[:4]
    M["幣"] = M["對"].map(base); inn = set(zip(M["對"], M["段"]))
    SG["進過母體"] = [(s, n) in inn for s, n in zip(SG["對"], SG["段"])]
    J = pd.DataFrame(jump); J["進過母體"] = [s in set(M["對"]) for s in J["對"]]
    Y = R.groupby("年").agg(週數=("週一", "size"), 合格幣數最少=("合格幣數", "min"), 合格幣數中位=("合格幣數", "median"), 母體不足30的週=("母體檔數", lambda x: int((x < 30).sum())), 週一沒有日K=("週一沒有日K", "sum"), 一週內下市或中斷=("一週內下市或中斷", "sum"), 後來下市幣平均檔數=("後來下市的幣", "mean")).reset_index()
    Msg = M.groupby(["對", "段"]).size(); sm = {
        "交易對": len(base), "交易中": sum(v[1] == "TRADING" for v in L["info"].values()), "已下市 BREAK": sum(v[1] == "BREAK" for v in L["info"].values()), "只在月檔目錄": sorted(set(L["vision"]) - set(L["info"])), "沒有任何日K": empty,
        "切開（≥7 天沒有日K）次數": int((SG["段"] > 0).sum()), "切開的對": sorted(set(SG[SG["段"] > 0]["對"])), "其中進過母體的對": sorted({s for s in SG[SG["段"] > 0]["對"] if s in set(M["對"])}),
        "補入的歷史槓桿代幣": lev, "字尾像槓桿但不排除": [b for b in susp if b not in lev], "字尾 B 的 USDT 對（疑似股票代幣，登錄沒列）": stock,
        "其中進過母體": sorted(set(M["幣"]) & set(stock)), "週數": len(R), "進過母體的幣（段）": int(len(Msg)), "其中後來下市": int(sum(K[k][0][-1] < last for k in Msg.index)), "進過母體且有缺1到6天": SG[SG["進過母體"] & (SG["缺1到6天"] > 0)]["對"].tolist(), "進過母體且有零成交根": SG[SG["進過母體"] & (SG["零成交根"] > 0)]["對"].tolist(),
        "登錄排除清單中庫裡沒有的": sorted(set(ex) - set(base.values()))}
    for c in ("起", "迄"):
        SG[c] = [str(pd.Timestamp(int(x), unit="D").date()) for x in SG[c]]
    SG.to_csv(f"{OUT}/segments.csv", index=False); R.drop(columns="年").to_csv(f"{OUT}/weekly.csv", index=False); Y.to_csv(f"{OUT}/yearly.csv", index=False); M.drop(columns="幣").to_csv(f"{OUT}/members.csv.gz", index=False); J.to_csv(f"{OUT}/jumps.csv", index=False)
    json.dump(sm, open(f"{OUT}/summary.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    pd.set_option("display.width", 250); print(json.dumps(sm, ensure_ascii=False)); print(Y.round(1).to_string()); print(J[J["進過母體"]].to_string()); print(R[R["一週內下市或中斷"] > 0][["週一", "一週內下市名單"]].to_string())


if __name__ == "__main__":
    main()
