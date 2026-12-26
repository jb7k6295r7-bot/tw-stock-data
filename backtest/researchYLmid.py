# -*- coding: utf-8 -*-
"""接 researchYLfeat：同一批 567 筆，第 60～120 日中間發生什麼（使用者 2026-12-26 追問；⛔ 描述、不判、不計 N）。回測線。

    cd ~/tw-p17 && PYTHONPATH=~/tw-p17 ~/tw-p16/.venv/bin/python -m backtest.researchYLmid

═══ 讀法（⭐ 看結果前寫死）═══
 最後漲／跌 ＝ 第 60 日收盤到第 120 日收盤 ＞0／≤0（同前一件）。檢查點 ＝ 第 70、80、90、100、110 根。
 ① 路徑：各檢查點兩組的累計漲幅中位、當時已在第 60 日價之上的比例；當時在上／在下的，最後上漲的比例、剩下天數的報酬。
 ② 中途狀態（主看第 90 日，另附 75、105）：第 60 日到檢查點之間的變化。對兩個結果各比一次：(a) 最後漲跌（⚠ 含已經走掉的那段，不是預測）；(b) 檢查點到第 120 日剩下的漲跌。
 ③ 營收公布：60～120 日間每一次新月營收，創 24 月新高或沒有 ⇒ 從公布可用日收盤到第 120 日的報酬（剩不到 5 根不算）。
 AUC、洗牌、最大值檢定同前一件（同月內比，5,000 次）。"""
from __future__ import annotations

import json
import os
from multiprocessing import Pool

import numpy as np
import pandas as pd

from . import data as D
from .researchYLfeat import FD, OUT, mrank, strat

LAB = {"p": "這段漲幅", "hi": "離這段最高收盤", "dd": "這段最深回落", "b20": "離 20 日均線", "b60": "離 60 日均線", "new250": "這段創一年新高", "vr": "這段均量÷前 60 日均量", "vol": "這段波動", "lu": "漲停次數", "ld": "跌停次數", "f": "外資買超占股本", "t": "投信買超占股本", "m": "融資增減占股本", "big4": "400 張大戶變化", "ppl": "股東人數變化", "rn": "新營收創高次數", "r0": "最新營收沒創高", "yoy": "最新營收年增率", "dyoy": "年增率比第 60 日變化", "att": "列注意次數"}
_W: dict = {}
KS = (75, 90, 105)


