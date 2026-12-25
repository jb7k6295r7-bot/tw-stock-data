#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""`crosscheck.exright_identity_check` 的自測。**不連網、不碰真的 data/。**

⭐ 這一條釘的是**容差**：`0.011` 不是調出來的，是算出來的
（兩個價各自捨入到「分」⇒ 差值誤差上限 0.01）。
⛔ 調成 0.005 的話全庫有 16.6% 會誤報 ⇒ 這道閘門天天紅、然後被學會忽略。
"""
import io
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import crosscheck as C                                          # noqa: E402

OK = FAIL = 0
HEAD = ("date,stock_id,pre_close,ref_price,value,kind,open_base,"
        "limit_up,limit_down,ex_div_ref\n")


class Rec:
    """⛔ 假的 runlog：要能把 check 的結果**收下來**再判，不是印一印就算。"""

    def __init__(self):
        self.checks = []
        self.infos = []

    def info(self, a, b=""):
        self.infos.append((a, b))

    def check(self, a, cond, hint=""):
        self.checks.append((a, bool(cond), hint))


def ck(name, cond, hint=""):
    global OK, FAIL
    if cond:
        OK += 1
        print(f"  ok   {name}")
    else:
        FAIL += 1
        print(f"  ✗    {name}" + (f"｜{hint}" if hint else ""))


def run(rows, n_needed=0):
    """把幾列寫成假日檔跑一次；`n_needed` 是母體那條的門檻（測試用調低）。"""
    d = tempfile.mkdtemp(prefix="cc_")
    old = C._ROOT
    try:
        ex = os.path.join(d, "universe", "exright")
        os.makedirs(ex)
        io.open(os.path.join(ex, "2015-01-05.csv"), "w",
                encoding="utf-8").write(HEAD + "".join(rows))
        C._ROOT = d
        rec = Rec()
        # ⛔ 第七點②：斷言那條路若會丟例外就**接住再判**——
        #   不接住的話整支測試當場中斷，後面一條都不會跑，
        #   ⚠ 而突變報告上只會寫「崩潰」，看不出是哪一條斷言在守。
        try:
            C.exright_identity_check(rec)
        except Exception as ex:                                  # noqa: BLE001
            rec.infos.append(("⛔ 崩潰", f"{type(ex).__name__}: {ex}"))
        return rec
    finally:
        C._ROOT = old
        shutil.rmtree(d, ignore_errors=True)


def verdict(rec, key):
    for name, cond, _h in rec.checks:
        if key in name:
            return cond
    return None


def inst_cut_cases():
    """① 2026-12-01 起扣避險再比：⛔ 舊日子不扣、缺官方避險不判、非避險那塊錯了仍要抓到。"""
    import shutil
    old, tmp = C._ROOT, tempfile.mkdtemp()
    try:
        C._ROOT = tmp
        for k in ("inst", "daily", "instamt"):
            os.makedirs(os.path.join(tmp, "universe", k))
        os.makedirs(os.path.join(tmp, "history"))

        def day(d, total, hedge, mk_total, mk_hedge):
            """收盤價 100；total／hedge 單位股，mk_* 單位元。"""
            w = lambda k, s: io.open(os.path.join(tmp, "universe", k, d + ".csv"), "w",
                                     encoding="utf-8").write(s)
            w("inst", f"date,stock_id,total,dealer_hedge\n{d},1101,{total},{hedge}\n")
            w("daily", f"stock_id,close\n1101,100\n")
            if mk_hedge is not None:
                w("instamt", f"date,investor,buy,sell,net\n{d},自營商(避險),0,0,{mk_hedge}\n")
            io.open(os.path.join(tmp, "history", "market_inst.csv"), "w", encoding="utf-8").write(
                f"date,foreign,trust,dealer,total\n{d},0,0,0,{mk_total}\n")
            rec = Rec()
            C.inst_check(rec)
            return rec

        e8 = 100_000_000
        # 逐檔 500 億（其中避險 100 億）；官方合計 400 億＋避險 10 億
        a = dict(total=5 * e8, hedge=1 * e8, mk_total=410 * e8, mk_hedge=10 * e8)
        k = "三大法人逐檔加總與大盤合計相符"
        got = lambda rec: verdict(rec, k)
        ck("① 切換日起：只有避險口徑不同 ⇒ 過", got(day("2026-12-01", **a)) is True)
        ck("① 切換日前一天：同一組數字 ⇒ 不過（⛔ 舊日子不可以跟著扣）",
           got(day("2026-11-30", **a)) is False)
        ck("① 切換日起：非避險那塊錯 25% ⇒ 仍抓到",
           got(day("2026-12-02", **dict(a, mk_total=330 * e8))) is False)
        ck("① 缺官方避險金額 ⇒ 不判（⛔ 不當成 0 去判）",
           got(day("2026-12-03", **dict(a, mk_hedge=None))) is None)
    finally:
        C._ROOT = old
        shutil.rmtree(tmp)


def inst_block_cases():
    """①b 分塊比：對的過、某一塊錯了抓到、官方少一列抓到。"""
    import shutil
    old, tmp = C._ROOT, tempfile.mkdtemp()
    try:
        C._ROOT = tmp
        for k in ("inst", "otcinst", "daily", "instamt", "otcinstamt"):
            os.makedirs(os.path.join(tmp, "universe", k))
        w = lambda k, s: io.open(os.path.join(tmp, "universe", k, "2026-12-02.csv"), "w", encoding="utf-8").write(s)
        w("daily", "stock_id,close\n1101,100\n")

        def go(f=10, t=-5, s=2, drop=""):
            for a, b, nm in (("inst", "instamt", "外資及陸資(不含外資自營商)"), ("otcinst", "otcinstamt", "　外資及陸資(不含自營商)")):
                w(a, f"stock_id,foreign,trust,dealer_self\n1101,{f},{t},{s}\n")
                w(b, "investor,buy,sell,net\n" + "".join(x for x in (
                    f"{nm},6000,5000,1000\n", "投信,1000,1500,-500\n", "自營商(自行買賣),500,300,200\n") if not drop or drop not in x))
            rec = Rec()
            C.inst_block_check(rec)
            return verdict(rec, "①b 上市三大法人分塊"), verdict(rec, "①b 上櫃三大法人分塊")
        ck("①b 三塊都對 ⇒ 過", go() == (True, True))
        ck("①b 外資錯（10 ⇒ 40 股）⇒ 兩市場都抓到", go(f=40) == (False, False))
        ck("①b 投信正負號反了 ⇒ 抓到", go(t=5) == (False, False))
        ck("①b 官方少了投信那一列 ⇒ 抓到，⛔ 不當成沒事", go(drop="投信") == (False, False))
    finally:
        C._ROOT = old
        shutil.rmtree(tmp)


def main():
    inst_cut_cases()
    inst_block_cases()
    print("=" * 64)
    print("crosscheck ④ 除權息官方恆等式（不連網）")
    print("=" * 64)

    print("\n── ① 判準本體 ──")
    # ⭐ 官方真的回過的那一列（2353 宏碁 2015-01-05）：21.35 − 21.02 = 0.33
    #   而官方的 `權值+息值` 是 0.325605 ⇒ 差 0.004395，在容差內。
    good = ["2015-01-05,2353,21.35,21.02,0.325605,權,21.35,22.80,19.55,21.35\n"]
    ck("⭐ 官方真的那一列通過（差 0.0044）", verdict(run(good), "官方恆等式") is True)
    # ⛔ 反向：把 value 換成一個差 0.05 的數字 ⇒ 一定要紅
    bad = ["2015-01-05,2353,21.35,21.02,0.38,權,21.35,22.80,19.55,21.35\n"]
    ck("⛔ `value` 差 0.05 ⇒ 判不通過", verdict(run(bad), "官方恆等式") is False)
    # ⛔⛔ 最重要的反向：**欄位撿錯**（把 open_base 當成 ref_price）
    swap = ["2015-01-05,2353,21.35,21.35,0.325605,權,21.35,22.80,19.55,21.35\n"]
    ck("⛔⛔ 參考價被撿成開盤競價基準（21.35）⇒ 恆等式當場不成立",
       verdict(run(swap), "官方恆等式") is False)

    print("\n── ② ⭐ 容差是**算出來的**：0.011 不是 0.005 ──")
    # 兩個價各自捨入到分 ⇒ 差值誤差上限 0.01。這一列差 0.0084（實測 8033 2015-01-29）
    edge = ["2015-01-29,8033,13.60,13.11,0.481632,權,13.11,14.40,11.80,13.11\n"]
    ck("⭐ 差 0.0084 的真實列要**通過**（⛔ 0.005 的容差會把它誤報）",
       verdict(run(edge), "官方恆等式") is True)
    r = Rec()
    d = tempfile.mkdtemp(prefix="cc_")
    old = C._ROOT
    try:
        ex = os.path.join(d, "universe", "exright")
        os.makedirs(ex)
        io.open(os.path.join(ex, "a.csv"), "w", encoding="utf-8").write(HEAD + edge[0])
        C._ROOT = d
        C.exright_identity_check(r, tol=0.005)
    finally:
        C._ROOT = old
        shutil.rmtree(d, ignore_errors=True)
    ck("⛔ 而把容差調成 0.005，同一列就紅 ⇒ 證明這個數字有意義",
       verdict(r, "官方恆等式") is False)
    # ⭐ 有預設值的參數，一定要有一條**不傳它**的斷言（第七點③）
    ck("⭐ `tol` 不傳 ⇒ 走預設 0.011（⛔ 這是 `main()` 唯一會走的路）",
       verdict(run(edge), "官方恆等式") is True)

    print("\n── ③ ⛔ 母體：0 列跟全部通過長得一樣 ──")
    rec = run(good)
    ck("⭐ 只有 1 列 ⇒ 母體那一條要**紅**（⛔ 不是靜靜通過）",
       verdict(rec, "母體") is False)
    # ⛔ 三欄有一欄整批空掉 ⇒ 那些列不進母體 ⇒ 母體那條會叫
    empty = ["2015-01-05,2353,21.35,,0.325605,權,21.35,22.80,19.55,21.35\n"] * 3
    rec = run(empty)
    # ⛔⛔ 而這一條要**同時**排除「崩潰」：接住例外之後，
    #   「因為缺欄所以沒有 check」跟「因為炸了所以沒有 check」長得一模一樣。
    ck("⛔ `ref_price` 整批空掉 ⇒ 一列都比不了（⚠ 而恆等式那條會**不存在**，"
       "不是通過），⭐ 而且不可以是因為崩潰",
       verdict(rec, "官方恆等式") is None and not rec.checks
       and not any("崩潰" in a for a, _b in rec.infos),
       str(rec.infos))

    print("\n── ④ 目錄不在時不炸 ──")
    old = C._ROOT
    try:
        C._ROOT = os.path.join(tempfile.mkdtemp(prefix="cc_"), "nope")
        rec = Rec()
        C.exright_identity_check(rec)
        ck("⛔ 沒有 data/universe/exright ⇒ 只留一則 info，不崩潰也不假裝通過",
           not rec.checks and len(rec.infos) == 1)
    finally:
        C._ROOT = old

    # ══════════════════════════════════════════════════════════════
    # ⑤ 自營商分項恆等式：自行買賣 ＋ 避險 ＝ 自營商合計
    #
    # ⭐ 它抓得到的是**我方這一端**的錯（欄位對錯位、解析抓錯欄），
    #   ⛔ 不是「官方的數字對不對」——三個欄來自**同一發回應**。
    #   ⚠ 而那正是 CLAUDE.md 四點二③：`dealer_self` 整欄填成別的數字，
    #     **沒有任何現有閘門看得出來**。
    # ══════════════════════════════════════════════════════════════
    print("\n[⑤] 自營商分項恆等式")
    d5 = tempfile.mkdtemp(prefix="cc5_")
    old5 = C._ROOT
    try:
        C._ROOT = os.path.join(d5, "data")
        base = os.path.join(C._ROOT, "universe", "inst")
        os.makedirs(base)
        hdr = "date,stock_id,foreign,trust,dealer,total,dealer_self,dealer_hedge\n"
        # 兩天全對
        io.open(os.path.join(base, "2026-09-01.csv"), "w", encoding="utf-8").write(
            hdr + "2026-09-01,2330,1,2,30,33,10,20\n"
                  "2026-09-01,2317,1,2,-5,-2,-8,3\n")
        io.open(os.path.join(base, "2026-09-02.csv"), "w", encoding="utf-8").write(
            hdr + "2026-09-02,2330,1,2,0,3,0,0\n")
        tot, bad = C.dealer_identity()
        ck("⑤ 三列都可驗、⛔ 一列都不不符", (tot, bad) == (3, []), f"{tot}｜{bad}")
        rec = Rec()
        C.dealer_check(rec)
        ck("  ⛔ 但母體太小 ⇒ 那條「有母體可掃」要紅"
           "（⚠ 0 列跟全部通過長得一樣）",
           verdict(rec, "母體") is False, str(rec.checks))
        ck("  ⭐ 而恆等式那一條是綠的", verdict(rec, "全數成立") is True,
           str(rec.checks))

        # ⛔ 一列對錯位 ⇒ 一定要紅，而且點名是誰
        io.open(os.path.join(base, "2026-09-03.csv"), "w", encoding="utf-8").write(
            hdr + "2026-09-03,1101,1,2,30,33,10,19\n")
        tot2, bad2 = C.dealer_identity()
        ck("⛔ 一列不符 ⇒ 抓到", len(bad2) == 1, str(bad2))
        ck("  ⭐ 而且講得出**哪一天、哪一檔、三個數字各是多少**",
           bad2[0][:2] == ("2026-09-03", "1101") and bad2[0][2:] == (10, 19, 30),
           str(bad2))
        rec = Rec()
        C.dealer_check(rec)
        ck("  ⭐ `rl.check` 也跟著紅", verdict(rec, "全數成立") is False,
           str(rec.checks))
        # ⛔ 光是「紅了」不夠：報表上要**點名是哪一列**
        #   ⚠ 否則下一個人只看到「1 列不符」，得自己去 4,811,538 列裡找。
        _hint = next((h for a, _c, h in rec.checks if "全數成立" in a), "")
        ck("  ⭐⭐ 而 ✗ 的細節要**點名**（哪一天、哪一檔）"
           "⛔ 只給個數 = 叫人去 480 萬列裡自己找",
           "2026-09-03" in _hint and "1101" in _hint, repr(_hint))

        # ⚠ 空欄（還沒回補的舊檔）**不算不符**——⛔ 否則回補到一半就天天紅
        io.open(os.path.join(base, "2026-09-04.csv"), "w", encoding="utf-8").write(
            "date,stock_id,foreign,trust,dealer,total\n2026-09-04,2330,1,2,30,33\n")
        tot3, bad3 = C.dealer_identity()
        ck("⚠ 沒有那兩欄的舊檔 ⇒ **整個跳過**，⛔ 不算不符"
           "（否則回補到一半天天紅）", len(bad3) == 1 and tot3 == tot2, f"{tot3}｜{bad3}")
        # ⚠ 有欄但值是空的也一樣
        io.open(os.path.join(base, "2026-09-07.csv"), "w", encoding="utf-8").write(
            hdr + "2026-09-07,2330,1,2,30,33,,\n")
        tot4, bad4 = C.dealer_identity()
        ck("  ⭐ 欄在但值是空的也跳過（⛔ 空字串 int() 會炸）",
           len(bad4) == 1 and tot4 == tot2, f"{tot4}｜{bad4}")

        # ⭐ 上櫃那一半也要掃到（⛔ 只掃 inst 會漏掉一半的庫）
        base2 = os.path.join(C._ROOT, "universe", "otcinst")
        os.makedirs(base2)
        io.open(os.path.join(base2, "2026-09-01.csv"), "w", encoding="utf-8").write(
            hdr + "2026-09-01,6488,1,2,30,33,10,21\n")
        tot5, bad5 = C.dealer_identity()
        ck("⭐⭐ `otcinst` 也掃（⛔ 只掃 inst 會漏掉一半的庫）",
           len(bad5) == 2 and any(b[1] == "6488" for b in bad5), str(bad5))
    finally:
        C._ROOT = old5
        shutil.rmtree(d5, ignore_errors=True)

    # ══════════════════════════════════════════════════════════════
    # ⑥ 集保**兩層重疊**的那幾週要逐格相同
    #
    # ⭐ 判準本身拿**合成**資料驗（第七點第七個陷阱）：造一個兩層都有的假庫，
    #   ⛔ 不拿現場的 tdcc_hist 驗——那會把這條斷言的壽命綁在
    #     「現在剛好有那兩週重疊」上。
    # ⚠ 這一節要 pyarrow ⇒ 缺就**大聲印「這一層沒跑」**，⛔ 不算失敗（六點五）。
    # ══════════════════════════════════════════════════════════════
    print("\n[⑥] 集保兩層重疊的週")
    try:
        import pyarrow as _pa
        import pyarrow.parquet as _pq
        _HAS6 = True
    except ImportError:
        _HAS6 = False
    if not _HAS6:
        print("  ⚠⚠ **這一層沒跑**：這台沒有 pyarrow"
              "　⇒ ⛔ 不算失敗，⛔ **也不算驗過**")
    else:
        d6 = tempfile.mkdtemp()
        old6 = C._ROOT
        try:
            C._ROOT = d6
            os.makedirs(os.path.join(d6, "tdcc"))
            os.makedirs(os.path.join(d6, "tdcc_hist"))

            def _mk(days, bump=0):
                """兩層各寫一份。`bump` 不是 0 就讓 csv 的某一格跟 parquet 不同。"""
                recs = [(d, c, lv, 10 + lv, 100 * lv, 1.5)
                        for d in days for c in ("1101", "2330") for lv in (1, 2, 17)]
                _pq.write_table(_pa.table({
                    "date": _pa.array([r[0] for r in recs]),
                    "stock_id": _pa.array([r[1] for r in recs]),
                    "level": _pa.array([r[2] for r in recs], _pa.int8()),
                    "people": _pa.array([r[3] for r in recs], _pa.int64()),
                    "shares": _pa.array([r[4] for r in recs], _pa.int64()),
                    "pct": _pa.array([r[5] for r in recs], _pa.float32()),
                }), os.path.join(d6, "tdcc_hist", days[0][:4] + ".parquet"))
                for d in days:
                    with io.open(os.path.join(d6, "tdcc", d + ".csv"), "w",
                                 encoding="utf-8", newline="") as f:
                        f.write("date,stock_id,level,people,shares,pct\n")
                        for r in recs:
                            if r[0] != d:
                                continue
                            sh = r[4] + (bump if (r[1] == "2330" and r[2] == 1) else 0)
                            f.write(f"{r[0]},{r[1]},{r[2]},{r[3]},{sh},{r[5]}\n")

            _mk(["2020-01-03", "2020-01-10"])
            (wk, cells, bad), _n = C.tdcc_seam()
            ck("⑥ 兩層一致 ⇒ 不符 0", wk == 2 and cells == 12 and not bad,
               f"{wk} 週／{cells} 格／{len(bad)} 不符")

            # ⛔ 有一格不同 ⇒ 要抓到（⭐ 而且要**指得出**是哪一格）
            _mk(["2020-01-03", "2020-01-10"], bump=7)
            (wk, cells, bad), _n = C.tdcc_seam()
            ck("⛔ csv 有一格跟 parquet 不同 ⇒ 抓到",
               len(bad) == 2 and all(b[0][1] == "2330" for b in bad), str(bad[:2]))

            # ⭐ csv 多出一週（往後長）**不算**不符——⛔ 那是正常的
            with io.open(os.path.join(d6, "tdcc", "2020-02-07.csv"), "w",
                         encoding="utf-8", newline="") as f:
                f.write("date,stock_id,level,people,shares,pct\n")
                f.write("2020-02-07,1101,1,11,100,1.5\n")
            _mk(["2020-01-03", "2020-01-10"])
            (wk, cells, bad), _n = C.tdcc_seam()
            ck("⭐ csv 比 parquet 多一週（往後長）⇒ **不算**不符",
               wk == 2 and not bad, f"{wk} 週／{len(bad)} 不符")

            # ⛔⛔ 完全沒有重疊 ⇒ 母體那道要**紅**（⚠ 不是靜靜通過）
            shutil.rmtree(os.path.join(d6, "tdcc_hist"))
            os.makedirs(os.path.join(d6, "tdcc_hist"))
            _pq.write_table(_pa.table({
                "date": _pa.array(["2019-01-04"]),
                "stock_id": _pa.array(["1101"]),
                "level": _pa.array([1], _pa.int8()),
                "people": _pa.array([1], _pa.int64()),
                "shares": _pa.array([1], _pa.int64()),
                "pct": _pa.array([1.0], _pa.float32()),
            }), os.path.join(d6, "tdcc_hist", "2019.parquet"))
            rl6 = Rec()
            C.tdcc_check(rl6)
            ck("⛔⛔ 完全沒有重疊 ⇒ 母體那道**紅**（⚠ 0 格跟全部通過長得一樣）",
               any("有重疊可比" in k and c is False for k, c, _d in rl6.checks),
               str(rl6.checks))

            # ⛔ 目錄不在也不可以炸
            # ⚠ 而這一條要**接住例外再判**（第七點第二個陷阱）：
            #   不接住的話，「它炸了」會讓整支測試當場中斷、後面一條都不跑，
            #   ⛔ 而輸出裡連一個 `✗` 都不會有。
            shutil.rmtree(os.path.join(d6, "tdcc_hist"))
            try:
                got6 = C.tdcc_seam()
            except Exception as ex6:                         # noqa: BLE001
                got6 = None
                _why6 = f"⛔ 炸了：{type(ex6).__name__}: {ex6}"
            if got6 is None:
                ck("⛔ 沒有 tdcc_hist ⇒ 回 0 而不是炸掉，而且講得出原因",
                   False, _why6)
            else:
                (wk, cells, bad), note = got6
                ck("⛔ 沒有 tdcc_hist ⇒ 回 0 而不是炸掉，而且講得出原因",
                   (wk, cells, bad) == (0, 0, []) and "tdcc_hist" in note, note)
        finally:
            C._ROOT = old6
            shutil.rmtree(d6, ignore_errors=True)

    # ───── ⑦ 月營收兩條路：⛔ 這裡只驗「**每天都有人叫它**」 ─────
    #  ⚠ 判準本體的斷言在 `selftest_mops_history.py`（⭐ 唯一那一份，四點五）
    #    ⇒ ⛔ 不在這裡再寫一次合成資料——那就是第二份實作。
    #  ⭐ 這一節存在的理由是四點二⑦：函式寫好了 ≠ 它會被執行。
    print("\n── ⑦ 月營收兩條路的呼叫點 ──")
    import ast
    _src = io.open(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "crosscheck.py"), encoding="utf-8").read()
    _tree = ast.parse(_src)
    _main = next(n for n in _tree.body
                 if isinstance(n, ast.FunctionDef) and n.name == "main")
    _called = {getattr(n.func, "id", "") for n in ast.walk(_main)
               if isinstance(n, ast.Call)}
    ck("⭐⭐ `crosscheck.main()` 真的會叫 ⑦（⛔ feeds.yml 沒有 cron ⇒ "
       "掛在 mops_history 自己那邊只有手動派工才跑）",
       "revenue_twopath_check" in _called, str(sorted(x for x in _called if x)))
    _fn7 = next((n for n in _tree.body if isinstance(n, ast.FunctionDef)
                 and n.name == "revenue_twopath_check"), None)
    _calls7 = {getattr(n.func, "attr", "") for n in ast.walk(_fn7)
               if isinstance(n, ast.Call)} if _fn7 else set()
    ck("⭐ 而 ⑦ 是**叫 mops_history 那一份**（⛔ 不是自己再實作一次判準）",
       "two_path_summary" in _calls7, str(sorted(x for x in _calls7 if x)))
    _ck7 = [n for n in ast.walk(_fn7) if isinstance(n, ast.Call)
            and getattr(n.func, "attr", "") == "check"] if _fn7 else []
    ck("⭐ ⑦ 有**兩道** check：先釘母體、再判缺口"
       "（⛔ 0 期可比跟全部通過長得一樣）",
       len(_ck7) == 2, str(len(_ck7)))

    print(f"\n[selftest] 通過 {OK}｜失敗 {FAIL}")
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
