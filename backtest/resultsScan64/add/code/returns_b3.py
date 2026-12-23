# -*- coding: utf-8 -*-
"""單因子第三批 S68、S69、S71a、S71b 報酬（登錄 回測 1223-1254 sha f28ced76d8d1ec27；裁定 seq544、seq546）。
由 returns_add.py 複製改成，算法逐行相同，只改三處：
  1. 門檻 0.05/76；2. S69 的比較對象＝當月有值者的平均（假訊號本來就在有值者裡打亂），對全母體的超額另列「描述」；
  3. 只收這四格（REGRESS 模式收 S31、S51、S89，用來重現已入庫的 result_b2.csv，不是新比較）。
用法：run_b3.sh …/returns_b3.py dry|real；重現：run_b2.sh …/returns_b3.py regress"""
import os, sys, time
import numpy as np, pandas as pd
import snap
from backtest import data as D
D = snap.fix()

MODE = sys.argv[1] if len(sys.argv) > 1 else "dry"
assert MODE in ("dry", "real", "regress")
t0 = time.time()
BASE = snap.BASE
FAC = os.path.join(BASE, "factors"); CACHE = os.path.join(BASE, "cache")
OUT = os.path.join(BASE, "returns_" + MODE)
OUT_M = os.path.join(OUT, "monthly"); os.makedirs(OUT_M, exist_ok=True)

EXP = ("2017-03", "2021-12"); CON = ("2022-01", "2026-08")
MIN_VAL, MIN_TOP_BIN, MIN_GROUPS = 50, 5, 24
A95 = 0.05
NC = {"72": 72, "76": 76}; K1 = "72" if MODE == "regress" else "76"
AB = {k: 0.05 / n for k, n in NC.items()}
B, BLOCK, SEED = 4000, 6, 5
COST = 0.00585
SPEC = [("S68", "籌碼", "當沖比率", "橫斷面", "high"), ("S69", "財報", "營收公布早晚（前組＝早交）", "橫斷面", "low"),
        ("S71a", "財報", "現金股利連續成長年數", "橫斷面", "high"), ("S71b", "財報", "配發率", "橫斷面", "high")]
_Y = "一年才更新一次，58 個月不等於 58 次獨立選股"
NOTE = {"S68": "前組約七成和周轉率前組相同，不能當成和周轉率無關的新證據",
        "S69": "只涵蓋活到現在的公司；更正過的公司只留最後一次申報時間；比較對象是有申報時間的公司", "S71a": _Y, "S71b": _Y}
if MODE == "regress":
    SPEC = [("S31", "籌碼", "借券賣出餘額占股本", "橫斷面", "high"), ("S51", "價值", "自由現金流殖利率", "橫斷面", "high"), ("S89", "財報", "資本支出強度", "橫斷面", "high")]
assert os.path.basename(os.path.normpath(BASE)) == ("b2" if MODE == "regress" else "b3")
KS = (K1,)


def seg_of(s):
    s = str(s)
    if EXP[0] <= s <= EXP[1]:
        return "探索"
    if CON[0] <= s <= CON[1]:
        return "確認"
    return None


P = np.load(os.path.join(CACHE, "panel.npz"))
cal = pd.DatetimeIndex(pd.to_datetime(P["cal"])); sids = [str(s) for s in P["sids"]]
VALID = P["VALID"] == 1
C = P["C"].astype(float); C[~VALID] = np.nan
if MODE == "dry":
    C = np.where(np.isfinite(C), 1.0, np.nan)          # ⛔ 乾跑：報酬全 0（保留有效／缺值樣態）
BAD = np.nan_to_num(P["BAD"]) > 0
T, N = C.shape
Cff = pd.DataFrame(C).ffill().to_numpy()
CB = np.vstack([np.zeros((1, N)), np.cumsum(BAD, 0)])
DATA_LAST = cal[np.flatnonzero(VALID.any(1))[-1]]

