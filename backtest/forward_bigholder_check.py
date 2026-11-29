# -*- coding: utf-8 -*-
"""forward_bigholder 驗證（⛔ 不印任何報酬或淨值數字，只印「相等幾筆／不同幾筆」）。

    cd ~/tw-p17 && PYTHONPATH=$HOME/tw-p17 ~/tw-p16/.venv/bin/python -m backtest.forward_bigholder_check \
        --data-dir <tw-stock-data e2fdcdef97 archive>/data --tmp <暫存資料夾>

 ① 訊號逐位元：HOLD 暫設 1 的 build76（＝ 前瞻用法）對 seq1 正式跑 commit 18a039e931 的 resultsBigHolderRise/freq/signals.csv：
    正式跑有的每一週、每一筆，資料日／前4週資料日／進場日／sid／升幅_pp／名次／母體／第95百分位 逐欄字串相等；只多出「60 日出場超過資料尾」的週
 ② 記帳路徑（假今天）：--start 2021-12-27（第一週資料日 2021-12-30、進場 2022-01-03 ＝ 正式跑確認段起點）
    asof 2022-06-30 ⇒ 記一批；同 asof 再跑 ⇒ 無新週、所有檔 sha256 不變；asof 2022-07-02（週六，07-01 集保已到）⇒ 等進場日；asof 2022-07-04 ⇒ 多記 1 週
    ledger 的全收版／10 檔版：進場（進場日, sid）、已出場（進場日, sid, 出場日）＝ formal/trades.csv 同版確認段同期間的筆
    nav_monthly 的全收版、10 檔版 ＝ formal/curves.csv 全收版_確認、10檔版_確認 同日（%.8g 字串）
 ③ 起點：START_MIN 下 11-20、11-27 週不記，12-04 起才記；進場日 ＝ 12-07
"""
from __future__ import annotations

import argparse
import glob
import hashlib
import io
import os
import subprocess
import sys
import time

import pandas as pd

REPO = os.path.expanduser("~/tw-p17")
sys.path.insert(0, REPO)
from backtest import forward_bigholder as F    # noqa: E402

RES = os.path.join(REPO, "backtest", "resultsBigHolderRise")
SHA_SNAP = "e2fdcdef97bd527f8c4d754bb3657434e9a9851e"
PY = sys.executable
OKS = []


def chk(name, ok, detail=""):
    OKS.append(ok)
    print(f"[{'PASS' if ok else 'FAIL'}] {name}{('｜' + detail) if detail else ''}", flush=True)


def tree_sha(d):
    h = {}
    for f in sorted(glob.glob(os.path.join(d, "*"))):
        if os.path.isfile(f):
            h[os.path.basename(f)] = hashlib.sha256(open(f, "rb").read()).hexdigest()
    return h


def run(args):
    t = time.time()
    r = subprocess.run([PY, "-m", "backtest.forward_bigholder", *args], cwd=REPO, capture_output=True, text=True,
                       env=os.environ | {"PYTHONPATH": REPO})
    if r.returncode != 0:
        print(r.stdout[-2000:], r.stderr[-3000:])
        raise SystemExit("⛔ forward_bigholder 失敗")
    return r.stdout.strip().splitlines()[-1], time.time() - t


