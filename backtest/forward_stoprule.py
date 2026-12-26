# -*- coding: utf-8 -*-
"""營量 v1、營飆 v1 停用條件——每月最後一個交易日收盤後自動判級別（使用者 2026-12-27「這個做好」）。
登錄：營量營飆停用條件 seq2（sha dc15709ec3e4d123；裁定 seq340 核准、seq341 定版、2026-10-12 生效）。⛔ 條件一字不改；數字、分級都沿用已驗過的程式：
  月底 R、D ＝ researchStopRule.path_stats；級別狀態機 ＝ researchStopRule.levels（讀法 S1～S6）。這支只管「哪天判、寫帳、通知」。
量的是規則簿紙上淨值 backtest/forward/yl_rule/equity.csv（⛔ 不是使用者實際帳戶）；級別只影響新買，⛔ 本程式不改名單、不改規則簿。

讀法（登錄沒寫死的，回測線定）：
 ① 起點 M0 ＝ 起點前一日，淨值 1、0050 指數 1（equity.csv 的定義）；最高淨值從 M0 起算。
 ② 第一個月底 ＝ 2026-10-30（登錄 §七），2026-09 不判、不佔月序 ⇒ 第 6 個月底 ＝ 2027-03-31（滿 6 個月後第一個月底），T1 那天起才判。
 ③ 月底 ＝ 該月最後一個交易日：後面已有別月的列，或下一個預定交易日（休市表）落在別月。月底當天休市（颱風）⇒ 下一交易日的那班補判前一天。
 ④ 月底那天的價量沒到齊 ⇒ 先不判，等下一班；資料日已過月底 ⇒ 一定判。
 ⑤ 同一資料日重跑可以改寫當天剛判的列；資料日往後走就凍結。凍結列與重算不同 ⇒ 不寫、回傳失敗，由人查。
 ⑥ 名單檔尾「## 十六」：級別變動那天才有【LINE】行；其餘日子只在級別 ≥1 時寫一行（內部），級 0 完全不寫。⛔ 不寫任何「接近觸發」的話。
 T3（照做偏離、資料缺漏、制度改變）沒有自動判，仍靠人看。

  python -m backtest.forward_stoprule --asof 2026-12-31 --sha <main> --data <data 夾> --md <名單檔>
  python -m backtest.forward_stoprule --selftest
"""
from __future__ import annotations

import argparse
import os
import sys

import numpy as np
import pandas as pd

from backtest import nightly_util as NU
from backtest.forward_bigholder import REPO, now_tpe
from backtest.researchStopRule import levels, path_stats

BOOK = os.path.join(REPO, "backtest", "forward", "yl_rule", "equity.csv")
FWD = os.path.join(REPO, "backtest", "forward", "stoprule")
FIRST = "2026-10"
RULE = {"營量v1": (-0.18868465950074056, -0.3437752392001273), "營飆v1": (-0.25580322848291726, -0.5611847652736801)}   # (x, Dmax)，登錄 §七
COLS = ["月", "月底日", "月序", "策略", "權益", "0050", "D", "判斷值類", "判斷值", "T1", "T2警戒", "T2停用", "判前級", "判後級", "恢復級1", "變動原因", "判定資料日", "main", "記錄時間（台北）"]
KEEP = ["月底日", "判前級", "判後級", "變動原因"]
ACT = {0: "恢復照規則買", 1: "之後新買的每檔金額減半，空出的錢放 0050；手上的照原規則賣", 2: "停止新買，資金轉 0050；手上的照原規則賣"}
SEC = "## 十六、營量營飆停用條件"


def next_td(d, hol, trade):
    d = pd.Timestamp(d) + pd.Timedelta(days=1)
    while (d.weekday() >= 5 and d.strftime("%Y-%m-%d") not in trade) or d.strftime("%Y-%m-%d") in hol:
        d += pd.Timedelta(days=1)
    return d.strftime("%Y-%m-%d")


