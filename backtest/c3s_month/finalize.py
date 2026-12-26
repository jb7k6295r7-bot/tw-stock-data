# -*- coding: utf-8 -*-
"""驗算判定＋收尾（⛔ 不寫 repo、不寫信箱；只寫 --stage/final/，複製由 run_c3s_month.sh 做）。
（＝ ~/us_work/c/c3s/ops/b1030/finalize.py 的一般月版：停用條件級別寫 json、換股單備註加註；去掉 10/30 補記專用字樣。）
⭐ 裁定 seq533（2026-11-29）：主要換股單與停用條件級別一律照 **C3s forward 簿**（10/30 收盤選、11/2 開盤等權起算）；
   主臂續抱簿那張照產，只當描述附件（⛔ 不當級別、不觸發減半）。

驗算（全過才出單）：
  V1 注入 ones、rand 兩次：forward 簿與主臂兩張換股單 proxy 模式除構造欄外逐欄相同、換股後持股與候補相同；C3sF 濾網（擋／不擋、SPY、200 日線）相同；
     停用條件 forward 簿級別、原因、R、D 相同；主臂判後級、原因、R12、D 相同（差 ≤ 1e−12）。
  V2 新版 e71b5bc77e 換股單前 25 欄（表頭與值）＝ 舊版 f56133f55a（兩張都比）。
  V3 C3sF 紀錄列（filter.csv 已凍結者以紀錄為準）濾網 ＝ 現算。
⇒ final/verify.json；通過 ⇒ final/repo/…（要進 repo 的檔）、final/mail.md、final/order_fwd.csv、final/holdings.csv、final/order_main.csv、
   final/commit_msg.txt、final/manifest.json；不過 ⇒ final/fail.md。退出碼：通過 0、驗算不過 3。

    python finalize.py --stage <dir> --ts YYYYMMDD-HHMM
"""
import argparse
import csv
import json
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import c3sm_common as CM  # noqa: E402

# ⭐ 使用者的決定（使用者改變決定時，由回測線改這裡；⛔ 情報線不改）。
#   月底 < FOLLOW_FROM：沒跟（美股 1129-0207、裁定 seq533 §二）
#   月底 ≥ FOLLOW_FROM：跟，每檔約 1 萬台幣（美股 1211-1635：使用者 2026-12-11 選「12/31 那期起實際跟」；之前各期照舊「沒跟」）
FOLLOW_FROM = "2026-12-01"
FIRST_FOLLOW_MONTH = "2026-12"
USER_ACTUAL_OLD = "沒跟（使用者選擇等停用條件）"
LINE_OLD = "LINE 只推一行：C3s {m} 月換股單已出（你目前沒跟，等停用條件判完再決定）；⛔ 不推買進股數"
USER_ACTUAL_FOLLOW = "跟（每檔約 1 萬台幣；費用照 IB：每筆 max(0.35, 0.0035×股數) 美元＋結算費 0.0002×股數，賣出另加 SEC 費 0.0000206×金額；約每邊 0.11～0.12%，裁定 seq558 §四）"
LINE_FOLLOW = ("LINE 推 C3s {m} 月換股單：{first}代號（IB 全名）＋股數＋執行時點（下一交易日美股開盤，台北 22:30；夏令 21:30）；"
               "股數＝1 萬台幣 ÷ 月底收盤 ÷ 當日美元兌台幣，整股、無條件捨去；一股就超過 1 萬台幣的推 1 股並標「超過 1 萬」，不另外湊；"
               "第一行警語照舊；停用條件級別升到 1 或 2 時照登錄減半或停買，LINE 寫清楚（美股 1211-1635）")
FIRST_NOTE = "使用者目前 0 檔，照下面「換股後完整持股」8 檔從頭建倉（不是只做當期買賣）；"

ap = argparse.ArgumentParser()
ap.add_argument("--stage", required=True)
ap.add_argument("--ts", required=True)
a = ap.parse_args()
S = json.load(open(os.path.join(a.stage, "summary.json"), encoding="utf-8"))
M = S["月底"]; MD = M.replace("-", ""); C = S["資料commit"]
FOLLOW = M >= FOLLOW_FROM
USER_ACTUAL = USER_ACTUAL_FOLLOW if FOLLOW else USER_ACTUAL_OLD
LINE_FOR_INTEL = LINE_FOLLOW.replace("{first}", FIRST_NOTE if M[:7] == FIRST_FOLLOW_MONTH else "賣、買各檔") if FOLLOW else LINE_OLD
FIN = os.path.join(a.stage, "final")
shutil.rmtree(FIN, ignore_errors=True); os.makedirs(FIN)
TOL = 1e-12
BOOKS = ("forward", "main")
BN = {"forward": "forward 簿", "main": "主臂續抱簿（描述）"}
chk, bad = [], []