def part1(datadir):
    RB, Bx = F.build(datadir)
    chk("build 後 HOLD 已還原 60", RB.HOLD == 60)
    cal = Bx["cal"]; rows = []
    for w in Bx["weeks"]:
        if w["status"] != "ok":
            continue
        for rk, (s, v) in enumerate(zip(w["buys"], w["d4"]), 1):
            rows.append({"資料日": w["d"].date(), "前4週資料日": (w["lag"].date() if pd.notna(w["lag"]) else ""), "進場日": cal[w["e"]].date(),
                         "sid": s, "升幅_pp": round(v * 100, 6), "當週名次": rk, "當週母體": w["uni"], "第95百分位_pp": round(w["q95"] * 100, 6)})
    buf = io.StringIO(); pd.DataFrame(rows).to_csv(buf, index=False)       # 與 researchBigHolderRise.freq 同一個 to_csv 寫法
    me = pd.read_csv(io.StringIO(buf.getvalue()), dtype=str, keep_default_na=False)
    ref = pd.read_csv(os.path.join(RES, "freq", "signals.csv"), dtype=str, keep_default_na=False, encoding="utf-8-sig")
    cols = ["資料日", "前4週資料日", "進場日", "sid", "升幅_pp", "當週名次", "當週母體", "第95百分位_pp"]
    refw = set(ref["資料日"]); mine_in = me[me["資料日"].isin(refw)].reset_index(drop=True)
    same = len(mine_in) == len(ref) and (mine_in[cols].values == ref[cols].values).all()
    nd = int((mine_in[cols].values != ref[cols].values).any(axis=1).sum()) if len(mine_in) == len(ref) else -1
    chk("① 訊號逐位元（HOLD=1 build76 vs 正式跑 freq/signals.csv）", bool(same),
        f"正式跑 {ref['資料日'].nunique()} 週 {len(ref)} 筆；前瞻同週 {len(mine_in)} 筆；不同列 {nd}")
    extra = sorted(set(me["資料日"]) - refw)
    w60 = {str(w["d"].date()) for w in Bx["weeks"] if w["status"] == "ok" and w["e"] + 60 - 1 >= len(cal)}
    chk("① 只多出 60 日出場超過資料尾的週", set(extra) == w60, f"多出 {len(extra)} 週 {extra[:1]}～{extra[-1:]}")


