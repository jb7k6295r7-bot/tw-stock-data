# -*- coding: utf-8 -*-
"""USREG-B19（登錄 seq1 sha 0ca8f35f1d99c535；裁定 seq554 §二）第六節件數表。⛔ 不算、不印任何訊號後報酬。
用法：python <本檔> <us-stock-data commit> <世界檔夾> <輸出夾> <item202.csv> <sic.csv｜gics（只供報差額）>
讀法（看數字前寫死）：當天成分（500 或 400）、當天有效 K 棒；60 日均線與 20 日報酬用往前補值的還原收盤（^SP500TR 同窗）；前 250 日最高不含當天、有效 ≥200；回看窗內有斷點 ⇒ 不判。
事件＝前一日可判且不成立、當天成立；離上一個計入的事件 ≤60 個交易日 ⇒ 不計。季營收：first_filed 次一交易日起可用；最近一季＝已可用裡季底日最新的一季；去年同季＝季底差 350～380 天、前一季＝差 75～105 天；六季都要有、去年同季 >0；季底離當天 >200 天 ⇒ 太舊、不判。公司對應用當天所屬指數的 cik 分段。
③：8-K Item 2.02（資料庫 item202.csv，連 lists 一起接；8-K/A 不用），同一會計季（季底次日～下一季底）取最早一份；季底用季營收檔的季底，缺的每 91 天補一個；完全沒有季底 ⇒ 45 天內算同一季。
  收件時刻美東 16:00 前 ⇒ 第 0 日＝當天（非交易日 ⇒ 次一交易日），之後 ⇒ 次一交易日。反應＝第 −1 日收盤到第 +1 日收盤減 ^SP500TR，兩端都要有成交、中間沒有斷點。比較池＝第 +1 日落在 (t−365 天, t]、第 0 日在成分內、非銀行保險。③成立＝反應 ≥ 池的第 80 百分位。
  第 0、+1 日 ⇒「公布當下，已失效」；距上次公布 >120 天 ⇒「該季找不到 2.02」；反應算不出 ⇒「反應算不出」。這三種標籤都不算成立，件數分開報。
銀行保險：SIC 6020～6199、63xx（資料庫 sic.csv，sha c45c7586410eae10；用 ticker＋cik 接；SEC 只給現在值，沒有歷史）；FRC（SEC 沒給）、OZK、SBNY、CADE（查不到公司編號）手動算銀行。"""
import hashlib, io, os, subprocess, sys, json
import numpy as np, pandas as pd
C, W, OUT, K8, SICF = sys.argv[1:6]; os.makedirs(OUT, exist_ok=True); sys.path.insert(0, os.path.expanduser("~/tw-p17"))
from backtest import researchUSA4 as A4; A4.WORK = W
from backtest import researchUSC as K
A4.U.ROOT = os.path.expanduser("~/usdata/0b381d96e8_to20261130")
def rd(f, h=None): b = subprocess.run(["git", "-C", os.path.expanduser("~/us-stock-data"), "show", f"{C}:data/fundamentals/{f}.csv"], capture_output=True, check=True).stdout; assert h is None or hashlib.sha256(b).hexdigest()[:16] == h, f; return pd.read_csv(io.BytesIO(b), dtype=str, keep_default_na=False)
R = K.rworld(); Wd = R["Wd"]; cal = R["cal"]; ds = np.array([str(x)[:10] for x in cal]); tick = [str(x) for x in Wd["tick"]]; n = len(ds); m5, m4 = Wd["m5"], Wd["m4"]; mem = m5 | m4; ok = Wd["valid"]; F = Wd["CF"]; C0 = np.where(ok, Wd["C"], np.nan); B = np.asarray(R["B"], float); EPS = 1e-9
ma = pd.DataFrame(F).rolling(60, min_periods=60).mean().to_numpy(); r20 = np.full_like(F, np.nan); r20[20:] = F[20:] / F[:-20] - 1; b20 = np.r_[np.full(20, np.nan), B[20:] / B[:-20] - 1]; hi = pd.DataFrame(C0).shift(1).rolling(250, min_periods=200).max().to_numpy(); brk = pd.DataFrame(Wd["pb"].astype(float)).rolling(250, min_periods=1).sum().to_numpy() > 0
J = mem & ok & np.isfinite(hi) & np.isfinite(ma) & np.isfinite(r20) & ~brk; c1 = F > ma * (1 + EPS); c2 = r20 > b20[:, None] + EPS; c3 = F >= hi * .85 * (1 - EPS); X = J & c1 & c2 & c3
w0, w1 = int(np.searchsorted(ds, "2016-01-04")), int(np.searchsorted(ds, "2026-07-01")); FIN = ("bank", "thrift", "consumer finance", "mortgage finance", "insurance", "reinsurance"); sec = {}
def fin_gics(j, t): g, s = A4.sector_at(R["sec"], tick[j], int(np.datetime64(ds[t], "D").astype(np.int64))); s_ = (s or "").lower(); return g, s, (tick[j] in ("BK", "STT", "NTRS") or any(k in s_ for k in FIN) and "broker" not in s_ and "asset management" not in s_)
SIC = {} if SICF == "gics" else {(r.ticker, r.cik): r.sic for r in pd.read_csv(SICF, dtype=str, keep_default_na=False).itertuples()}; nosic = set()
def fin(j, t):
    g, s, bad = fin_gics(j, t)
    if SICF == "gics": return g, s, bad
    c = ckof(5 if m5[t, j] else 4, j, t); k = SIC.get((tick[j], c), "")
    if not k: nosic.add((tick[j], c)); return g, s, tick[j] in ("FRC", "OZK", "SBNY", "CADE")
    return g, f"SIC {k}", 6020 <= int(k) <= 6199 or 6300 <= int(k) <= 6399