U_df = pd.read_parquet(os.path.join(FAC, "universe.parquet"))
me_dates = pd.DatetimeIndex(pd.to_datetime(U_df.index))
assert list(U_df.columns) == sids
U = U_df.to_numpy(bool)
me_pos = np.array([cal.get_loc(d) for d in me_dates])
NM = len(me_pos)
RM = np.full((NM, N), np.nan); hold_m = []
for i in range(NM):
    hold_m.append(str(me_dates[i].to_period("M") + 1))
    if i + 1 < NM:
        e = me_pos[i] + 1; x = me_pos[i + 1]
        RM[i] = Cff[x] / C[e] - 1
        RM[i][(CB[x + 1] - CB[e + 1]) > 0] = np.nan
hold_m = np.array(hold_m)
UM = np.array([np.nanmean(np.where(U[i] & np.isfinite(RM[i]), RM[i], np.nan)) if (U[i] & np.isfinite(RM[i])).any() else np.nan for i in range(NM)])
seg_m = np.array([seg_of(h) for h in hold_m])
if MODE == "dry":
    assert np.nanmax(np.abs(RM)) == 0, "乾跑報酬不是 0"

_IDX = {}


def cbb_idx(n):
    if n not in _IDX:
        rng = np.random.default_rng(SEED)
        nb = int(np.ceil(n / BLOCK))
        st = rng.integers(0, n, size=(B, nb))
        _IDX[n] = ((st[:, :, None] + np.arange(BLOCK)[None, None, :]) % n).reshape(B, -1)[:, :n]
    return _IDX[n]


def boot(x):
    x = np.asarray(x, float); x = x[np.isfinite(x)]; n = len(x)
    keys = ["mean", "lo95", "hi95", "loB72", "hiB72", "loB76", "hiB76", "p", "n"]
    if n < 2:
        return dict(zip(keys, [np.nanmean(x) if n else np.nan] + [np.nan] * 7 + [n]))
    m = x[cbb_idx(n)].mean(1)
    q = np.quantile(m, [A95 / 2, 1 - A95 / 2, AB["72"] / 2, 1 - AB["72"] / 2, AB["76"] / 2, 1 - AB["76"] / 2])
    p = min(1.0, 2 * min((m <= 0).mean(), (m >= 0).mean()))
    return dict(zip(keys, [x.mean(), *q, p, n]))


def cross_series(V, dirn, own=False):
    rows = []; prev_top = None; prev_ok = False
    for i in range(NM):
        u = U[i]; v = V[i]; ok = u & np.isfinite(v); nv = int(ok.sum())
        if dirn == "bin":
            top = ok & (v == 1); bot = ok & (v == 0); sv = v
        else:
            sv = v if dirn == "high" else -v
            pct = pd.Series(np.where(ok, sv, np.nan)).rank(pct=True, method="average").to_numpy()
            top = ok & (pct > 0.8); bot = ok & (pct <= 0.2)
        ntop = int(top.sum())
        usable = nv >= MIN_VAL and (ntop >= MIN_TOP_BIN if dirn == "bin" else ntop > 0)
        to = np.nan
        if usable and prev_ok and ntop > 0:
            to = 1 - (top & prev_top).sum() / ntop
        r = RM[i]; fr = np.isfinite(r)
        ex = exu = q15 = ic = np.nan
        if usable and np.isfinite(UM[i]) and (top & fr).any():
            exu = r[top & fr].mean() - UM[i]                      # 對全母體
            ex = r[top & fr].mean() - r[ok & fr].mean() if own else exu   # own：對有值者（S69）
            if (bot & fr).any():
                q15 = r[top & fr].mean() - r[bot & fr].mean()
            m = ok & fr
            if m.sum() >= 10:
                a = pd.Series(sv[m]).rank().to_numpy(); b = pd.Series(r[m]).rank().to_numpy()
                if a.std() > 0 and b.std() > 0:
                    ic = np.corrcoef(a, b)[0, 1]
        rows.append(dict(form=str(me_dates[i].date()), hold=hold_m[i], seg=seg_m[i], nuni=int(u.sum()), nval=nv, ntop=ntop,
                         ntop_ret=int((top & fr).sum()), usable=usable, turnover=to, excess=ex, excess_uni=exu, q15=q15, ic=ic))
        prev_top, prev_ok = top, usable
    d = pd.DataFrame(rows)
    d["cost_to"] = np.where(d["usable"], d["turnover"].fillna(1.0), np.nan)
    d["net"] = d["excess"] - d["cost_to"] * COST
    return d


