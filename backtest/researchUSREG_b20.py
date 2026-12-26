# -*- coding: utf-8 -*-
"""USREG-B20 大型股動能長歷史（登錄 seq1 sha c32eb4fd84c36f7e，登錄全文寫 B19，裁定 seq558 改編 B20；美股 N_組合 ＋1）。
用法：python -m backtest.researchUSREG_b20 <us-stock-data 夾> <輸出夾> [dry]。dry＝四份報酬各自亂數重排（只檢查程式，數字沒有意義）。

讀法（2026-12-26 13:45 台北寫死並 commit，之後才跑報酬；寫死前沒看過 French 動能組合任何報酬數字）：
 1 資料：us-stock-data commit 94d866b043 的 data/macro/french_*（CRSP 202610，單位 %），逐份核 sha。Mkt＝mkt_rf＋rf。
 2 權益從 1.0 起，每月連乘；回落用月底權益（含起點 1.0），月資料看不到月中的低點，兩邊同口徑。年化＝幾何、月數÷12。
 3 判定（2000-01～2015-12，192 個月）：Big High 年化 − 1.0 點 高於 Mkt 年化，且（年化 − 1.0 點）÷|回落| 不低於 Mkt ⇒ 合格；只過年化 ⇒ 另列；其餘不合格。
   回落照原始序列（登錄只寫年化扣成本）。並列另一算法：每月先扣 1.0÷12 點再連乘，回落也用扣完的；兩種標籤不同時照前者判、照實寫。
 4 敏感度 0.5、2.0 點只描述。描述段照登錄 §三：1927-01～1999-12、2016-01～2026-10、全期、2000～02、2003～07、2008～09、2009-03～05、2010～15；10 組最高一組同樣各段。
   描述段的年化也扣 1.0 點；不滿 12 個月的段只報累計報酬、不扣成本。
 5 e 並列：C3s 看過段（2017-01～2026-09）引用已存檔 24.5%／−44.5% 對 ^SP500TR 15.4%／−33.8%，只看「贏或輸各自大盤」方向是否相同。
"""
import hashlib, io, json, os, subprocess, sys
import numpy as np, pandas as pd

COMMIT = "94d866b043a6009e074d06aafc52c776f3b20988"
SHA = {"french_6_size_mom_monthly": "958d1c18a3176150", "french_10_mom_monthly": "765195da3a657d11", "french_mom_factor_monthly": "7ec41ecd7f9402f8", "french_ff3_monthly": "e60e95838b02b8f2"}
SEG = [("判定 2000-01～2015-12", "2000-01", "2015-12"), ("1927-01～1999-12", "1927-01", "1999-12"), ("2016-01～2026-10", "2016-01", "2026-10"), ("全期 1927-01～2026-10", "1927-01", "2026-10"),
       ("2000～2002", "2000-01", "2002-12"), ("2003～2007", "2003-01", "2007-12"), ("2008～2009", "2008-01", "2009-12"), ("2009-03～05", "2009-03", "2009-05"), ("2010～2015", "2010-01", "2015-12")]


def load(repo):
    out = {}
    for f, s in SHA.items():
        b = subprocess.check_output(["git", "-C", repo, "show", f"{COMMIT}:data/macro/{f}.csv"])
        assert hashlib.sha256(b).hexdigest()[:16] == s, f
        out[f] = pd.read_csv(io.BytesIO(b), dtype={"month": str}).set_index("month") / 100
        out[f].index = out[f].index.str[:7]
    return out


def met(r):
    eq = np.concatenate([[1.0], np.cumprod(1 + r)]); pk = np.maximum.accumulate(eq); dd = eq / pk - 1; j = int(dd.argmin())
    return float(eq[-1] ** (12 / len(r)) - 1), float(dd.min()), int(np.flatnonzero(eq[:j + 1] == pk[j])[0]), j, float(eq[-1] - 1)


def lab(c, m, cb, mb):
    return "合格" if c > cb and c / abs(m) >= cb / abs(mb) else ("另列" if c > cb else "不合格")


def main():
    repo, out, dry = sys.argv[1], sys.argv[2], "dry" in sys.argv[3:]
    D = load(repo); X = pd.DataFrame({"BigHigh": D["french_6_size_mom_monthly"]["big_high"], "P10": D["french_10_mom_monthly"]["p10_high"]})
    X["Mkt"] = D["french_ff3_monthly"]["mkt_rf"] + D["french_ff3_monthly"]["rf"]; X = X.loc["1927-01":"2026-10"]
    assert len(X) == 1198 and X.notna().all().all() and list(X.index) == [str(p) for p in pd.period_range("1927-01", "2026-10", freq="M")]
    if dry:
        g = np.random.default_rng(1); X = X.apply(lambda c: g.permutation(c.to_numpy()))
    R = []
    for nm, a, b in SEG:
        x = X.loc[a:b]; mo = ["起點"] + list(x.index); cb, mb, p, q, tb = met(x["Mkt"].to_numpy()); n = len(x)
        for k in ("BigHigh", "P10"):
            c, m, i, j, tot = met(x[k].to_numpy()); d = {"段": nm, "月數": n, "組合": k, "累計": tot, "累計_Mkt": tb}
            if n >= 12:
                d.update({"年化_未扣": c, "年化_扣1點": c - .01, "回落": m, "回落起": mo[i], "回落底": mo[j], "比值_扣1點": (c - .01) / abs(m), "年化_Mkt": cb, "回落_Mkt": mb, "回落起_Mkt": mo[p], "回落底_Mkt": mo[q], "比值_Mkt": cb / abs(mb)})
                for s in (.5, 1., 2.):
                    c2, m2 = met(x[k].to_numpy() - s / 1200)[:2]; d[f"標籤_扣{s}點"] = lab(c - s / 100, m, cb, mb); d[f"標籤_逐月扣{s}點"] = lab(c2, m2, cb, mb)
                    if s == 1.: d.update({"年化_逐月扣": c2, "回落_逐月扣": m2})
            R.append(d)
    T = pd.DataFrame(R); os.makedirs(out, exist_ok=True); T.to_csv(f"{out}/B20_{'dry' if dry else 'segments'}.csv", index=False, encoding="utf-8-sig")
    v = T[(T.段 == SEG[0][0]) & (T.組合 == "BigHigh")].iloc[0]
    J = {"件": "USREG-B20", "登錄": "c32eb4fd84c36f7e", "資料commit": COMMIT, "乾跑": dry, "判定標籤": v["標籤_扣1.0點"], "逐月扣算法標籤": v["標籤_逐月扣1.0點"],
         "結果句": f"美國大型股裡買過去一年最強的三成（French 含下市股的組合，每年扣 1 點成本）：2000～2015 年化 {v['年化_扣1點']:.1%}、回落 {v['回落']:.1%}（全市場 {v['年化_Mkt']:.1%}、{v['回落_Mkt']:.1%}），{v['標籤_扣1.0點']}。這驗的是 C3s 的前提，不是 C3s 本身。French 的大型股是 NYSE 市值中位以上，不等於 S&P 500。"}
    json.dump(J, open(f"{out}/B20_{'dry' if dry else 'summary'}.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1); print(json.dumps(J, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
