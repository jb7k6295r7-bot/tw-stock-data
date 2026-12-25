# -*- coding: utf-8 -*-
"""飆股／妖股「何時結束、結束的特徵」（使用者追加；⭐ 待補號：台股、裁定補登錄 seq5 發號前暫標「待補號（未看數字前已寫死）」）——回測線。

    cd ~/tw-p17 && PYTHONPATH=~/tw-p17 ~/tw-p16/.venv/bin/python -m backtest.researchSurgeEnd [--reps 1000]
    （需要 researchSurge --stage build 的 table_main.pkl／table_early.pkl；特徵庫 backtest/surge_features.py）

使用者原話（逐字）：「飆股,妖股,何時結束跟結束的特徵也一起做!」
使用者指正（逐字）：「你都還沒開始測，不然我是還要叫裁測跟你說?」⇒ 協調者：改成能正式判定的設計、看任何數字前寫死
⭐ 寫死時間：2026-09-29 16:05（台北）；當時本線還沒看過任何提升倍數（主件也停在挑前 15 之前）
═══ 定義（寫死；本線讀法）═══
 事件 ＝ 主件 F1 飆股（起漲日 t 後 60 個交易日內收盤漲一倍、同檔 60 日內去重）；妖股 ＝ F1 中「高點後 60 日內收盤 ≤ 高點 × 0.5」
 高點日 P ＝ (t, t＋60] 內 c_ff 最高那天（與妖股判定同一個高點）
 結束 ＝ P 之後第一次收盤 ≤ 高點 × 0.8（回落 20%）；妖股另報 ≤ 高點 × 0.5（回落 50%）；只找 P 之後 250 個交易日，找不到 ⇒「250 日內沒發生」；跨資料尾或壞根 ⇒ 不計
一、何時結束（描述、不挑）：t→P 天數分佈；P→回落 20%、P→回落 50% 天數分佈；P 起 20／60 日報酬分佈；飆股（非妖股）與妖股分開
二、結束的特徵（正式設計）：
 樣本 ＝ 每個 F1 事件、同一檔的觀察日 d（特徵表裡有的列 ＝ W1 eligible 日）：
   到頂組（y＝1）：d ∈ [P−5, P]｜對照組（y＝0，漲勢中段還沒到頂）：d ∈ [t, P−11]（與到頂組至少隔 5 天）
 候選特徵（寫死 12 個；d 收盤以前可得）：
   E1 爆量長黑：收÷開 − 1 ≤ −4% 且 當日額 ≥ 前 20 日均額 × 2｜E2 長上影：上影 ≥ 2 × 實體 且 上影 ÷ 前收 ≥ 3%｜
   E3 KD 高檔鈍化結束：前一日 K ＞ 80 連續 ≥ 3 日、當日 K ≤ 80｜E4 收盤由上往下跌破 MA10｜E5 收盤由上往下跌破 MA20｜
   E6 融資暴增：融資 20 日變化÷股本 當日母體 Q5｜E7 注意（近 5 日）或處置中｜E8 法人轉賣：外資＋投信 近 5 日淨賣、之前 20 日（d−24～d−5）淨買｜
   E9 周轉率 Q5｜E10 周轉率 ≥ 10%（K5）｜E11 當日額÷前 20 日均額 Q5（爆量）｜E12 布林上軌帶量突破（K2，過熱）
   早年無資料：E6、E7、E8
 量：① 提升倍數 ＝ 有特徵的日子屬於到頂組的比例 ÷ 全樣本到頂組比例（曆月分群 CR0）；② 涵蓋率 ＝ 到頂組日子中有此特徵的比例；另報事件層「到頂窗內至少出現一次」的比例
 挑：探索段（觀察日 2017-03～2021-12）涵蓋率 ≥ 10% 的候選中 ① 點估計前 5（平手涵蓋率高者先、再依編號）
 判：確認段（2022-01～2026-08）只驗這 5 個：「站得住」＝ ① Bonferroni（5）下緣 ＞ 1；早年 2005～2014（只上市）照驗、方向相反寫出來
 另報「一出現就賣」（每個事件：t 開盤買 ＝ 主件 ③ 同進場；持有 60 日內特徵第一次出現在 d ⇒ d＋1 開盤賣；沒出現 ⇒ 抱到固定 60 日收盤）：
   相對「抱固定 60 日」（主件 R60 同式）的差、相對「賣在高點 P 收盤」（事後、不可執行）的差；事件曆月分群 CR0；未扣成本（兩邊同一次來回）
   ⚠ 本專案既有結論（結果句必附）：營量 v1 停損、續抱、跌破成本暫出、跌破換股各版皆未勝「第 60 天收盤賣」（使用者現行規則）
   ⚠ 「一出現就賣」只在已知是飆股的持有中算（事後選樣）⇒ 只能說「在飆股裡，這個賣法少輸／多賺多少」，⛔ 不等於一般持股可用
 假訊號：確認段 5 個，每個事件的到頂窗換成「同一事件樣本列（依日期排序）中隨機 6 個連續列」（樣本列 ＜ 7 的事件不抽），1,000 次；p ＝ 隨機提升 ≥ 真提升的比例
輸出 backtest/resultsSurge/ending/
"""
from __future__ import annotations