def judge(E, asof, nxt, sha):
    """整段重算 ⇒ 每策略每月底一列。E：equity.csv（字串日期）；nxt：asof 的下一個預定交易日。"""
    out = []
    for s, (x, Dm) in RULE.items():
        g = E[(E["策略"] == s) & (E["日期"] <= asof)].sort_values("日期")
        if g.empty or g["日期"].duplicated().any() or g[["權益", "0050還原（起點前一日=1）"]].isna().any().any():
            raise RuntimeError(f"{s} 規則簿沒有列、日期重複或有空值")
        d = list(g["日期"]) + [nxt]
        ME = [i + 1 for i in range(len(g)) if d[i][:7] != d[i + 1][:7] and d[i][:7] >= FIRST]      # +1：第 0 格是 M0
        if not ME:
            continue
        eq = np.r_[1.0, g["權益"].astype(float)]; b = np.r_[1.0, g["0050還原（起點前一日=1）"].astype(float)]
        ps = path_stats(eq, b, 0, len(eq) - 1, ME); lv = levels(ps["RJ"], ps["D"], x, Dm)
        for j, (m, v) in enumerate(zip(ME, lv)):
            R = ps["RJ"][j]
            out.append({"月": d[m - 1][:7], "月底日": d[m - 1], "月序": j + 1, "策略": s, "權益": repr(float(eq[m])), "0050": repr(float(b[m])),
                        "D": repr(float(ps["D"][j])), "判斷值類": ps["kind"][j], "判斷值": repr(float(R)) if np.isfinite(R) else "",
                        "T1": int(v["t1"]), "T2警戒": int(v["warn"]), "T2停用": int(v["stop"]), "判前級": v["prev"], "判後級": v["L"], "恢復級1": int(v["rec"]),
                        "變動原因": v["why"], "判定資料日": asof, "main": sha[:10], "記錄時間（台北）": now_tpe()})
    return pd.DataFrame(out, columns=COLS).astype(str)


def merge(old, new, asof):
    """凍結列照舊；同一資料日判的可改寫；凍結列與重算不同 ⇒ 報錯。"""
    fz = old[old["判定資料日"] < asof]
    k = ["月", "策略"]
    c = fz.merge(new, on=k, how="left", suffixes=("", "_新"))
    for _, r in c.iterrows():
        if any(r[f] != r[f + "_新"] for f in KEEP) or abs(float(r["D"]) - float(r["D_新"])) > 1e-6:
            raise RuntimeError(f"{r['策略']} {r['月']} 的凍結紀錄與重算不同（D {r['D']} → {r['D_新']}、級 {r['判後級']} → {r['判後級_新']}），沒有寫入")
    done = set(map(tuple, fz[k].values))
    add = new[[tuple(t) not in done for t in new[k].values]]
    return pd.concat([fz, add], ignore_index=True), add


def section(led, asof):
    """⇒ 名單檔尾第十六節；沒有要寫的 ⇒ 空字串。"""
    L = []
    for s in RULE:
        g = led[led["策略"] == s]
        if g.empty:
            continue
        r = g.iloc[-1]; nm = s.replace("v1", ""); lv = int(r["判後級"])
        new = g[g["判定資料日"] == asof]                              # 一次補判好幾個月 ⇒ 拿補判前的級別跟最後比，變動不會漏
        if len(new) and new.iloc[0]["判前級"] != r["判後級"]:
            c = new[new["判前級"] != new["判後級"]].iloc[-1]
            L.append(f"- 【LINE】{nm}進入級 {lv}（{c['月底日']} 收盤判，原因：{c['變動原因']}）：{ACT[lv]}")
        elif lv:
            L.append(f"- （內部，不推 LINE）{nm}目前級 {lv}（{r['月底日']} 判）：{ACT[lv]}")
    return f"{SEC}（每月底判一次；看的是規則簿紙上淨值，不是你的帳戶）\n\n" + "\n".join(L) + "\n" if L else ""


def put(md, sec):
    t = open(md, encoding="utf-8").read(); i = t.find("\n" + SEC)
    if i >= 0:
        j = t.find("\n## ", i + 2); t = t[:i].rstrip("\n") + "\n" + (t[j:] if j >= 0 else "")
    if sec:
        t = t.rstrip("\n") + "\n\n" + sec
    with open(md + ".st", "w", encoding="utf-8") as f:
        f.write(t)
    os.replace(md + ".st", md)