def one(a):
    sid, rows = a; D.DATA = FD; cal = D.load_calendar(); n = len(cal); st = D.load_stock(sid, _W["mk"].get(sid, "twse"), cal); df = st.df; C = df["close"].ffill().to_numpy(float); tix = np.flatnonzero(df["traded"].to_numpy(bool)); am = pd.to_numeric(df["amount"], errors="coerce").fillna(0).to_numpy(float); ret = np.r_[np.nan, C[1:] / C[:-1] - 1]
    def al(k, c, fill=None):
        p = f"{FD}/{k}/{sid}.csv"
        if not os.path.exists(p): return np.full(n, np.nan)
        s = pd.read_csv(p, usecols=["date", c]).drop_duplicates("date").set_index("date")[c]; s.index = pd.to_datetime(s.index); s = pd.to_numeric(s, errors="coerce").reindex(cal); return (s.fillna(fill) if fill is not None else s.ffill(limit=5)).to_numpy(float)
    fo, tr, mb = al("stocks_inst", "foreign", 0), al("stocks_inst", "trust", 0), al("stocks_margin", "m_balance"); sh = al("stocks", "shares"); sh = pd.Series(sh).where(lambda x: x > 0).ffill().to_numpy(); rv = _W["rev"][sid]; td = _W["td"].get(sid); at = _W["att"].get(sid, []); av = _W["av"]; out, ev = [], []
    nh = lambda i: bool(i >= 24 and rv[i] >= np.nanmax(rv[i - 24:i])); Y = lambda i: rv[i] / rv[i - 12] - 1 if rv[i - 12] > 0 else np.nan
    for r in rows:
        x, e = int(cal.get_loc(r["x60d"])), int(np.searchsorted(tix, cal.get_loc(r["ed"]))); y = int(tix[e + 119]); f = {"sid": sid, "x60d": r["x60d"], "r2": r["r2"]}; assert abs(C[y] / C[x] - 1 - r["r2"]) < 1e-9; kl = max(i for i, s in av.items() if s <= x)
        for k in (70, 80, 90, 100, 110): z = int(tix[e + k - 1]); f[f"c{k}"] = C[z] / C[x] - 1; f[f"rest{k}"] = C[y] / C[z] - 1
        for k in KS:
            z = int(tix[e + k - 1]); w = C[x:z + 1]; g = {"p": C[z] / C[x] - 1, "hi": C[z] / w.max() - 1, "dd": (w / np.maximum.accumulate(w) - 1).min(), "b20": C[z] / C[z - 19:z + 1].mean() - 1, "b60": C[z] / C[z - 59:z + 1].mean() - 1, "new250": float(w[1:].max() >= C[max(0, x - 249):x + 1].max()), "vr": am[x + 1:z + 1].mean() / am[x - 59:x + 1].mean(), "vol": np.nanstd(ret[x + 1:z + 1]), "lu": float((ret[x + 1:z + 1] > .095).sum()), "ld": float((ret[x + 1:z + 1] < -.095).sum()), "f": fo[x + 1:z + 1].sum() / sh[z], "t": tr[x + 1:z + 1].sum() / sh[z], "m": (mb[z] - mb[x]) * 1000 / sh[z], "att": float(sum(cal[x] < u <= cal[z] for u in at))}
            new = [i for i, s in av.items() if x < s <= z and i < len(rv) and np.isfinite(rv[i])]
            if new: g["rn"] = float(sum(map(nh, new))); g["r0"] = float(not nh(new[-1])); g["yoy"] = Y(new[-1]); g["dyoy"] = Y(new[-1]) - Y(kl)
            if td is not None:
                a, b = td[td.date < cal[x]], td[td.date < cal[z]]
                if len(a) and len(b) and (cal[x] - a.date.iloc[-1]).days <= 15 and (cal[z] - b.date.iloc[-1]).days <= 15: g["big4"] = b.b4.iloc[-1] - a.b4.iloc[-1]; g["ppl"] = b.ppl.iloc[-1] / a.ppl.iloc[-1] - 1
            f.update({f"{q}_{k}": v for q, v in g.items()}); f[f"left{k}"] = C[y] / C[z] - 1
        out.append(f)
        for j, i in enumerate([i for i, s in av.items() if x < s <= y and i < len(rv) and np.isfinite(rv[i])]):
            s = av[i]
            if ((tix > s) & (tix <= y)).sum() >= 5: ev.append({"sid": sid, "d": str(cal[s])[:10], "nh": nh(i), "nth": j + 1, "sofar": C[s] / C[x] - 1, "left": C[y] / C[s] - 1, "left_mkt": _W["mc"][y] / _W["mc"][s] - 1, "n5": C[min(s + 5, y)] / C[s] - 1})
    return out, ev


def build():
    D.DATA = FD
    from . import research34 as R34
    R = pd.read_csv(f"{OUT}/rows.csv.gz", dtype={"sid": str}); R = R[R.r2.notna()]; ids = set(R.sid); rev, _, _ = R34.load_revenue(); cal = D.load_calendar(); per = list(rev.index); d10, d15 = R34.rebalance_dates(per, cal, 10), R34.rebalance_dates(per, cal, 15); av = {}
    for k, p in enumerate(per):
        v = (d15 if p >= "2026-01" else d10).get(p)
        if v: av[k] = v[0]
    td = []
    for yr in range(2017, 2027):
        t = pd.read_parquet(f"{FD}/tdcc_hist/{yr}.parquet", columns=["date", "stock_id", "level", "people", "pct"], filters=[("stock_id", "in", sorted(ids)), ("level", "in", [12, 13, 14, 15, 17])]); t["date"] = pd.to_datetime(t["date"]); t["pct"] = t["pct"].astype(float); td.append(pd.DataFrame({"b4": t[t.level < 17].groupby(["stock_id", "date"]).pct.sum(), "ppl": t[t.level == 17].groupby(["stock_id", "date"]).people.sum()}))
    td = pd.concat(td).reset_index(); td = td[td.ppl > 0]; at = pd.read_csv(f"{FD}/meta/attention.csv", dtype=str); at = at[at.stock_id.isin(ids)]
    _W.update(mk=pd.read_csv(f"{FD}/meta/stocks.csv", dtype=str).set_index("stock_id")["market"].to_dict(), rev={s: rev[s].to_numpy(float) for s in ids}, av=av, td={s: g.sort_values("date") for s, g in td.groupby("stock_id")}, att={s: sorted(set(pd.to_datetime(g.date))) for s, g in at.groupby("stock_id")}, mc=D.load_stock("0050", "twse", cal).df["close"].ffill().to_numpy(float))
    with Pool(3) as p: Z = p.map(one, [(s, g.to_dict("records")) for s, g in R.groupby("sid")], chunksize=8)
    return pd.DataFrame([u for a, _ in Z for u in a]), pd.DataFrame([u for _, b in Z for u in b])