Q = {5: rd("quarterly_revenue", "b6a7545644c4929c"), 4: rd("quarterly_revenue_sp400", "6dce0c9eb4f7203c")}; QD = {}
for g, d in Q.items():
    d["v"] = pd.to_numeric(d.value); d["pe"] = d.period_end.to_numpy("datetime64[D]").astype(int)
    for k, z in d.sort_values("first_filed").groupby(["ticker", "cik"]): QD[(g,) + k] = (z.first_filed.to_numpy(str), z.pe.to_numpy(), z.v.to_numpy())
CM = {}
for g, f in ((5, "cik_map"), (4, "cik_map_sp400")):
    for r in rd(f).itertuples():
        if r.cik: CM.setdefault((g, r.ticker), []).append((r.seg_from or "0", r.seg_to or "9", r.cik))
def label(j, t):
    g = 5 if m5[t, j] else 4; c = {c for a, b, c in CM.get((g, tick[j]), []) if a <= ds[t] < b}
    if len(c) != 1: return None, "找不到公司編號"
    z = QD.get((g, tick[j], c.pop()))
    if z is None: return None, "沒有季營收"
    u = z[0] < ds[t]; pe, v = z[1][u], z[2][u]; now = int(np.datetime64(ds[t], "D").astype(int))
    if not len(pe): return None, "沒有季營收"
    q = pe.max()
    if now - q > 200: return None, "最近一季太舊"
    def at(x, a, b): k = np.flatnonzero((x - pe >= a) & (x - pe <= b)); return int(k[0]) if len(k) else None
    s = [int(np.flatnonzero(pe == q)[0])]
    for _ in range(5):
        k = at(pe[s[-1]], 75, 105)
        if k is None: return None, "不足連續六季"
        s.append(k)
    a, b = at(pe[s[0]], 350, 380), at(pe[s[1]], 350, 380)
    if a is None or b is None: return None, "不足連續六季"
    if v[a] <= 0 or v[b] <= 0: return None, "去年同季≤0"
    return v[s[0]] / v[a] > v[s[1]] / v[b] + EPS, "可判"