def shuffle_V(V, rng):
    S = np.full_like(V, np.nan)
    for i in range(NM):
        ok = U[i] & np.isfinite(V[i])
        idx = np.flatnonzero(ok)
        S[i, idx] = V[i, idx][rng.permutation(len(idx))]
    return S


def summarize_cross(d):
    out = {}
    for sg in ("探索", "確認"):
        x = d[(d.seg == sg) & d.usable & d.excess.notna()]
        out[sg] = dict(n=len(x), ex=boot(x.excess), q15=boot(x.q15), ic=boot(x.ic), net=boot(x.net), exu=boot(x.excess_uni),
                       to=float(x.turnover.mean()) if x.turnover.notna().any() else np.nan, ntop=float(x.ntop.mean()) if len(x) else np.nan)
    return out


def verdict(c, k):
    b = c["確認"]["ex"]
    if c["確認"]["n"] < MIN_GROUPS:
        return "還沒測"
    if b[f"loB{k}"] > 0:
        return "正向（暫定）"
    if b[f"hiB{k}"] < 0:
        return "負向（暫定）"
    return "分不出"


def label_desc(e_exp, e_con, n_con):
    if n_con < MIN_GROUPS:
        return "還沒測"
    if e_exp["mean"] > 0 and e_con["mean"] > 0 and e_con["lo95"] > 0:
        return "正向，兩段一致"
    if e_exp["mean"] < 0 and e_con["mean"] < 0 and e_con["hi95"] < 0:
        return "負向，兩段一致"
    return "分不出"


def fmt(x, k=4):
    return round(float(x), k) if x is not None and np.isfinite(x) else np.nan