def run(a, E=None, ready=None):
    p = os.path.join(a.fwd_dir, "levels.csv")
    E = pd.read_csv(a.book, encoding="utf-8-sig", dtype={"日期": str}) if E is None else E
    nxt = next_td(a.asof, *NU.holiday_sets(os.path.join(a.data, "meta", "holiday_schedule.csv")))
    if E["日期"].max() != a.asof:
        raise RuntimeError(f"規則簿記到 {E['日期'].max()}，名單資料日 {a.asof}，沒有判")
    old = pd.read_csv(p, encoding="utf-8-sig", dtype=str, keep_default_na=False) if os.path.exists(p) else pd.DataFrame(columns=COLS)
    note = ""
    if nxt[:7] != a.asof[:7] and (NU.complete(a.data) if ready is None else not ready):
        note = f"{a.asof} 是月底，但價量還沒到齊，先不判，等下一班"; nxt = a.asof          # 當成還沒到月底
    led, add = merge(old, judge(E, a.asof, nxt, a.sha), a.asof)
    if note and len(old[old["判定資料日"] == a.asof]):                                   # 同日前一班已判過、這班資料反而不齊 ⇒ 留前一班的
        led, add = old, add.iloc[:0]
    if not led.equals(old):
        os.makedirs(a.fwd_dir, exist_ok=True)
        led.to_csv(p + ".tmp", index=False, encoding="utf-8-sig"); os.replace(p + ".tmp", p)
    if a.md:
        put(a.md, section(led, a.asof))
    chg = [f"{r['策略']} {r['月底日']} 級 {r['判前級']}→{r['判後級']}（{r['變動原因']}）" for _, r in add.iterrows() if r["判前級"] != r["判後級"]]
    cur = "、".join(f"{s} 級 {led[led['策略'] == s].iloc[-1]['判後級']}（{led[led['策略'] == s].iloc[-1]['月底日']} 判）" for s in RULE if (led["策略"] == s).any())
    print(f"停用條件：{note or ('新判 ' + str(len(add)) + ' 列' if len(add) else '不是月底，沒有要判的')}｜目前 {cur or '還沒判過'}" + (f"｜變動 {'；'.join(chg)}" if chg else ""))
    return led