I = pd.read_csv(K8, dtype=str, keep_default_na=False); assert hashlib.sha256(open(K8, "rb").read()).hexdigest()[:16] == "fb4ca4bed3737b53"; I = I[I.form == "8-K"]; I["d"] = I.accepted_at.str[:10]; I["late"] = I.accepted_at.str[11:16] >= "16:00"
KD = {k: (z.d.to_numpy(str), z.late.to_numpy(), z.cik.to_numpy(str), (z.is_pred == "1").to_numpy()) for g, w_ in ((5, "sp500"), (4, "sp400")) for k, z in ((((g, t)), z) for t, z in I[I.lists.str.contains(w_)].sort_values("accepted_at").groupby("ticker"))}
dn = np.array([int(np.datetime64(x, "D").astype(int)) for x in ds]); RX = {}; multi = [0, 0]; cpb = np.cumsum(Wd["pb"], 0)
def reacts(g, j, ck):
    k = (g, j, ck)
    if k in RX: return RX[k]
    out = []; z = KD.get((g, tick[j]))
    if z is not None:
        u = (z[2] == ck) | z[3]; dd, lt = z[0][u], z[1][u]; di = np.array([int(np.datetime64(x, "D").astype(int)) for x in dd]); q = QD.get((g, tick[j], ck)); seen = {}
        if q is not None and len(q[1]):
            e = sorted(set(q[1])); full = [e[0] - 91 * i for i in range(12, 0, -1)]
            for a, b in zip(e, e[1:] + [None]):
                full.append(a); x = a + 91
                while b is not None and b - x > 45: full.append(x); x += 91
            full += [e[-1] + 91 * i for i in range(1, 45)]; key = np.searchsorted(full, di, side="left")
        else:
            key = []; c = 0; p = -999
            for x in di:
                if x - p > 45: c += 1; p = x
                key.append(c)
        for i, kk in enumerate(key): seen.setdefault(int(kk), []).append(i)
        for kk, v in sorted(seen.items()):
            multi[0] += 1; multi[1] += len(v) > 1; i = v[0]; p = int(np.searchsorted(dn, di[i], side="right" if lt[i] else "left"))
            if not 1 <= p < n - 1: continue
            x = (F[p + 1, j] / F[p - 1, j] - 1) - (B[p + 1] / B[p - 1] - 1) if ok[p - 1, j] and ok[p + 1, j] and cpb[p + 1, j] == cpb[p - 1, j] else np.nan
            out.append((p, x))
    RX[k] = out; return out
def ckof(g, j, t): c = {c for a, b, c in CM.get((g, tick[j]), []) if a <= ds[t] < b}; return c.pop() if len(c) == 1 else None
pool = []
for g, M_, f in ((5, m5, "cik_map"), (4, m4, "cik_map_sp400")):
    for j in range(len(tick)):
        for a, b, c in CM.get((g, tick[j]), []):
            for p, x in reacts(g, j, c):
                if M_[p, j] and (g == 5 or not m5[p, j]) and a <= ds[p] < b and np.isfinite(x) and not fin(j, p)[2]: pool.append((p + 1, x))
pool = sorted(set(pool)); PP = np.array([p for p, _ in pool]); PV = np.array([x for _, x in pool]); TH = {}
def thr(t):
    if t not in TH: a, b = np.searchsorted(PP, np.searchsorted(dn, dn[t] - 365, side="right")), np.searchsorted(PP, t, side="right"); TH[t] = (float(np.quantile(PV[a:b], .8)), b - a)
    return TH[t]
def lab3(j, t):
    g = 5 if m5[t, j] else 4; c = ckof(g, j, t); q = [z for z in (reacts(g, j, c) if c else []) if z[0] <= t]
    if not q or dn[t] - dn[q[-1][0]] > 120: return None, "該季找不到 2.02"
    if t < q[-1][0] + 2: return None, "公布當下，已失效"
    if not np.isfinite(q[-1][1]): return None, "反應算不出"
    return q[-1][1] >= thr(t)[0], "可判"
rows, dup, ex = [], 0, {}; prevX = np.vstack([np.zeros((1, X.shape[1]), bool), X[:-1]]); prevJ = np.vstack([np.zeros((1, X.shape[1]), bool), J[:-1]]); T = X & prevJ & ~prevX
for j in range(X.shape[1]):
    last = -999
    for t in np.flatnonzero(T[:, j]):
        if not w0 <= t < w1: continue
        g, s, bad = fin(j, t)
        if bad: ex[s] = ex.get(s, 0) + 1; continue
        if t - last <= 60: dup += 1; continue
        last = t; L, why = label(j, t); rows.append((ds[t], tick[j], "500" if m5[t, j] else "400", g, L, why, *lab3(j, t)))
