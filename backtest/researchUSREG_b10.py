# -*- coding: utf-8 -*-
"""USREG-B10 台幣角度台美配置：報酬（登錄 sha 846822d04385b1ff；裁定 seq353、seq545、seq546）。
判定只有一格：50% SPY＋50% 0050、每年第一個台股交易日再平衡，對 0050 買進持有（台幣），主窗 2017-03-02～2026-08-24。其餘全描述。
讀法（seq546 §四核）：台股交易日計淨值；SPY 用當天之前最後一個美股收盤 × 當天匯率；預扣稅＝價格報酬＋0.7×配息；停牌日沿用前一天。
成本：0050 買 0.1425%、賣 0.2425%；美股每邊 0.05%＋換匯 0.1%（主），換匯 0.05%／0.3% 描述。起始買進也扣成本；期末不賣。0050 對照用不扣成本的既有基準（對判定格不利、較嚴）。
⛔ 美股逐日價格不進公開庫：只輸出彙總。
用法：python researchUSREG_b10.py <us commit> <tw commit> <早年 0050 夾> <輸出夾> [dry]"""
import io, os, subprocess, sys
import numpy as np, pandas as pd
US, TW = os.path.expanduser("~/us-stock-data"), os.path.expanduser("~/tw-stock-data")
CU, CT, EARLY, OUT = sys.argv[1:5]; DRY = "dry" in sys.argv; os.makedirs(OUT, exist_ok=True)
ANCHOR = (0.24020209886370614, -0.3395700527611012)
def rd(r, c, p, **k): return pd.read_csv(io.BytesIO(subprocess.run(["git", "-C", r, "show", f"{c}:{p}"], capture_output=True, check=True).stdout), float_precision="round_trip", **k)

# ── 台股 ETF 還原價
def F(dates, adj):       # d 之後所有事件因子連乘
    out = np.ones(len(dates)); d = np.asarray(dates)
    for a, f in zip(adj.date, adj.factor): out[d < a] *= f
    return out
s = rd(TW, CT, "data/stocks/0050.csv", dtype={"date": str}); a = rd(TW, CT, "data/adj/0050.csv", dtype={"date": str})
e = pd.read_csv(f"{EARLY}/stocks/0050.csv", dtype={"date": str}); ea = pd.read_csv(f"{EARLY}/adj/0050.csv", dtype={"date": str})
assert e.date.max() < s.date.min() and ea.date.max() < s.date.min()
s, a = pd.concat([e, s]), pd.concat([ea, a]); s = s[(s.close > 0)]
T50 = pd.Series(s.close.to_numpy() * F(s.date, a), index=s.date.to_numpy())
l = rd(TW, CT, "data/stocks/00631L.csv", dtype={"date": str}); la = rd(TW, CT, "data/adj/00631L.csv", dtype={"date": str}); l = l[l.close > 0]
T2 = pd.Series(l.close.to_numpy() * F(l.date, la), index=l.date.to_numpy())
fx = rd(US, CU, "data/macro/cbc_BP01D01_NTD.csv", dtype={"date": str}).set_index("date").ntd_per_usd
def us(k):
    v = rd(US, CU, f"data/macro/yahoo_{k}.csv", dtype={"date": str}).set_index("date"); pr = v.close.pct_change(); tr = v.adjclose.pct_change(); dv = (tr - pr).where(lambda x: x > 2e-5, 0.0)
    return {"net": (1 + (pr + .7 * dv).fillna(0)).cumprod(), "gross": (1 + tr.fillna(0)).cumprod()}
UQ = {k: us(k) for k in ("SPY", "QQQ", "SSO")}
twcal = rd(TW, CT, "data/meta/calendar_twse.csv", dtype=str).iloc[:, 0]
CAL = sorted(set(d for d in e.date) | set(twcal))
def asof_us(ser, cal):   # 嚴格早於台股當天的最後一個美股收盤
    u = ser.index.to_numpy(); return ser.to_numpy()[np.searchsorted(u, np.asarray(cal)) - 1]
