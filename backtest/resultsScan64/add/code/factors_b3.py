# -*- coding: utf-8 -*-
"""單因子第三批 step 1：S68、S69、S71a、S71b 月底因子值（登錄 回測 1223-1254 sha f28ced76d8d1ec27；裁定 seq544 §一）。⛔ 不算任何持有期報酬、超額、IC。
共用 ../../code 的 snap、panel 快取、factors（月底、母體 universe()、save、price_factors）。
輸出 $SCAN_BASE/factors/：S68、S69、S71a、S71b＋aux_*；比較用 S07、S08、S10、S81 由 F.price_factors() 原樣重算（同一面板）。
存檔值一律是「登錄方向取高」的原值，S69 例外：存「申報月 1 日 00:00 起的秒數」，方向取低（＝早交）。"""
import os, sys, json
import numpy as np, pandas as pd
import snap
import factors as F
D = snap.fix(); snap.check()
FD, FAC, sids, N, NM = snap.SNAP, F.FAC, F.sids, F.N, F.NM
sidx = {s: i for i, s in enumerate(sids)}
INFO = dict(data_sha=snap.SHA, panel_sha=open(os.path.expanduser(os.environ["SCAN_PANEL_SHA"])).read().split()[0])


def uni():
    U = F.universe()
    R = pd.read_parquet(os.path.expanduser("~/scanadd/factors/universe.parquet"))
    INFO["universe_same_as_scanadd"] = bool(R.shape == U.shape and (R.to_numpy(bool) == U).all())
    print("universe 與 ~/scanadd 相同：", INFO["universe_same_as_scanadd"], flush=True)
    assert INFO["universe_same_as_scanadd"]


BAD3 = {("2018-09-27", "3434"), ("2025-08-18", "6016"), ("2026-10-16", "6616")}     # 官方當沖 ＞ 成交量


def s68():
    """20 個交易日（結束在月底往前第 2 個交易日）當沖股數合計 ÷ 同批日子成交股數合計；只加總在當沖檔裡的日子，＜15 日 ⇒ 缺。"""
    p0, p1 = F.me_pos.min() - 21, F.me_pos.max() - 2
    days = np.arange(max(p0, 0), p1 + 1); nd = len(days); dpos = {F.cal[d].strftime("%Y-%m-%d"): i for i, d in enumerate(days)}
    X = np.full((nd, N), np.nan); FL = np.zeros((nd, N), bool); miss = []; nbad = 0
    for ds, i in dpos.items():
        for sub in ("daytrade", "otcdaytrade"):
            p = os.path.join(FD, "universe", sub, f"{ds}.csv")
            if not os.path.exists(p):
                miss.append(f"{sub}/{ds}"); continue
            x = pd.read_csv(p, dtype=str); x = x[x.stock_id.isin(sidx)]
            assert not x.stock_id.duplicated().any()
            j = x.stock_id.map(sidx).to_numpy(); sh = pd.to_numeric(x.shares, errors="coerce").to_numpy(float)
            assert np.isnan(X[i, j]).all()                     # 同一天不會兩市場都有
            X[i, j] = sh; FL[i, j] = x.flag.fillna("").ne("").to_numpy()
    V = np.full((nd, N), np.nan)
    for s, j in sidx.items():
        p = os.path.join(FD, "stocks", f"{s}.csv")
        if not os.path.exists(p):
            continue
        r = pd.read_csv(p, dtype={"date": str}, usecols=["date", "volume"]).drop_duplicates("date")
        r = r[r.date.isin(dpos)]
        V[r.date.map(dpos).to_numpy(), j] = pd.to_numeric(r.volume, errors="coerce").to_numpy(float)
    for ds, s in BAD3:
        if ds in dpos and s in sidx:
            X[dpos[ds], sidx[s]] = np.nan; nbad += 1
    ok = np.isfinite(X) & np.isfinite(V) & (V > 0)
    INFO.update(S68_missing_files=miss, S68_bad3=nbad, S68_over1=int((ok & (X > V)).sum()), S68_in_file_no_volume=int((np.isfinite(X) & ~(V > 0)).sum()),
                S68_in_file_no_volume_nonzero=int((np.isfinite(X) & (X > 0) & ~(V > 0)).sum()))
    v = np.full((NM, N), np.nan); cnt = np.zeros((NM, N)); fl = np.zeros((NM, N))
    for i in range(NM):
        hi = F.me_pos[i] - 2 - days[0] + 1; lo = hi - 20
        assert lo >= 0 and hi - lo == 20
        o = ok[lo:hi]; c = o.sum(0)
        a = np.where(o, X[lo:hi], 0).sum(0); b = np.where(o, V[lo:hi], 0).sum(0)
        with np.errstate(all="ignore"):
            v[i] = np.where(c >= 15, a / b, np.nan)
        cnt[i] = np.isfinite(X[lo:hi]).sum(0); fl[i] = FL[lo:hi].sum(0)
    F.save("S68", v); F.save("aux_S68_days", cnt); F.save("aux_S68_flagdays", fl)