import argparse
import html
import json
import os
import sys
import time
from statistics import NormalDist

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.expanduser("~/tw-p17")); sys.path.insert(0, os.path.expanduser("~/tw-p17/backtest"))
os.chdir(os.path.expanduser("~/tw-p17"))
from backtest import researchSurge as RS

OUT = "backtest/resultsSurge/ending"
FROZEN = "2026-09-29 16:05（台北）"
TAGN = "待補號（未看數字前已寫死）"
RAW1 = "飆股,妖股,何時結束跟結束的特徵也一起做!"
RAW2 = "你都還沒開始測，不然我是還要叫裁測跟你說?"
CANDS = [("E1", "爆量長黑", "f_E1", 1.0), ("E2", "長上影", "f_E2", 1.0), ("E3", "KD 高檔鈍化結束", "f_E3", 1.0), ("E4", "跌破 MA10", "f_E4", 1.0),
         ("E5", "跌破 MA20", "f_E5", 1.0), ("E6", "融資暴增（20 日變化 Q5）", "q_v_m20", 5.0), ("E7", "注意（近 5 日）或處置中", "f_E7", 1.0),
         ("E8", "法人轉賣", "f_E8", 1.0), ("E9", "周轉率 Q5", "q_v_turn", 5.0), ("E10", "周轉率 ≥ 10%", "f_K5a", 1.0),
         ("E11", "爆量（當日額÷前 20 日均額 Q5）", "q_v_ar", 5.0), ("E12", "布林上軌帶量突破", "f_K2", 1.0)]
SEGS = {"探索": ("2017-03", "2021-12"), "確認": ("2022-01", "2026-08"), "早年": ("2005-01", "2014-12")}


def samples(T):
    """每個 F1 事件 ⇒ 到頂組、對照組列（T 的列號）。回 DataFrame：row, y, ev（事件序號）, 段（事件起漲日所在段）。"""
    T = T.reset_index(drop=True)
    ev = T.index[T["y_F1"] == 1].to_numpy()
    by = T.groupby("sid").indices
    dcol = T["d"].to_numpy(); sid = T["sid"].to_numpy()
    out = []
    for k, i in enumerate(ev):
        s = sid[i]; t = dcol[i] + 1; P = int(T.at[i, "y_ev_P"])
        ix = by[s]; dd = dcol[ix]
        top = ix[(dd >= P - 5) & (dd <= P)]; ctl = ix[(dd >= t) & (dd <= P - 11)]
        for r in top:
            out.append((r, 1, k))
        for r in ctl:
            out.append((r, 0, k))
    S = pd.DataFrame(out, columns=["row", "y", "ev"])
    return S


def lift(T, S, col, v, z):
    x = T[col].to_numpy(float)[S["row"].to_numpy()]; y = S["y"].to_numpy(float); mon = T["月"].to_numpy()[S["row"].to_numpy()]
    ok = np.isfinite(x)
    if ok.sum() == 0 or y[ok].sum() == 0:
        return {"無資料": True}
    f = ok & (x == v); base = y[ok].mean()
    if f.sum() == 0:
        return {"樣本": 0, "涵蓋率": 0.0}
    p, se = RS.cr0(y[f], mon[f])
    evs = S["ev"].to_numpy()
    top_ev = pd.Series(f & (y == 1)).groupby(evs).any(); has_top = pd.Series((y == 1) & ok).groupby(evs).any()
    return {"樣本": int(f.sum()), "到頂比例": p, "全體到頂比例": float(base), "提升": p / base, "lo": (p - z * se) / base, "hi": (p + z * se) / base,
            "涵蓋率": float(f[ok & (y == 1)].mean()), "事件層涵蓋率": float(top_ev[has_top].mean()) if has_top.any() else np.nan}