def part2(datadir, tmp):
    fwd = os.path.join(tmp, "fwd_hist")
    os.makedirs(fwd, exist_ok=True)
    for f in glob.glob(os.path.join(fwd, "*")):
        os.remove(f)
    base = ["--data-dir", datadir, "--sha", SHA_SNAP, "--fwd-dir", fwd, "--start", "2021-12-27"]
    l1, t1 = run(base + ["--asof", "2022-06-30"]); print("  run1:", l1)
    h1 = tree_sha(fwd)
    l2, t2 = run(base + ["--asof", "2022-06-30"]); print("  run2:", l2)
    chk("② 同 asof 重跑 ⇒ 無新週、檔案不變", l2.startswith("大戶前瞻：無新週") and tree_sha(fwd) == h1, f"{t2:.1f}s")
    l3, t3 = run(base + ["--asof", "2022-07-02"]); print("  run3:", l3)
    chk("② 週六（集保已到、進場日價量未到）⇒ 等進場日、檔案不變", l3.startswith("大戶前瞻：等進場日") and tree_sha(fwd) == h1, f"{t3:.1f}s")
    L1 = pd.read_csv(os.path.join(fwd, "ledger_full.csv"), dtype=str, keep_default_na=False, encoding="utf-8-sig")
    l4, t4 = run(base + ["--asof", "2022-07-04"]); print("  run4:", l4)
    L = pd.read_csv(os.path.join(fwd, "ledger_full.csv"), dtype=str, keep_default_na=False, encoding="utf-8-sig")
    T = pd.read_csv(os.path.join(fwd, "ledger_ten.csv"), dtype=str, keep_default_na=False, encoding="utf-8-sig")
    chk("② 新一週 ⇒ 只追加 1 列、舊列不動", len(L) == len(L1) + 1 and L.iloc[:len(L1)].equals(L1), f"{len(L1)} ⇒ {len(L)} 週")
    chk("③' 起點：第一列＝--start 後第一個集保週（2021-12-30，12-31 休市）、進場 2022-01-03", L["週資料日"].iloc[0] == "2021-12-30" and L["進場日"].iloc[0] == "2022-01-03")
    tr = pd.read_csv(os.path.join(RES, "formal", "trades.csv"), dtype=str, keep_default_na=False, encoding="utf-8-sig")
    last_e = L["進場日"].iloc[-1]
    for lab, LL, ver in (("全收版", L, "全收版"), ("10 檔版", T, "10檔版")):
        fm = tr[(tr["版"] == ver) & (tr["段"] == "確認") & (tr["進場日"] <= last_e)]
        ent = {(r["進場日"], s) for _, r in LL.iterrows() for s in r["進場"].split()}
        ex = set()
        for _, r in LL.iterrows():
            for tk in r["出場"].split():
                sid, rest = tk.split(":"); a, b = rest.split(">"); ex.add((a, sid, b))
        fe = set(zip(fm["進場日"], fm["sid"]))
        fx = {(a, s, b) for a, s, b in zip(fm["進場日"], fm["sid"], fm["賣出日"]) if b < last_e}
        chk(f"② {lab} 進場筆 ＝ 正式跑 trades", ent == fe, f"前瞻 {len(ent)}／正式 {len(fe)}")
        chk(f"② {lab} 已出場筆（含出場日）＝ 正式跑 trades", ex == fx, f"前瞻 {len(ex)}／正式 {len(fx)}")
    nav = pd.read_csv(os.path.join(fwd, "nav_monthly.csv"), dtype=str, keep_default_na=False, encoding="utf-8-sig")
    cv = pd.read_csv(os.path.join(RES, "formal", "curves.csv"), dtype=str, keep_default_na=False, encoding="utf-8-sig").set_index("date")
    eqf = sum(cv.loc[d, "全收版_確認"] == v for d, v in zip(nav["月底交易日"], nav["全收版累積淨值"]))
    eqt = sum(cv.loc[d, "10檔版_確認"] == v for d, v in zip(nav["月底交易日"], nav["10檔版累積淨值_描述"]))
    chk("② 月底淨值 ＝ 正式跑 curves（全收版、10 檔版；只比相等、不印值）", eqf == len(nav) == eqt and len(nav) >= 5,
        f"月份 {nav['月份'].iloc[0]}～{nav['月份'].iloc[-1]}｜全收版相等 {eqf}/{len(nav)}｜10 檔版相等 {eqt}/{len(nav)}")
    out = subprocess.run([PY, "-m", "backtest.forward_bigholder", "--fwd-dir", fwd, "--checkpoint"], cwd=REPO, capture_output=True, text=True,
                         env=os.environ | {"PYTHONPATH": REPO}).stdout
    print("  checkpoint:\n" + "\n".join("    " + x for x in out.strip().splitlines()))
    chk("② 檢查點只有筆數／月數／平均持股數", ("淨值" not in out) and ("報酬" not in out.replace("⛔ 只報筆數、月數、平均持股數", "")))


def part3():
    p = F.pending_weeks(["2026-11-13", "2026-11-20", "2026-11-27", "2026-12-04", "2026-12-11"], F.START_MIN, "", set())
    chk("③ 起點：11-27 以前不記、12-04 起", [d for _, d in p] == ["2026-12-04", "2026-12-11"], str([d for _, d in p]))
    p2 = F.pending_weeks(["2026-12-04", "2026-12-11"], F.START_MIN, "", {F.week_no("2026-12-04")})
    chk("③ 已記的週略過", [d for _, d in p2] == ["2026-12-11"])
    chk("③ 12-04 週進場日 ＝ 12-07", F.first_entry(["2026-12-04", "2026-12-07", "2026-12-08"], "2026-12-04") == "2026-12-07")


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--data-dir", required=True); ap.add_argument("--tmp", required=True)
    ap.add_argument("--skip1", action="store_true")
    a = ap.parse_args()
    part3()
    if not a.skip1:
        part1(a.data_dir)
    part2(a.data_dir, a.tmp)
    print(f"結果：{sum(OKS)}/{len(OKS)} PASS")
    return 0 if all(OKS) else 1


if __name__ == "__main__":
    sys.exit(main())