def main():
    snap.check()
    rows, shuf = [], []
    for code, cat, name, typ, dirn in SPEC:
        t1 = time.time()
        base = {"S號": code, "因子": name, "類別": cat, "型別": typ, "方向": "取高" if dirn == "high" else "取低（早交）", "比較對象": "有值者" if code == "S69" else "母體"}
        V = pd.read_parquet(os.path.join(FAC, f"{code}.parquet")).reindex(index=U_df.index, columns=sids).to_numpy(float)
        own = code == "S69"; d = cross_series(V, dirn, own); d.to_csv(os.path.join(OUT_M, f"{code}.csv"), index=False)
        c = summarize_cross(d)
        rng = np.random.default_rng(SEED)
        ds = cross_series(shuffle_V(V, rng), dirn, own)
        ds.to_csv(os.path.join(OUT_M, f"{code}_shuffle.csv"), index=False)
        cs_ = summarize_cross(ds)
        vd = {k: verdict(c, k) for k in KS}; vs = {k: verdict(cs_, k) for k in KS}
        lab = label_desc(c["探索"]["ex"], c["確認"]["ex"], c["確認"]["n"])
        for sg in ("探索", "確認"):
            z, zs = c[sg], cs_[sg]
            rows.append({**base, "段": sg, "可用月": z["n"], "前組平均檔數": fmt(z["ntop"], 1),
                         "前五分之一月超額": fmt(z["ex"]["mean"], 5), "95%下": fmt(z["ex"]["lo95"], 5), "95%上": fmt(z["ex"]["hi95"], 5),
                         **{f"Bonf{k}{s}": fmt(z["ex"][f"{e}B{k}"], 5) for k in KS for s, e in (("下", "lo"), ("上", "hi"))},
                         "自助法雙尾p(描述)": fmt(z["ex"]["p"], 5),
                         "Q1−Q5": fmt(z["q15"]["mean"], 5), "Q1−Q5_95%下": fmt(z["q15"]["lo95"], 5), "Q1−Q5_95%上": fmt(z["q15"]["hi95"], 5), "Q1−Q5_p": fmt(z["q15"]["p"], 5),
                         "IC平均": fmt(z["ic"]["mean"]), "IC_95%下": fmt(z["ic"]["lo95"]), "IC_95%上": fmt(z["ic"]["hi95"]), "IC_p": fmt(z["ic"]["p"], 5),
                         "換手": fmt(z["to"], 3), "扣成本後超額": fmt(z["net"]["mean"], 5), "扣成本_95%下": fmt(z["net"]["lo95"], 5), "扣成本_95%上": fmt(z["net"]["hi95"], 5),
                         **({"對全母體超額(描述)": fmt(z["exu"]["mean"], 5), "對全母體_95%下": fmt(z["exu"]["lo95"], 5), "對全母體_95%上": fmt(z["exu"]["hi95"], 5)} if own else {}),
                         "假訊號_可用月": zs["n"], "假訊號_月超額": fmt(zs["ex"]["mean"], 5), "假訊號_95%下": fmt(zs["ex"]["lo95"], 5), "假訊號_95%上": fmt(zs["ex"]["hi95"], 5),
                         **{f"假訊號_Bonf{k}{s}": fmt(zs["ex"][f"{e}B{k}"], 5) for k in KS for s, e in (("下", "lo"), ("上", "hi"))},
                         "假訊號_p": fmt(zs["ex"]["p"], 5),
                         "假訊號_Q1−Q5": fmt(zs["q15"]["mean"], 5), "假訊號_IC": fmt(zs["ic"]["mean"]), "假訊號_扣成本後": fmt(zs["net"]["mean"], 5),
                         "描述標籤(0053,95%)": lab if sg == "確認" else "",
                         **{f"依門檻落點(確認段,0.05/{k})": vd[k] if sg == "確認" else "" for k in KS},
                         **{f"假訊號落點(0.05/{k})": vs[k] if sg == "確認" else "" for k in KS},
                         **({"判語固定附註": NOTE[code] if sg == "確認" else ""} if code in NOTE else {})})
            shuf.append(dict(code=code, seg=sg, mean=zs["ex"]["mean"], lo95=zs["ex"]["lo95"], hi95=zs["ex"]["hi95"],
                             **{f"{e}B{k}": zs["ex"][f"{e}B{k}"] for k in KS for e in ("lo", "hi")}, n=zs["n"]))
        print(code, vd, "| shuf", vs, f"{time.time() - t1:.0f}s", flush=True)
    df = pd.DataFrame(rows)
    sh = pd.DataFrame(shuf)
    df.to_csv(os.path.join(OUT, "result_b3.csv"), index=False, encoding="utf-8-sig")
    sh.to_csv(os.path.join(OUT_M, "shuffle_cells.csv"), index=False)
    con = df[df["段"] == "確認"]
    hit = np.zeros(len(con), bool)
    for k in KS:
        hit |= con[f"依門檻落點(確認段,0.05/{k})"].astype(str).str.contains("向（暫定）").to_numpy()
    keep = df[df["S號"].isin(con.loc[hit, "S號"])]
    keep.to_csv(os.path.join(OUT, "bonf_b3.csv"), index=False, encoding="utf-8-sig")
    # 乾跑：所有描述欄檢查（不可有 inf；報酬欄應全 0；計數欄應有值）
    num = pd.DataFrame(rows).select_dtypes("number")
    assert not np.isinf(num.to_numpy()).any(), "有 inf"
    if MODE == "regress":
        old = pd.read_csv(os.path.join(BASE, "result_b2.csv"), encoding="utf-8-sig"); cs = [c for c in old.columns if c in df.columns and pd.api.types.is_numeric_dtype(old[c])]
        m = old.merge(df, on=["S號", "段"], suffixes=("_o", "")); bad = sum((~np.isclose(m[c + "_o"].astype(float), m[c].astype(float), atol=1e-9, equal_nan=True)).sum() for c in cs)
        print("重現 result_b2：列", len(m), "欄", len(cs), "不符", int(bad)); assert len(m) == 6 and bad == 0; return
    print(df.drop(columns=[c for c in df.columns if c in ("類別", "型別")]).T.to_string())
    print("MODE", MODE, "DATA_LAST", DATA_LAST.date(), "SHA", snap.SHA, f"elapsed {time.time() - t0:.0f}s")
    snap.check()


if __name__ == "__main__":
    main()
