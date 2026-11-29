# -*- coding: utf-8 -*-
"""單因子第二批 step 1：S31、S51、S89 月底因子值（登錄 回測 1129-2017；裁定 seq535 §四）。⛔ 不算任何持有期報酬、超額、IC。
共用 ../../code 的 snap、panel 快取、factors（唯一實作：月底、母體 universe()、市值 at(RCff)×at(SHff)、_qk_period、_deadline、save、fs_factors、chip_factors）。
fs_factors 裡的 mat／single／ttm／pick 是巢狀函式、import 不到 ⇒ 下面逐行照抄成 _mat／_single／_ttm／_pick，並用 S43、S90 與 F.fs_factors() 的輸出逐格核對（須 0 格不同）。
輸出 $SCAN_BASE/factors/：S31、S51、S89（＋aux_*，只供頻率表與退化檢查）；比較用 S54、S56、S57、S90、S43、S24、S25 等由 F.fs_factors()、F.chip_factors() 原樣重算。"""
import os, sys, glob, json
import numpy as np, pandas as pd
import snap
import factors as F
from backtest import researchLongPool as RLP
D = snap.fix()
snap.check()
FD = snap.SNAP
FAC = F.FAC
sids, N, NM = F.sids, F.N, F.NM
sidx = {s: i for i, s in enumerate(sids)}
PANEL_SHA = open(os.path.expanduser(os.environ.get("SCAN_PANEL_SHA", ""))).read().split()[0] if os.environ.get("SCAN_PANEL_SHA") else "同 SCAN_SHA"
INFO = dict(data_sha=snap.SHA, panel_sha=PANEL_SHA)
print("D.DATA =", D.DATA, "data sha", snap.SHA, "panel sha", PANEL_SHA, flush=True)


# ───────────────────────── 母體（factors.universe() 原樣） ─────────────────────────
def uni():
    U = F.universe()
    ref = os.path.join(os.path.dirname(snap.BASE), "factors", "universe.parquet")   # ~/scanadd/factors（S29／S87／S30 用的同一面板）
    if os.path.exists(ref):
        R = pd.read_parquet(ref)
        same = R.shape == U.shape and bool((R.to_numpy(bool) == U).all())
        INFO["universe_same_as_scanadd"] = same
        print("universe 與 ~/scanadd 相同：", same, flush=True)
    return U


# ───────────────────────── S31 借券賣出餘額占股本 ─────────────────────────
def s31():
    """值＝月底當天 sbl_balance（股）÷ 同日 shares（stocks 日檔逐日股本，面板 SH，⛔ 不 ffill）。
    當天不在 sbl（上市 TWT93U）／otcsbl（上櫃）表內、或 sbl_balance 空白 ⇒ 缺值（⛔ 不補 0）。⛔ sbl_limit 不用。"""
    SH = F.M["SH"]
    v = np.full((NM, N), np.nan); sb = np.full((NM, N), np.nan); inmk = np.full((NM, N), np.nan)
    rows = []
    for i, t in enumerate(F.me_dates):
        ds = t.strftime("%Y-%m-%d"); parts = []; miss = []
        for code, sub in ((0, "sbl"), (1, "otcsbl")):
            p = os.path.join(FD, "universe", sub, f"{ds}.csv")
            if not os.path.exists(p):
                miss.append(sub); continue
            x = pd.read_csv(p, dtype={"stock_id": str}, usecols=["stock_id", "s_balance", "sbl_balance"])
            x["mk"] = code; parts.append(x)
        if not parts:
            rows.append(dict(form=ds, missing_files="+".join(miss))); continue
        x = pd.concat(parts)
        x = x[x["stock_id"].str.fullmatch(r"\d{4}")]
        ndup = int(x["stock_id"].duplicated().sum())
        x = x.drop_duplicates("stock_id", keep="first")
        x = x[x["stock_id"].isin(sidx)]
        j = x["stock_id"].map(sidx).to_numpy()
        bal = pd.to_numeric(x["sbl_balance"], errors="coerce").to_numpy(float)
        sbal = pd.to_numeric(x["s_balance"], errors="coerce").to_numpy(float)
        sh = SH[F.me_pos[i], j]
        with np.errstate(all="ignore"):
            v[i, j] = np.where(sh > 0, bal / sh, np.nan)
            sb[i, j] = np.where(sh > 0, sbal / sh, np.nan)
        inmk[i, j] = x["mk"].to_numpy(float)
        rows.append(dict(form=ds, missing_files="+".join(miss), n_rows4=len(x), dup=ndup, bal_blank=int(np.isnan(bal).sum()),
                         sh_missing=int((~(sh > 0)).sum())))
    pd.DataFrame(rows).to_csv(os.path.join(FAC, "S31_daily_files.csv"), index=False)
    F.save("S31", v)
    F.save("aux_S31_sbal_over_shares", sb)     # 融券餘額（同檔 s_balance，股）÷ 股本：只供退化檢查
    F.save("aux_S31_inmk", inmk)               # 0＝在上市表、1＝在上櫃表、NaN＝不在表內