def sell_rule(T, col, v, m0, m1):
    """起漲日在 [m0, m1] 月的 F1 事件：持有 60 日內特徵第一次出現 ⇒ 次日開盤賣；對照 抱 60 日（R60）、賣在 P。"""
    T = T.reset_index(drop=True); by = T.groupby("sid").indices; dcol = T["d"].to_numpy()
    x = T[col].to_numpy(float); on = T["px_on"].to_numpy(float)
    out = []
    for i in T.index[(T["y_F1"] == 1) & (T["月"] >= m0) & (T["月"] <= m1)]:
        s = T.at[i, "sid"]; d0 = dcol[i]; buy = on[i]; r60 = T.at[i, "R60"]
        if not (np.isfinite(buy) and buy > 0 and np.isfinite(r60)):
            continue
        ix = by[s]; w = ix[(dcol[ix] >= d0 + 1) & (dcol[ix] <= d0 + 59)]
        hit = w[x[w] == v]
        ret = on[hit[0]] / buy - 1 if len(hit) and np.isfinite(on[hit[0]]) else r60
        out.append((T.at[i, "月"], ret, float(r60), float(T.at[i, "y_ev_retP"]), bool(len(hit)), float(T.at[i, "y_yao"]) if np.isfinite(T.at[i, "y_yao"]) else np.nan))
    D = pd.DataFrame(out, columns=["月", "賣", "抱60", "賣在P", "有出現", "妖"])
    if not len(D):
        return {}
    m1, s1 = RS.cr0((D["賣"] - D["抱60"]).to_numpy(), D["月"].to_numpy())
    m2, s2 = RS.cr0((D["賣"] - D["賣在P"]).dropna().to_numpy(), D.loc[D["賣在P"].notna(), "月"].to_numpy())
    return {"事件": int(len(D)), "出現比例": float(D["有出現"].mean()), "一出現就賣 平均": float(D["賣"].mean()), "抱60 平均": float(D["抱60"].mean()),
            "賣在P 平均": float(D["賣在P"].mean()), "差（對抱60）": m1, "差lo": m1 - 1.96 * s1, "差hi": m1 + 1.96 * s1, "差（對賣在P）": m2,
            "妖股 差（對抱60）": float((D["賣"] - D["抱60"])[D["妖"] == 1].mean()) if (D["妖"] == 1).any() else np.nan}