def main():
    F, E = build(); F.to_csv(f"{OUT}/mid_rows.csv.gz", index=False); E.to_csv(f"{OUT}/mid_rev_events.csv.gz", index=False); up = (F.r2 > 0).to_numpy(); mon = F.x60d.str[:7].to_numpy(); J = {"筆": len(F)}
    print("① 路徑"); P = []
    for k in (70, 80, 90, 100, 110): c, s = F[f"c{k}"], F[f"rest{k}"]; a = c > 0; P.append({"第幾日": k, "漲組中位": c[up].median(), "跌組中位": c[~up].median(), "漲組在上": a[up].mean(), "跌組在上": a[~up].mean(), "在上筆": int(a.sum()), "在上→最後漲": up[a].mean(), "在下→最後漲": up[~a].mean(), "在上 剩下平均": s[a].mean(), "在上 剩下中位": s[a].median(), "在上 剩下漲比": (s[a] > 0).mean(), "在下 剩下平均": s[~a].mean(), "在下 剩下中位": s[~a].median(), "在下 剩下漲比": (s[~a] > 0).mean()})
    P = pd.DataFrame(P); print(P.round(3).T.to_string()); J["路徑"] = P.to_dict("records"); rng = np.random.default_rng(20261226); order = np.argsort(mon, kind="stable"); fm = pd.factorize(mon, sort=True)[0]; TT = []
    for k in KS:
        RM = np.column_stack([mrank(F[f"{q}_{k}"].to_numpy(float), mon) for q in LAB]); L = (F[f"left{k}"] > 0).to_numpy(); T = pd.DataFrame({"檢查點": k, "項目": list(LAB.values()), "有值": [int(F[f"{q}_{k}"].notna().sum()) for q in LAB], "漲組中位": [F.loc[up, f"{q}_{k}"].median() for q in LAB], "跌組中位": [F.loc[~up, f"{q}_{k}"].median() for q in LAB], "漲組平均": [F.loc[up, f"{q}_{k}"].mean() for q in LAB], "跌組平均": [F.loc[~up, f"{q}_{k}"].mean() for q in LAB]})
        for nm, y in (("最後", up), ("剩下", L)):
            q = np.empty((5000, len(y)), bool); q[:, order] = y[np.argsort(rng.random((5000, len(y))) + fm, axis=1)]; ob = strat(RM, y[None], mon)[0]; mx = np.abs(strat(RM, q, mon) - .5).max(1); T[f"{nm}AUC"] = ob; T[f"{nm}最大值p"] = [(mx >= abs(o - .5)).mean() for o in ob]
            hl = []
            for c in LAB:
                v = F[f"{c}_{k}"].to_numpy(float); a, b = np.nanpercentile(v, [100 / 3, 200 / 3]); few = len(np.unique(v[np.isfinite(v)])) <= 5 or a == b; H, W = (v > np.nanmin(v), v == np.nanmin(v)) if few else (v >= b, v <= a); hl.append((y[H].mean(), y[W].mean(), int(H.sum()), int(W.sum())))
            T[f"{nm}高組漲比"], T[f"{nm}低組漲比"] = [h[0] for h in hl], [h[1] for h in hl]
        T["高組筆"], T["低組筆"] = [h[2] for h in hl], [h[3] for h in hl]; TT.append(T)
    T = pd.concat(TT); T.to_csv(f"{OUT}/mid_table.csv", index=False); pd.set_option("display.width", 260); pd.set_option("display.max_columns", 30); pd.set_option("display.unicode.east_asian_width", True); print(T.round(3).to_string(index=False))
    print("③ 營收公布"); E["m"] = E.d.str[:7]; g = E.groupby("nh"); S = g.agg(筆=("left", "size"), 公布前累計中位=("sofar", "median"), 公布後5日平均=("n5", "mean"), 剩下平均=("left", "mean"), 剩下中位=("left", "median"), 剩下漲比=("left", lambda v: (v > 0).mean()), 同期0050=("left_mkt", "mean")); print(S.round(4).to_string()); print(E[E.nth == 1].groupby("nh").agg(筆=("left", "size"), 剩下平均=("left", "mean"), 剩下中位=("left", "median"), 剩下漲比=("left", lambda v: (v > 0).mean())).round(4).to_string())
    pv = E.groupby(["m", "nh"]).left.mean().unstack().dropna(); d = pv[True] - pv[False]; se = d.std(ddof=1) / len(d) ** .5; J["營收"] = {"表": S.reset_index().to_dict("records"), "同月差": [len(d), float(d.mean()), float(d.mean() - 1.96 * se), float(d.mean() + 1.96 * se)]}; print("同月差（創高−沒創高）", J["營收"]["同月差"]); json.dump(J, open(f"{OUT}/mid_summary.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=float)


if __name__ == "__main__":
    main()