def ok(name, cond, detail=""):
    chk.append({"項": name, "過": bool(cond), "說明": detail})
    if not cond:
        bad.append(f"{name}：{detail}")


def feq(x, y):
    return (x is None and y is None) or (x is not None and y is not None and abs(x - y) <= TOL)


# V1
fz = S["C3sF"]["現算"]; ma = S["停用條件"]["主臂"]; fw = S["停用條件"]["前瞻②"]
CK = "空槽候補（前10% 未持有、依 MOM 序；現金不足或開盤無效所以沒買）"
for kind in ("ones", "rand"):
    p = os.path.join(a.stage, f"inj_{kind}", "inject.json")
    if not os.path.exists(p):
        ok(f"注入 {kind}", False, "沒有 inject.json"); continue
    J = json.load(open(p, encoding="utf-8"))
    for b in BOOKS:
        px = J[b]["proxy"]; vo = S["換股單"][b]["view舊"]
        ok(f"注入 {kind}：{BN[b]}換股單（proxy）除構造欄外相同", px["除構造欄外相同"], json.dumps(px["不同欄"], ensure_ascii=False))
        ok(f"注入 {kind}：{BN[b]}候補相同", px["候補"] == vo[CK], f"{px['候補']} vs {vo[CK]}")
        ok(f"注入 {kind}：{BN[b]}換股後持股相同", px["換股後持股"] == vo["換股後持股"], f"{px['換股後持股']} vs {vo['換股後持股']}")
        au = J[b]["auto"]
        chk.append({"項": f"注入 {kind}：{BN[b]} auto（{au['實際模式']}，假開盤價成交）", "過": None,
                    "說明": "只記錄、不當判準；不同欄：" + json.dumps([c for c, _, _ in au["不同欄"]], ensure_ascii=False)})
    fr = J["C3sF filter 列"] or {}
    ok(f"注入 {kind}：C3sF 濾網相同", fr.get("濾網") == fz["濾網"] and fr.get("SPY還原收盤") == fz["SPY還原收盤"] and fr.get("SPY200日線") == fz["SPY200日線"],
       f"{fr.get('濾網')}／{fr.get('SPY還原收盤')}／{fr.get('SPY200日線')} vs {fz['濾網']}／{fz['SPY還原收盤']}／{fz['SPY200日線']}")
    jf = J["前瞻②"]
    ok(f"注入 {kind}：停用條件 forward 簿相同", jf["級別"] == fw["級別"] and jf["原因"] == fw["原因"] and feq(jf.get("R"), fw["R"]) and feq(jf.get("D"), fw["D"]),
       f"{jf} vs {fw['級別']}／{fw['原因']}")
    jm = J["主臂"]
    ok(f"注入 {kind}：停用條件主臂（描述）相同", jm["判後級"] == ma["判後級"] and jm["原因"] == ma["原因"] and abs(jm["R12"] - ma["R12"]) <= TOL
       and abs(jm["D"] - ma["D"]) <= TOL and jm["月序"] == ma["月序"], f"級 {jm['判後級']}／{jm['原因']} vs {ma['判後級']}／{ma['原因']}")
# V2
for b in BOOKS:
    ro = list(csv.reader(open(S["換股單"][b]["舊版raw"]["路徑"], encoding="utf-8-sig")))
    rn = list(csv.reader(open(S["換股單"][b]["新版raw"]["路徑"], encoding="utf-8-sig")))
    ok(f"{BN[b]}：新版前 25 欄表頭相同", ro[0][:25] == rn[0][:25], "")
    ok(f"{BN[b]}：新版前 25 欄值相同", ro[1][:25] == rn[1][:25],
       json.dumps([(ro[0][i], ro[1][i], rn[1][i]) for i in range(25) if ro[1][i] != rn[1][i]], ensure_ascii=False))
    ok(f"{BN[b]}：新版多一欄「全名」在備註前", rn[0][25:] == ["全名", ro[0][25]] and rn[1][26] == ro[1][25], str(rn[0][25:]))