def dist(x):
    x = np.asarray(x, float); fin = x[np.isfinite(x)]
    if len(x) == 0:
        return {"n": 0}
    q = np.percentile(fin, [10, 25, 50, 75, 90]) if len(fin) else [np.nan] * 5
    return {"n": int(len(x)), "有限": int(len(fin)), "250日內沒發生": int(np.isinf(x).sum()), "p10": q[0], "p25": q[1], "中位": q[2], "p75": q[3], "p90": q[4],
            "平均": float(fin.mean()) if len(fin) else np.nan}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--reps", type=int, default=1000); a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    logf = open(os.path.join(OUT, "run.log"), "w", encoding="utf-8"); T0 = time.time()

    def log(m):
        m = f"[{time.time() - T0:6.0f}s] {m}"; print(m, flush=True); logf.write(m + "\n"); logf.flush()
    log(f"===== researchSurgeEnd｜寫死 {FROZEN}｜{TAGN} =====")
    S = {"狀態": TAGN, "寫死時間": FROZEN, "使用者原話": [RAW1, RAW2],
         "既有結論（必附）": "營量 v1 停損、續抱、跌破成本暫出、跌破換股各版皆未勝「第 60 天收盤賣」（使用者現行規則）"}
    Tm = pd.read_pickle(os.path.join(RS.OUT, "table_main.pkl")); Te = pd.read_pickle(os.path.join(RS.OUT, "table_early.pkl"))
    W = {}
    for sg, (x, y) in SEGS.items():
        T = (Te if sg == "早年" else Tm)
        # 事件歸屬：起漲日所在段；同一事件的樣本日跟著事件（可跨段邊界）
        W[sg] = T
    # 一、何時結束
    HOW = {}
    for sg, (x, y) in SEGS.items():
        T = W[sg]; E = T[(T["y_F1"] == 1) & (T["月"] >= x) & (T["月"] <= y)]
        for kind, m in (("飆股（非妖股）", E["y_yao"] == 0), ("妖股", E["y_yao"] == 1), ("全部 F1", np.ones(len(E), bool))):
            e = E[m]
            HOW[f"{sg}｜{kind}"] = {"事件": int(len(e)), "起漲到高點（日）": dist(e["y_ev_dP"]), "高點到回落20%（日）": dist(e["y_ev_e20"]),
                                   "高點到回落50%（日）": dist(e["y_ev_e50"]), "高點起20日報酬": dist(e["y_ev_rP20"]), "高點起60日報酬": dist(e["y_ev_rP60"])}
    S["何時結束"] = HOW
    log(f"[何時結束] 完成")
    # 二、結束特徵
    SAMP = {}
    for sg, (x, y) in SEGS.items():
        T = W[sg].reset_index(drop=True); Sx = samples(T)
        evm = T.loc[T["y_F1"] == 1, "月"].reset_index(drop=True)
        keep = (evm.iloc[Sx["ev"]].to_numpy() >= x) & (evm.iloc[Sx["ev"]].to_numpy() <= y)
        SAMP[sg] = (T, Sx[keep].reset_index(drop=True))
        log(f"[樣本 {sg}] 事件 {Sx[keep]['ev'].nunique()}｜到頂日 {int(Sx[keep]['y'].sum())}｜對照日 {int((Sx[keep]['y'] == 0).sum())}")
    z95 = 1.959963984540054; zB = NormalDist().inv_cdf(1 - 0.025 / 5)
    rows = []
    for code, nm, col, v in CANDS:
        r = {"編號": code, "特徵": nm}
        for sg in SEGS:
            T, Sx = SAMP[sg]
            if col not in T.columns:
                r[f"{sg}_無資料"] = True; continue
            L = lift(T, Sx, col, v, zB if sg == "確認" else z95)
            for k, vv in L.items():
                r[f"{sg}_{k}"] = vv
        rows.append(r)
    C = pd.DataFrame(rows)
    ex = C[(C["探索_涵蓋率"].fillna(0) >= 0.10) & np.isfinite(C["探索_提升"].astype(float))].copy()
    ex["_i"] = [int(c[1:]) for c in ex["編號"]]
    pick = ex.sort_values(["探索_提升", "探索_涵蓋率", "_i"], ascending=[False, False, True]).head(5)["編號"].tolist()
    C["挑中"] = C["編號"].isin(pick)
    C["站得住（確認）"] = C["挑中"] & (C["確認_lo"].astype(float) > 1)
    C["早年方向"] = [("無資料" if r.get("早年_無資料") is True else ("同向" if (r["早年_提升"] > 1) == (r["確認_提升"] > 1) else "相反"))
                   if r["挑中"] else "" for r in C.to_dict("records")]
    # 假訊號（確認段、5 個）
    T, Sx = SAMP["確認"]
    rng0 = np.random.default_rng([20260928, 55])
    ev_rows = {}
    for (k, g) in Sx.groupby("ev"):
        ev_rows[k] = g["row"].to_numpy()
    for code in pick:
        col, v = next((c[2], c[3]) for c in CANDS if c[0] == code)
        x = T[col].to_numpy(float); true = float(C.loc[C["編號"] == code, "確認_提升"].iloc[0])
        fk = []
        dd = T["d"].to_numpy()
        for r_ in range(a.reps):
            ys = []; xs = []
            for k, rws in ev_rows.items():
                ords = rws[np.argsort(dd[rws])]; L_ = len(ords)
                if L_ < 7:
                    continue
                st = rng0.integers(0, L_ - 5); yy = np.zeros(L_); yy[st:st + 6] = 1
                ys.append(yy); xs.append(x[ords])
            yv = np.concatenate(ys); xv = np.concatenate(xs); ok = np.isfinite(xv)
            b = yv[ok].mean(); f = ok & (xv == v)
            fk.append(yv[f].mean() / b if f.any() and b > 0 else np.nan)
        C.loc[C["編號"] == code, "確認_假訊號p"] = float(np.nanmean(np.array(fk) >= true))
    # 一出現就賣
    for code, nm, col, v in CANDS:
        for sg, (x, y) in SEGS.items():
            T = W[sg]
            if col not in T.columns or not np.isfinite(T[col].to_numpy(float)).any():
                continue
            sr = sell_rule(T, col, v, x, y)
            for k, vv in sr.items():
                C.loc[C["編號"] == code, f"{sg}_賣_{k}"] = vv
    C.to_csv(os.path.join(OUT, "ending_features.csv"), index=False, float_format="%.6g")
    S["挑中"] = pick; S["站得住（確認）"] = C[C["站得住（確認）"]]["編號"].tolist(); S["Bonferroni"] = {"k": 5, "z": zB}
    json.dump(S, open(os.path.join(OUT, "summary.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=lambda z: z.item() if hasattr(z, "item") else str(z))
    report(S, C); log(f"[完] 挑中 {pick}｜站得住 {S['站得住（確認）']}｜{time.time() - T0:.0f}s")


def report(S, C):
    NL = chr(10); P_, R_, C_ = RS.P_, RS.R_, RS.C_
    L = [f"# 飆股／妖股：何時結束、結束的特徵（{TAGN}）" + NL, f"使用者原話（逐字）：「{RAW1}」；「{RAW2}」" + NL,
         f"> ⭐ 設計寫死 {FROZEN}（當時未看任何提升倍數）；正式與否等台股、裁定補登錄 seq5 發號｜既有結論：{S['既有結論（必附）']}" + NL,
         "## 一、何時結束（描述）" + NL, "| 段｜類 | 事件 | 起漲→高點 中位〔p25～p75〕 | 高點→回落20% 中位〔p25～p75〕（250 日內沒發生） | 高點→回落50% 中位（沒發生） | 高點起 20 日 中位 | 高點起 60 日 中位 |",
         "|---|---|---|---|---|---|---|"]
    for k, h in S["何時結束"].items():
        a, b, c, d20, d60 = h["起漲到高點（日）"], h["高點到回落20%（日）"], h["高點到回落50%（日）"], h["高點起20日報酬"], h["高點起60日報酬"]
        f = lambda z: "—" if not z.get("有限") else f"{z['中位']:.0f}〔{z['p25']:.0f}～{z['p75']:.0f}〕"
        L.append(f"| {k} | {h['事件']} | {f(a)} | {f(b)}（{b.get('250日內沒發生', 0)}） | {'—' if not c.get('有限') else format(c['中位'], '.0f')}（{c.get('250日內沒發生', 0)}） | "
                 f"{P_(d20.get('中位'))} | {P_(d60.get('中位'))} |")
    L.append(NL + "## 二、結束的特徵（到頂 P−5～P vs 漲勢中段 t～P−11）" + NL)
    L.append("| 編號 | 特徵 | 探索 提升〔95%〕／涵蓋 | 挑中 | 確認 提升〔Bonf 5〕／涵蓋 | 站得住 | 早年 提升（方向） | 假訊號 p | 一出現就賣 對抱60（確認）〔95%〕 | 對賣在P |")
    L.append("|---|---|---|---|---|---|---|---|---|---|")
    for r in C.to_dict("records"):
        L.append(f"| {r['編號']} | {r['特徵']} | {R_(r.get('探索_提升'))}〔{R_(r.get('探索_lo'))}, {R_(r.get('探索_hi'))}〕／{C_(r.get('探索_涵蓋率'))} | {'⭐' if r['挑中'] else ''} | "
                 f"{R_(r.get('確認_提升'))}〔{R_(r.get('確認_lo'))}, {R_(r.get('確認_hi'))}〕／{C_(r.get('確認_涵蓋率'))} | {'✅' if r['站得住（確認）'] else ''} | "
                 f"{'無資料' if r.get('早年_無資料') is True else R_(r.get('早年_提升'))}（{r.get('早年方向', '')}） | {R_(r.get('確認_假訊號p'))} | "
                 f"{P_(r.get('確認_賣_差（對抱60）'))}〔{P_(r.get('確認_賣_差lo'))}, {P_(r.get('確認_賣_差hi'))}〕 | {P_(r.get('確認_賣_差（對賣在P）'))} |")
    L.append(NL + f"挑中：{S['挑中']}｜站得住：{S['站得住（確認）'] or '無'}｜⚠ 一出現就賣只在已知飆股的持有中算（事後選樣），⛔ 不等於一般持股可用；{S['既有結論（必附）']}")
    open(os.path.join(OUT, "REPORT.md"), "w", encoding="utf-8").write(NL.join(L) + NL)


if __name__ == "__main__":
    main()