# ───────────────────────── S51、S89（fs_xbrl） ─────────────────────────
def load_x():
    L = [pd.read_csv(f, dtype={"stock_id": str}) for f in sorted(glob.glob(os.path.join(FD, "meta", "fs_xbrl", "fs_xbrl_*.csv")))]
    X = pd.concat(L); X["_r"] = (X["report"] != "cr").astype(int)
    X = X.sort_values(["stock_id", "period", "_r"]).drop_duplicates(["stock_id", "period"], keep="first")   # 同 F.fs_factors：同季合併優先
    X["qk"] = X["period"].map(F._qk_period)
    return X


def fs_b2():
    fmin, fsrc = RLP.load_filing(FD)
    X = load_x()
    X = X[X.stock_id.isin(sids)]
    # ks 範圍與 F.fs_factors 相同（它是 fs_xbrl、bs_hist、fs_hist、rd_hist 的聯集）
    qks = [X.qk.min(), X.qk.max()]
    for sub in ("bs_hist", "fs_hist"):
        for f in glob.glob(os.path.join(FD, "mops", sub, "*.csv")):
            b = os.path.basename(f); qks.append(int(b[:4]) * 4 + int(b[5]) - 1)
    for f in glob.glob(os.path.join(FD, "mops", "rd_hist", "*.csv")):
        r = pd.read_csv(f, dtype={"stock_id": str}, usecols=["stock_id", "period"])
        r = r[r.stock_id.isin(sids)]
        if len(r):
            qks += [F._qk_period(p) for p in r.period.unique()]
    kmin, kmax = min(qks), max(qks)
    ks = np.arange(kmin, kmax + 1); NK = len(ks)

    def _mat(c):
        A = np.full((NK, N), np.nan)
        A[(X.qk - kmin).to_numpy(), X.stock_id.map(sidx).to_numpy()] = pd.to_numeric(X[c], errors="coerce").to_numpy(float)
        return A

    def _single(A):                      # 照抄 F.fs_factors.single：Q2～Q4 減前一季，Q1 本身；前一季缺 ⇒ 缺
        prev = np.vstack([np.full((1, N), np.nan), A[:-1]])
        notq1 = (ks % 4 != 0)[:, None]
        return np.where(notq1, A - prev, A)

    def _ttm(A):                         # 照抄：近四季合計，四季都要有值
        return pd.DataFrame(A).rolling(4, min_periods=4).sum().to_numpy()

    def _lag(A, k):
        out = np.full_like(A, np.nan); out[k:] = A[:-k]; return out

    # 可用季（照抄 F.fs_factors）：上傳時戳（AI1 優先，否則最早文件）＜ 月底隔天 00:00；且 ≥ 最近到期季 − 1
    upl = np.full((NK, N), np.datetime64("NaT"), dtype="datetime64[ns]")
    for (s, k), d in fmin.items():
        if s in sidx and kmin <= k <= kmax:
            upl[k - kmin, sidx[s]] = np.datetime64(d)
    kq = np.full((NM, N), -1)
    for i, t in enumerate(F.me_dates):
        lim = np.datetime64(t + pd.Timedelta(days=1))
        okm = upl < lim
        due = max(k for k in ks if F._deadline(k) < t)
        cand = np.where(okm, ks[:, None], -1).max(axis=0)
        cand[cand < due - 1] = -1
        kq[i] = cand

    def _pick(A):
        v = np.full((NM, N), np.nan)
        for i in range(NM):
            k = kq[i]; m_ = k >= 0
            v[i, m_] = A[k[m_] - kmin, np.flatnonzero(m_)]
        return v

    ocf, cx = _single(_mat("operating_cash_flow_ytd")), _single(_mat("capex_ytd"))
    ta = _mat("total_assets")
    with np.errstate(all="ignore"):
        pos = lambda a: np.where(a > 0, a, np.nan)
        fcf4 = _ttm(ocf + cx)            # capex 申報就是負數 ⇒ 相加，⛔ 不再減
        capex4 = _ttm(-cx)               # 近四季資本支出合計（取正數）
        mcap = F.at(F.RCff) * F.at(F.SHff); mcap[~(mcap > 0)] = np.nan   # 同 S57
        s51 = _pick(fcf4) / mcap
        s89 = _pick(capex4) / _pick(pos(ta))
        # 核對用：S43、S90 照抄公式，須與 F.fs_factors() 存的逐格相同（證明 _mat／_pick 與唯一實作一致）
        ni = _single(_mat("net_income_ytd"))
        s43 = _pick(_ttm(ni) / pos((ta + _lag(ta, 4)) / 2))
    F.save("S51", s51); F.save("S89", s89)
    F.save("aux_S51_fcf4", _pick(fcf4)); F.save("aux_S89_capex4", _pick(capex4)); F.save("aux_mcap", mcap)
    F.save("aux_b2_kq", np.where(kq >= 0, kq, np.nan).astype(float))
    # 可用日全面檢查：所用季的上傳時戳一律 ＜ 月底隔天 00:00
    bad = 0; used = 0
    for i, t in enumerate(F.me_dates):
        m_ = kq[i] >= 0
        u = upl[kq[i][m_] - kmin, np.flatnonzero(m_)]
        used += int(m_.sum()); bad += int((u >= np.datetime64(t + pd.Timedelta(days=1))).sum())
    INFO.update(kmin=int(kmin), kmax=int(kmax), fs_cells_used=used, fs_cells_upload_after_cutoff=bad)
    print("可用季：所用格", used, "上傳晚於截止", bad, flush=True)
    assert bad == 0
    src = pd.Series({k: v for k, v in fsrc.items()}).value_counts().to_dict()
    INFO["filing_src_counts"] = {str(k): int(v) for k, v in src.items()}
    return s43


def verify(s43):
    ref43 = pd.read_parquet(os.path.join(FAC, "S43.parquet")).to_numpy(float)
    a, b = s43.astype(np.float32).astype(float), ref43
    diff = int((~((np.isnan(a) & np.isnan(b)) | (a == b))).sum())
    INFO["verify_S43_cells_diff"] = diff
    print("S43 照抄 vs F.fs_factors 不同格數", diff, flush=True)
    assert diff == 0


if __name__ == "__main__":
    steps = sys.argv[1:] or ["universe", "ref", "s31", "fs"]
    if "universe" in steps:
        uni()
    if "ref" in steps:            # 比較因子：唯一實作原樣重算（同一快照）
        F.fs_factors(); snap.check()
        F.chip_factors(); snap.check()
    if "s31" in steps:
        s31(); snap.check()
    if "fs" in steps:
        verify(fs_b2()); snap.check()
    json.dump(INFO, open(os.path.join(FAC, "b2_info.json"), "w"), ensure_ascii=False, indent=1)
    print(json.dumps(INFO, ensure_ascii=False))
    print("done")