def s69():
    """形成月 m：period＝m−1、申報日在 m 月 1～16 日的申報時間（自 m 月 1 日 00:00 起的秒數）；17 日以後 ⇒ 缺。"""
    v = np.full((NM, N), np.nan); late = np.zeros((NM, N)); notime = 0
    for i, t in enumerate(F.me_dates):
        p = os.path.join(FD, "meta", "revenue_filed", f"{t:%Y-%m}.csv")
        x = pd.read_csv(p, dtype=str); per = (t.to_period("M") - 1).strftime("%Y-%m")
        x = x[(x.period == per) & x.stock_id.isin(sidx)]
        assert not x.stock_id.duplicated().any()
        assert (x.filed_date.str[:7] == f"{t:%Y-%m}").all()
        nt = x.filed_time.isna(); notime += int(nt.sum()); x = x[~nt]          # 官方沒給時分秒（只有日期）⇒ 排不出先後 ⇒ 缺
        d = pd.to_datetime(x.filed_date + " " + x.filed_time)
        sec = (d - pd.Timestamp(t.year, t.month, 1)).dt.total_seconds().to_numpy(float)
        j = x.stock_id.map(sidx).to_numpy(); okd = (d.dt.day <= 16).to_numpy()
        v[i, j[okd]] = sec[okd]; late[i, j[~okd]] = 1
    INFO["S69_no_time_rows"] = notime
    F.save("S69", v); F.save("aux_S69_after16", late)


def s71():
    L = [pd.read_csv(os.path.join(FD, "meta", "dividend_split", f"{m}.csv"), dtype=str)[["date", "stock_id", "kind", "cash_div"]].assign(m=m) for m in ("twse", "tpex")]
    x = pd.concat(L); x = x[x.stock_id.isin(sidx)].copy()
    x["cash"] = pd.to_numeric(x.cash_div); assert x.cash.notna().all()
    INFO["S71_same_stock_date_rows"] = int(x.duplicated(["stock_id", "date"], keep=False).sum())
    # 轉市場的股票：同一筆事件可能上市、上櫃兩檔都有（只差小數位數；例 3454 2011-07-27）⇒ 只留一筆，金額須相同到 1e-4
    gp = x.groupby(["stock_id", "date"]).cash; assert (gp.max() - gp.min() < 1e-4).all()
    dup = x.duplicated(["stock_id", "date"], keep="first"); INFO["S71_dup_dropped"] = int(dup.sum()); x = x[~dup]
    x["y"] = x.date.str[:4].astype(int); Y0 = 2003; Y1 = int(x.y.max())
    C = np.zeros((Y1 - Y0 + 1, N)); np.add.at(C, (x.y.to_numpy() - Y0, x.stock_id.map(sidx).to_numpy()), x.cash.to_numpy())
    # 全年 EPS：fin_hist Q4 eps_ytd（同季合併 cr 優先）
    E = {}
    ndupe = 0
    for y in range(2013, Y1 + 1):
        p = os.path.join(FD, "mops", "fin_hist", f"{y}Q4.csv")
        if not os.path.exists(p):
            continue
        e = pd.read_csv(p, dtype=str, usecols=["stock_id", "period", "report", "eps_ytd"]); assert (e.period == f"{y}Q4").all()
        e = e[e.stock_id.isin(sidx)]; e["r"] = (e.report != "cr").astype(int)
        e = e.sort_values(["stock_id", "r"]).drop_duplicates("stock_id")
        a = np.full(N, np.nan); a[e.stock_id.map(sidx).to_numpy()] = pd.to_numeric(e.eps_ytd, errors="coerce"); E[y] = a
    pc = pd.read_csv(os.path.join(FD, "meta", "par_change.csv"), dtype=str); pc = pc[pc.stock_id.isin(sidx)]
    PCY = set(zip(pc.stock_id, pc.event_date.str[:4].astype(int)))
    va = np.full((NM, N), np.nan); vb = np.full((NM, N), np.nan); npar = 0; neg = np.zeros((NM, N))
    for i, t in enumerate(F.me_dates):
        K = t.year if t.month == 12 else t.year - 1
        run = np.zeros(N); alive = np.ones(N, bool)
        for k in range(8):
            c, q = C[K - k - Y0], C[K - k - 1 - Y0]
            alive &= (c > q + 1e-9) & (q > 0); run += alive
        va[i] = run
        e = E.get(K - 1)
        if e is None:
            continue
        with np.errstate(all="ignore"):
            r = np.where(e > 0, C[K - Y0] / e, np.nan)
        neg[i] = np.where(np.isfinite(e) & (e <= 0), 1, 0)
        for s, y in PCY:
            if y in (K - 1, K):
                if np.isfinite(r[sidx[s]]):
                    npar += 1
                r[sidx[s]] = np.nan
        vb[i] = r
    INFO.update(S71b_parchange_cells=npar, S71b_eps_years=[min(E), max(E)])
    F.save("S71a", va); F.save("S71b", vb); F.save("aux_S71b_epsneg", neg)


if __name__ == "__main__":      # 各步互不相依，可平行跑；每步各寫 b3_info_<步>.json
    st = sys.argv[1]
    {"uni": uni, "s68": s68, "s69": s69, "s71": s71, "price": F.price_factors}[st](); snap.check()
    json.dump(INFO, open(os.path.join(FAC, f"b3_info_{st}.json"), "w"), ensure_ascii=False, indent=1)
    print(st, json.dumps(INFO, ensure_ascii=False), "done")