# ═════════════ 自測 ═════════════
def selftest(data):
    import json
    import tempfile
    from types import SimpleNamespace as NS
    n = 0

    def ok(c, m):
        nonlocal n
        n += 1
        if not c:
            raise SystemExit(f"✖ {m}")
        print("✔", m)

    R = json.load(open(os.path.join(REPO, "backtest", "resultsStopRule", "stop_rule.json"), encoding="utf-8"))["①"]
    ok(all(RULE[s] == (R[s.replace("v1", " v1")]["x"], R[s.replace("v1", " v1")]["Dmax"]) for s in RULE), "門檻與登錄當時算出的一致")
    H = pd.read_csv(os.path.join(REPO, "backtest", "resultsStopRule", "levels_monthly.csv"), encoding="utf-8-sig")
    H = H[H["r"] < 20]; bad = tot = 0
    for (s, r, seg), g in H.groupby(["策略", "r", "段"]):
        lv = levels(g["R"].to_numpy(float), g["D"].to_numpy(float), *RULE[s.replace(" ", "")])
        bad += sum(a["L"] != b for a, b in zip(lv, g["判後級"])); tot += len(g)
    ok(bad == 0 and tot > 4000, f"分級與歷史驗算逐月相同（{tot} 個月底）")

    hol, trade = NU.holiday_sets(os.path.join(data, "meta", "holiday_schedule.csv"))
    ds = []; d = "2026-09-28"
    while d < "2028-02-01":
        d = next_td(d, hol, trade); ds.append(d)
    me = {a[:7]: a for a in ds}

    def book(path):
        """path：{月: 該月底淨值}，月內直線；0050 固定 1。"""
        rows = []
        for s in RULE:
            v = 1.0
            for m in sorted(me):
                dd = [z for z in ds if z[:7] == m]; t = path.get(m, v)
                for i, z in enumerate(dd):
                    rows.append((z, s, v + (t - v) * (i + 1) / len(dd) if s == "營量v1" else 1.0, 1.0))
                v = t
        return pd.DataFrame(rows, columns=["日期", "策略", "權益", "0050還原（起點前一日=1）"])

    with tempfile.TemporaryDirectory() as T:
        md = os.path.join(T, "d.md")

        def go(B, asof, ready=True, sub="a", base="# 名單\n\n## 十、高10\n\n- x\n"):
            open(md, "w", encoding="utf-8").write(base)
            return run(NS(fwd_dir=os.path.join(T, sub), asof=asof, sha="t" * 10, data=data, md=md, book=""), B[B["日期"] <= asof], ready), open(md, encoding="utf-8").read()

        lv = lambda L, m: L[(L["策略"] == "營量v1") & (L["月"] == m)]["判後級"].iloc[0]
        B = book({"2026-10": 1.1, "2026-11": 1.0, "2026-12": 0.79, "2027-01": 0.9})
        L, t = go(B, "2026-10-29"); ok(len(L) == 0 and "十六" not in t, "還沒到第一個月底：不判")
        L, t = go(B, me["2026-10"]); ok(len(L) == 2 and "十六" not in t, "10 月底：兩策略各一列、級 0 名單不寫")
        L, t = go(B, me["2026-12"], ready=False); ok(set(L["月"]) == {"2026-10", "2026-11"} and "十六" not in t, "月底價量沒到齊：先不判；漏掉的 11 月補判")
        L, t = go(B, me["2026-12"]); ok(lv(L, "2026-12") == "1" and t.count("【LINE】營量進入級 1") == 1 and "營飆" not in t.split("十六")[1].split("\n", 1)[1], "12 月底跌破警戒：級 1、一行 LINE、營飆不連動")
        L2, t2 = go(B, me["2026-12"], base=t); ok(t2.count("十六") == 1 and t2.count("【LINE】") == 1 and len(L2) == len(L), "同一天重跑：不重複")
        L2, t2 = go(B, me["2026-12"], ready=False); ok(len(L2) == len(L) and "【LINE】" in t2, "同日後一班資料反而不齊：保留已判的")
        L, t = go(B, "2027-01-05"); ok("【LINE】" not in t and "目前級 1" in t, "隔幾天：只剩內部一行，不再推 LINE")
        L, t = go(B, me["2027-01"]); ok(lv(L, "2027-01") == "0" and "進入級 0" in t and "恢復照規則買" in t, "三個月內改善：回級 0 並通知")
        L, t = go(B, "2027-02-01"); ok("十六" not in t, "級 0 平日：名單不寫")
        X = B.copy(); X.loc[(X["日期"] == me["2026-12"]) & (X["策略"] == "營量v1"), "權益"] = 1.0
        q = os.path.join(T, "a", "levels.csv"); b0 = open(q, "rb").read()
        try:
            go(X, me["2027-02"]); z = False
        except RuntimeError as e:
            z = "凍結紀錄與重算不同" in str(e)
        ok(z and open(q, "rb").read() == b0, "舊數字被改過：拒寫並報錯")
        L, t = go(book({"2026-10": 1.0, "2026-11": 0.65}), "2026-12-02", sub="b"); ok(lv(L, "2026-11") == "2" and "停止新買" in t and "【LINE】" in t and L["月底日"].iloc[-1] == me["2026-11"], "破停用線直接級 2；月底那晚沒跑，隔幾天補判照樣通知")
        L, t = go(book({"2026-10": 0.72}), me["2027-01"], sub="c"); ok([lv(L, m) for m in ("2026-10", "2026-11", "2026-12", "2027-01")] == ["1", "1", "1", "2"], "級 1 滿 3 個月沒改善：級 2")
        L, t = go(book({"2026-10": 1.0, "2026-11": 0.7}), "2027-01-05", sub="f"); ok([lv(L, m) for m in ("2026-11", "2026-12")] == ["1", "1"] and "【LINE】營量進入級 1（2026-11-30" in t, "一次補判兩個月、變動在前一個月：通知不漏")
        L, t = go(book({"2026-10": 0.8}), me["2027-03"], sub="d"); g = L[L["策略"] == "營量v1"]
        ok(me["2027-03"] == "2027-03-31" and list(g["判斷值類"]) == ["不判"] * 5 + ["累計"] and g["T1"].iloc[-1] == "1" and g["判後級"].iloc[-1] == "1", "落後 0050：滿 6 個月（2027-03-31）才開始判")
        L, t = go(book({"2026-10": 0.8}), me["2027-10"], sub="e"); g = L[L["策略"] == "營量v1"].set_index("月")
        ok(g["判斷值類"]["2027-09"] == "R12" and abs(float(g["判斷值"]["2027-09"]) + 0.2) < 1e-9 and abs(float(g["判斷值"]["2027-10"])) < 1e-9, "滿 12 個月改用滾動一年")
    print(f"自測 {n} 項全過")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--asof"); ap.add_argument("--sha", default=""); ap.add_argument("--data"); ap.add_argument("--md")
    ap.add_argument("--book", default=BOOK); ap.add_argument("--fwd-dir", default=FWD); ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest(a.data)
    try:
        run(a)
    except Exception as e:                                      # 最後一行給外殼記 log
        print(f"{type(e).__name__}：{e}"); sys.exit(1)


if __name__ == "__main__":
    main()