def ann(v, cal): return (v[-1] / v[0]) ** (245 / len(set(cal))) - 1     # 同既有 0050 基準口徑：245 日／年、天數含首日（重現錨點 +24.0202%）
def mdd(v): v = np.asarray(v); return (v / np.maximum.accumulate(v) - 1).min()

def sim(cal, tw, usd, fxv, u, reb="Y", fxc=.001):
    """tw、usd：指數；u：美股比例。回傳台幣淨值（起始買進前＝1，扣完成本後的淨值接在其後）。"""
    U = usd * fxv; cb, cs, cu = .001425, .002425, .0005 + fxc
    v = 1.0; cost0 = (1 - u) * cb + u * cu; v0 = v / (1 + cost0); h = np.array([v0 * (1 - u) / tw[0], v0 * u / U[0]])
    nav = [v0]; n = 0; costs = 0.0
    key = [d[:4] for d in cal] if reb == "Y" else [d[:4] + str((int(d[5:7]) - 1) // 3) for d in cal] if reb == "Q" else [0] * len(cal)
    for i in range(1, len(cal)):
        x = h * np.array([tw[i], U[i]]); V = x.sum()
        if key[i] != key[i - 1] and 0 < u < 1:
            d = V * (1 - u) - x[0]                      # >0 買 0050 賣美股
            c = abs(d) * ((cb if d > 0 else cs) + cu); V -= c; costs += c; n += 1
            h = np.array([V * (1 - u) / tw[i], V * u / U[i]])
        nav.append(V)
    return np.array([1.0] + nav), n

rng = np.random.default_rng(1)
rows, extra = [], {}
WIN = {"主窗": ("2017-03-02", "2026-08-24"), "全期": ("2007-01-02", "2026-09-30"), "2007～2016": ("2007-01-02", "2016-12-30")}
for wn, (d0, d1) in WIN.items():
    cal = [d for d in CAL if d0 <= d <= d1]; ix = pd.Index(cal)
    fxv = fx.reindex(sorted(set(fx.index) | set(cal))).ffill().reindex(ix).to_numpy(); tw = T50.reindex(sorted(set(T50.index) | set(cal))).ffill().reindex(ix).to_numpy()
    assert np.isfinite(fxv).all() and np.isfinite(tw).all()
    if DRY: tw = np.exp(np.cumsum(rng.normal(0, .01, len(cal)))); fxv = np.full(len(cal), 30.0)
    b = (ann(tw, cal), mdd(tw)); print(wn, cal[0], cal[-1], len(cal), "0050 不扣成本 年化 %.6f 回落 %.6f" % b if not DRY else "dry")
    if wn == "主窗" and not DRY:
        assert abs(b[0] - ANCHOR[0]) < 1e-7 and abs(b[1] - ANCHOR[1]) < 1e-7, b
    def put(tag, k, div, u, reb, fxc, twser=tw, twname="0050"):
        usd = asof_us(UQ[k][div], cal)
        if DRY: usd = np.exp(np.cumsum(np.random.default_rng(2).normal(0, .01, len(cal))))
        nav, n = sim(cal, twser, usd, fxv, u, reb, fxc); c1 = [cal[0]] + cal
        A, M = ann(nav, c1), mdd(nav); nu = nav[1:] / fxv; Au, Mu = ann(np.r_[1 / fxv[0], nu], c1), mdd(np.r_[1 / fxv[0], nu])
        rows.append(dict(窗=wn, 組=tag, 台股腿=twname, 美股腿=k, 股息=div, 美股比例=u, 再平衡=reb, 換匯單邊=fxc, 次數=n, 台幣年化=A, 台幣回落=M, 比值=A / -M, 美元年化=Au, 美元回落=Mu, 美元比值=Au / -Mu, 基準年化=b[0], 基準回落=b[1], 基準比值=b[0] / -b[1]))
    for u in (0, .2, .4, .5, .6, .8, 1.0):
        put("判定格" if (wn, u) == ("主窗", .5) else "描述", "SPY", "net", u, "Y", .001); put("描述", "QQQ", "net", u, "Y", .001)
    for reb in ("Q", "N"): put("描述·再平衡", "SPY", "net", .5, reb, .001)
    for fxc in (.0005, .003): put("描述·換匯", "SPY", "net", .5, "Y", fxc)
    put("描述·全額息", "SPY", "gross", .5, "Y", .001)
    if wn == "主窗":
        t2 = T2.reindex(sorted(set(T2.index) | set(cal))).ffill().reindex(ix).to_numpy(); t2 = np.exp(np.cumsum(rng.normal(0, .02, len(cal)))) if DRY else t2
        for u in (0, .2, .4, .5, .6, .8, 1.0): put("描述·正2版", "SSO", "net", u, "Y", .001, t2, "00631L")
    usd = asof_us(UQ["SPY"]["net"], cal); UT = usd * fxv
    if not DRY:
        extra[wn] = dict(SPY美元年化=ann(usd, cal), SPY台幣年化=ann(UT, cal), 匯率年化=ann(fxv, cal), SPY美元回落=mdd(usd), SPY台幣回落=mdd(UT))
        if wn == "全期":
            r = pd.DataFrame({"tw": tw, "us": UT, "y": [d[:4] for d in cal]}); r[["tw", "us"]] = r[["tw", "us"]].pct_change(); C = r.dropna().groupby("y")[["tw", "us"]].apply(lambda g: g.tw.corr(g.us)).round(3); C.to_csv(f"{OUT}/B10_corr_yearly.csv", header=["0050與SPY台幣日報酬相關"], encoding="utf-8-sig"); print(C.to_string())
            fr = []
            for nm, p, q in (("2008", "2007-10-01", "2009-06-30"), ("2020-03", "2020-01-01", "2020-06-30"), ("2022", "2022-01-01", "2022-12-31")):
                j = [i for i, d in enumerate(cal) if p <= d <= q]; x = usd[j]; t = int(np.argmin(x / np.maximum.accumulate(x))); h = int(np.argmax(x[:t + 1])); a_, z_ = j[h], j[t]
                fr.append(dict(大跌=nm, 高點=cal[a_], 低點=cal[z_], SPY美元=usd[z_] / usd[a_] - 1, SPY台幣=UT[z_] / UT[a_] - 1, 匯率=fxv[z_] / fxv[a_] - 1, 匯率幫了幾點=100 * (UT[z_] / UT[a_] - usd[z_] / usd[a_]), 同期0050=tw[z_] / tw[a_] - 1))
            fr = pd.DataFrame(fr).round(4); print(fr.to_string()); fr.to_csv(f"{OUT}/B10_crash_fx.csv", index=False, encoding="utf-8-sig")
R = pd.DataFrame(rows).round(6); R.to_csv(f"{OUT}/B10_cells.csv", index=False, encoding="utf-8-sig")
if extra: pd.DataFrame(extra).T.round(4).to_csv(f"{OUT}/B10_fx_split.csv", encoding="utf-8-sig"); print(pd.DataFrame(extra).T.round(4).to_string())
pd.set_option("display.width", 250); print(R.drop(columns=["基準年化", "基準回落", "基準比值"]).round(4).to_string())
if not DRY:
    j = R[R.組 == "判定格"].iloc[0]; c1, c2 = j.台幣年化 > ANCHOR[0], j.比值 >= ANCHOR[0] / -ANCHOR[1]
    print("判定：年化 %.4f vs %.4f｜回落 %.4f vs %.4f｜比值 %.4f vs %.4f ⇒ %s" % (j.台幣年化, ANCHOR[0], j.台幣回落, ANCHOR[1], j.比值, ANCHOR[0] / -ANCHOR[1], "合格" if c1 and c2 else "另列（報酬較高、比值較差）" if c1 else "不合格（比值較好、報酬較低）" if c2 else "不合格"))