E = pd.DataFrame(rows, columns=["日期", "代號", "指數", "產業", "②", "②狀態", "③", "③狀態"]); E["年"] = E.日期.str[:4]; E["月"] = E.日期.str[:7]; ok2 = E["②狀態"] == "可判"
Y = E.groupby("年").agg(事件=("代號", "size"), 檔數=("代號", "nunique"), 月數=("月", "nunique"), SP500=("指數", lambda s: int((s == "500").sum())), 季營收可判=("②狀態", lambda s: round(float((s == "可判").mean()), 3))); Y["②成立比例"] = E[ok2].groupby("年")["②"].apply(lambda s: round(float(s.astype(bool).mean()), 3))
Y["每天可判檔數"] = [int(np.median(J[(np.char.find(ds, y) == 0)].sum(1)[J[(np.char.find(ds, y) == 0)].sum(1) > 0])) for y in Y.index]
E["y3"] = E["③"].eq(True); Y["③可判"] = E.groupby("年")["③狀態"].apply(lambda s: round(float((s == "可判").mean()), 3)); Y["③成立占全部"] = E.groupby("年").y3.mean().round(3); E["y2"] = E["②"].eq(True); t2 = E[ok2]; t3 = E[E["③狀態"] == "可判"]; rep = {"us commit": C, "世界檔": os.path.basename(W), "第一個可判日": ds[int(np.flatnonzero(J.any(1))[0])], "事件": len(E), "事件月數": int(E.月.nunique()), "60日內重複不計": dup, "排除的金融事件(未去重)": {k: v for k, v in sorted(ex.items(), key=lambda x: -x[1])}, "沒有SIC（ticker,cik）": sorted(map(str, nosic)), "②狀態": E["②狀態"].value_counts().to_dict(), "②成立比例": round(float(t2["②"].astype(bool).mean()), 4), "②成立": int(t2["②"].astype(bool).sum()), "②不成立": int((~t2["②"].astype(bool)).sum()), "②成立月數": int(t2[t2["②"].astype(bool)].月.nunique()), "②不成立月數": int(t2[~t2["②"].astype(bool)].月.nunique()), "③狀態": E["③狀態"].value_counts().to_dict(), "③成立": int(E.y3.sum()), "③成立占全部": round(float(E.y3.mean()), 4), "③成立占可判": round(float(t3.y3.mean()), 4), "③不成立(可判)": int((~t3.y3).sum()), "③成立月數": int(E[E.y3].月.nunique()), "③不成立月數": int(E[~E.y3].月.nunique()), "②③都成立": int((E.y2 & E.y3).sum()), "一季不只一份2.02": f"{multi[1]}/{multi[0]}", "比較池件數最少／中位": [int(min(v[1] for v in TH.values())), float(np.median([v[1] for v in TH.values()]))], "門檻中位": round(float(np.median([v[0] for v in TH.values()])), 4), "描述e科技工業通訊的③": int((E.y3 & E.產業.isin(["Information Technology", "Industrials", "Communication Services"])).sum()), "①成立占可判檔日": round(float(X[w0:w1].sum() / J[w0:w1].sum()), 3), "回看有斷點的檔日": int((mem & ok & np.isfinite(hi) & brk)[w0:w1].sum()), "同日事件中位／P90／最多": [float(np.quantile(E.groupby("日期").size(), q)) for q in (.5, .9, 1)], "科技工業通訊事件": int(E.產業.isin(["Information Technology", "Industrials", "Communication Services"]).sum()), "產業不明": int(E.產業.isna().sum())}
print(json.dumps(rep, ensure_ascii=False, indent=1)); print(Y.to_string()); json.dump(rep, open(OUT + "/B19_freq.json", "w"), ensure_ascii=False, indent=1); Y.to_csv(OUT + "/B19_yearly.csv", encoding="utf-8-sig"); E.to_csv(OUT + "/_events.csv", index=False)