# V3
led = S["C3sF"]["紀錄列"] or {}
ok("C3sF 紀錄列 ＝ 現算濾網", led.get("濾網") == fz["濾網"], f"紀錄 {led.get('濾網')} vs 現算 {fz['濾網']}")
PASS = not bad
ver = {"月底": M, "通過": PASS, "不過": bad, "檢查": chk, "資料commit": C, "記錄時間": S["記錄時間"], "ts": a.ts}
json.dump(ver, open(os.path.join(FIN, "verify.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
if not PASS:
    with open(os.path.join(FIN, "fail.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(f"- {b}" for b in bad) + "\n")
    print("驗算不過：" + "；".join(bad))
    sys.exit(3)

# ── 收尾：換股單加註、完整持股、級別 json ──
fline = fw["一行"]; mline = ma["一行"]
MAIN_TAG = "主臂續抱簿（描述；seq533：⛔ 不當級別、不觸發減半）"
src_note = f"程式 {CM.OLD_REV}；資料 us-stock-data {C[:10]} 截至 {M}（成分／價格欄的「881c86a」是舊程式寫死字樣）；注入 M 之後假列驗算相同（run_c3s_month.sh）"
note = {"forward": f"；{src_note}；使用者實際：{USER_ACTUAL}；{fline}（forward 簿，裁定 seq533）；主臂續抱簿（描述）{mline}",
        "main": f"；{MAIN_TAG}；{src_note}；主臂級別（描述）{mline}；級別以 forward 簿為準：{fline}"}
OPSR = "backtest/resultsUSC/C3s/ops"
dst = {("forward", "舊版"): f"{OPSR}/order_{MD}_forward.csv", ("forward", "新版"): f"{OPSR}/order_{MD}_forward_names.csv",
       ("main", "舊版"): f"{OPSR}/order_{MD}.csv", ("main", "新版"): f"{OPSR}/order_{MD}_names.csv"}
outs = {}
for (b, tag), rel in dst.items():
    rows = list(csv.reader(open(S["換股單"][b][f"{tag}raw"]["路徑"], encoding="utf-8-sig")))
    rows[1][-1] += note[b]
    q = os.path.join(FIN, "repo", rel); os.makedirs(os.path.dirname(q), exist_ok=True)
    with open(q, "w", encoding="utf-8-sig", newline="") as f:
        csv.writer(f).writerows(rows)
    outs[(b, tag)] = q
HCOLS = ["槽", "代號", "全名", "全名來源", "目標權重", "本期動作", "月底排名"]
hold = S["完整持股"]
hp = os.path.join(FIN, "repo", f"{OPSR}/holdings_{MD}_forward.csv")
with open(hp, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f)
    w.writerow(["月底", "簿"] + HCOLS + ["使用者實際", "備註"])
    for h in hold:
        w.writerow([M, "forward"] + [("" if h[c] is None else h[c]) for c in HCOLS] + [USER_ACTUAL,
                   "8 槽等權、每槽目標 12.5%（從頭建倉時照此；紙上簿既有部位不再平衡，K.book 原式）；空槽 ＝ 現金；⚠ 全名下單前在 IB 輸入代號確認"])
pct = lambda v: None if v is None else f"{v * 100:+.1f}%"
lvj = {"件": f"USREG-C3s 停用條件 {M} 月底級別（監控規則、⛔ 不計 N）",
       "簿": "forward 簿（裁定 seq533；登錄 sha 27ccc901c3ec31ed §一：10/30 收盤選股、11/2 開盤等權起算；researchUSC3s_stop.month_level，D 自起點以來最高點、T1 未滿 6 個月不判）",
       "月底": M, "級別": fw["級別"], "原因": fw["原因"], "恢復級1": fw.get("恢復級1"), "本月變動": fw.get("本月變動"),
       "R_類": fw.get("R_類"), "R": fw["R"], "R_百分比": pct(fw["R"]), "D": fw["D"], "D_百分比": pct(fw["D"]),
       "x": S["停用條件"]["x"], "Dmax": S["停用條件"]["Dmax"], "警戒線 0.8×Dmax": 0.8 * S["停用條件"]["Dmax"], "一行": fline,
       "動作": (S["停用條件"]["ACT"].get(str(fw["級別"])) if fw["級別"] is not None else "未生效"), "生效": f"{M} 的下一交易日開盤起",
       MAIN_TAG: {"月序": ma["月序"], "R_類": ma["R_類"], "R12": ma["R12"], "R12_百分比": pct(ma["R12"]), "D": ma["D"], "D_百分比": pct(ma["D"]),
                  "T1": ma["T1"], "T2警戒": ma["T2警戒"], "T2停用": ma["T2停用"], "判前級": ma["判前級"], "判後級": ma["判後級"], "原因": ma["原因"], "一行": mline},
       "使用者實際": USER_ACTUAL,
       "⚠ 資料": f"us-stock-data {C[:10]} 截到 {M}（快照 {S['資料根']}）；live 會刪離開指數代號的檔（倖存者偏差，見 10/30 期信）",
       "world": {"路徑": S["world"]["路徑"], "sha256": S["world"]["sha256"], "cal 最後": S["world"]["cal最後"]},
       "程式": f"{CM.OLD_REV}（worktree ~/c3s_f561）", "驗算": "注入 M 之後假列（全 1、亂數）：兩張換股單 proxy、C3sF 濾網、停用條件級別相同", "算於": f"{S['記錄時間']}（台北）"}
lp = os.path.join(FIN, "repo", f"backtest/resultsUSC/C3s/stop/level_{MD}.json"); os.makedirs(os.path.dirname(lp), exist_ok=True)
json.dump(lvj, open(lp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
for sub, names in (("us_c3sf", ("filter.csv", "monthly.csv", "state.json", "runlog.md")), ("us_c11", ("monthly.csv", "state.json", "runlog.md"))):
    for nm in names:
        s_ = os.path.join(a.stage, sub, nm)
        if os.path.exists(s_):
            d_ = os.path.join(FIN, "repo", "backtest", "forward", sub, nm); os.makedirs(os.path.dirname(d_), exist_ok=True)
            shutil.copy2(s_, d_)
shutil.copy2(outs[("forward", "新版")], os.path.join(FIN, "order_fwd.csv"))      # 信箱 c3s_<M>_order.csv（forward 簿、含全名欄）
shutil.copy2(hp, os.path.join(FIN, "holdings.csv"))                            # 信箱 c3s_<M>_holdings.csv
shutil.copy2(outs[("main", "新版")], os.path.join(FIN, "order_main.csv"))      # 信箱 c3s_<M>_main_描述.csv
files = sorted(os.path.relpath(os.path.join(dp, f), os.path.join(FIN, "repo")) for dp, dn, fn in os.walk(os.path.join(FIN, "repo")) for f in fn)
open(os.path.join(FIN, "repo_files.txt"), "w", encoding="utf-8").write("\n".join(files) + "\n")
man = {f"換股單 {BN[b]} {t} raw": S["換股單"][b][f"{t}raw"]["sha256"] for b in BOOKS for t in ("舊版", "新版")}
man.update({f: CM.sha256f(os.path.join(FIN, "repo", f)) for f in files})
man["world.npz"] = S["world"]["sha256"]
json.dump(man, open(os.path.join(FIN, "manifest.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

# ── 信（_營量觀察/c3s_<M>.md）──
vn = S["換股單"]["forward"]["view新"]; vm = S["換股單"]["main"]["view新"]
fmt_s = lambda v: [f"{x['代號']}（{x['全名']}）：{x['原因']}，月底排名 {x['月底排名'] or '—'}" for x in v["賣"]]
fmt_b = lambda v: [f"{x['代號']}（{x['全名']}）：月底排名 {x['月底排名']}" for x in v["買（依序）"]]
sells, buys = fmt_s(vn), fmt_b(vn)
cand = vn[CK]
fzr = S["C3sF"]["紀錄列"]
sp = lambda s: f"{float(s):.2f}"
mon = int(M[5:7])
L = ["尚未驗證（看過段、集中度高），試單金額自行控制", "",
     "給情報：" + LINE_FOR_INTEL.format(m=mon), "",
     f"# 件｜美股情報 ← 回測線：C3s 換股單（forward 簿）{M} 月底 → 下一交易日開盤", "",
     f"**寄件**：回測線（run_c3s_month.sh 自動）　**台北時戳**：{a.ts[:4]}-{a.ts[4:6]}-{a.ts[6:8]} {a.ts[9:11]}:{a.ts[11:13]}", "",
     "## 換股單（C3s forward 簿；裁定 seq533）",
     f"- **月底**：{M}（收盤量測）；**執行**：下一交易日開盤；成交價口徑：e 開盤 ≈ 月底收盤",
     "- **賣**：" + ("；".join(sells) if sells else "無"),
     "- **買（依序）**：" + ("；".join(buys) if buys else "無"),
     f"- **空槽**：{vn['空槽']}" + (f"（候補 {'、'.join(cand)}：現金不足或開盤無效所以沒買）" if cand else ""),
     f"- **使用者實際**：{USER_ACTUAL}",
     f"- ⚠ {vn['⚠ 全名']}", "",
     f"## 換股後完整持股（8 槽等權，每槽目標 12.5%；要從頭建倉時照這張）", "",
     "| 槽 | 代號 | 全名 | 目標權重 | 本期動作 | 月底排名 |", "|---|---|---|---|---|---|"]
L += [f"| {h['槽']} | {h['代號']} | {h['全名']} | {h['目標權重']} | {h['本期動作']} | {h['月底排名'] if h['月底排名'] is not None else '—'} |" for h in hold]
L += ["", f"- 同一份：`_營量觀察/c3s_{M}_holdings.csv`；紙上簿既有部位不再平衡（K.book 原式），12.5% 是從頭建倉的目標。", "",
      "## 停用條件（照 forward 簿）",
      f"- **{fline}**",
      "- forward 簿紙上淨值：D 從 11/2 起點以來的最高點算；T1 未滿 6 個月不判（裁定 seq533）。", "",
      "## C3sF 濾網",
      f"- **{fzr['濾網']}**：SPY 還原收盤 {sp(fzr['SPY還原收盤'])}、200 日線 {sp(fzr['SPY200日線'])}（{'被擋 ⇒ 下一換股日不新買' if fzr['濾網'] == '擋' else '不擋'}；C3sF 是前瞻紙上紀錄，不影響換股單）", "",
      "## 描述：主臂續抱簿（⛔ 不當級別、不觸發減半）",
      f"- 主臂級別（描述）：{mline}",
      f"- 主臂換股單（描述）：賣 {len(vm['賣'])}、買 {len(vm['買（依序）'])}、換股後 {len(vm['換股後持股'])} 檔＋空 {vm['空槽']} 槽；附件 `_營量觀察/c3s_{M}_main_描述.csv`", "",
      "## 檔案與 sha256",
      f"- forward 簿換股單（含全名欄、已加註）：`_營量觀察/c3s_{M}_order.csv`　{man[f'{OPSR}/order_{MD}_forward_names.csv'][:16]}…",
      f"- forward 簿換股單舊版（repo `order_{MD}_forward.csv`）：加註後 {man[f'{OPSR}/order_{MD}_forward.csv'][:16]}…（加註前 {man['換股單 forward 簿 舊版 raw'][:16]}…）",
      f"- 完整持股 `holdings_{MD}_forward.csv`：{man[f'{OPSR}/holdings_{MD}_forward.csv'][:16]}…",
      f"- 停用條件級別 `level_{MD}.json`：{man[f'backtest/resultsUSC/C3s/stop/level_{MD}.json'][:16]}…",
      f"- 主臂（描述）`order_{MD}.csv`：加註前 {man['換股單 主臂續抱簿（描述） 舊版 raw'][:16]}…",
      f"- C3sF filter.csv：{man.get('backtest/forward/us_c3sf/filter.csv', '')[:16]}…",
      f"- world.npz：{man['world.npz'][:16]}…", "",
      "## 怎麼產的",
      f"- 程式 {CM.OLD_REV}（10/17 版，裁定指定）：`researchUSC3s_ops --month {M} --book forward`；新版 {CM.NEW_REV} 只多「全名」欄，前 25 欄逐字相同。",
      f"- 資料 us-stock-data {C[:10]}，全部截到 ≤ {M}；世界 cal 最後一天 {M}。",
      "- 注入驗算：尾端加 M 之後假列（全設 1、亂數各一次），兩張換股單、C3sF 濾網、停用條件級別都相同。", "",
      "描述，不是買賣建議", "", "— 回測線"]
open(os.path.join(FIN, "mail.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
nb = len(vn["買（依序）"]); ns = len(vn["賣"]); nh = len(vn["換股後持股"])
msg = (f"美股 C3s 月底換股單 {M}（forward 簿，seq533；run_c3s_month.sh）：賣 {ns}、買 {nb}、持股 {nh} 檔＋空 {vn['空槽']} 槽；C3sF 濾網{fzr['濾網']}；"
       f"停用條件（forward 簿）{fline}；主臂續抱簿只當描述；程式 {CM.OLD_REV}、us-stock-data {C[:10]} 截至 {M}、注入假列驗算相同\n\n"
       "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>\n")
open(os.path.join(FIN, "commit_msg.txt"), "w", encoding="utf-8").write(msg)
print(f"驗算通過｜forward 簿 賣 {ns} 買 {nb} 持股 {nh} 空 {vn['空槽']}｜濾網 {fzr['濾網']}｜{fline}｜主臂（描述）{mline}")
