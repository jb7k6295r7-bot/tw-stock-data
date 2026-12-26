#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""selftest_workflows.py — 驗每一支 workflow 的 **YAML ＋ 裡面每一段 shell**。

## ⛔ 為什麼會有這一支：1 小時 50 分鐘

2026-09-10 run 34426373917（甲的第一批，2015 全年）：

    「回補」   ✅ success   01:41 → 03:31（**1 小時 50 分**）
    「Commit」 ❌ failure   03:31 → 03:31（**1 秒**）
      /home/runner/.../f5803943.sh: line 82: **syntax error: unexpected end of file**

⇒ **不是 git 的問題，是我的 shell 少了一個 `fi`。**
我用 Python 批次改 workflow 時，把 `if/else` 的 `else` 區塊從中間切掉，
**closing `fi` 一起被切走了**。

⚠ 而我當時「驗過」了——我跑的是 `yaml.safe_load()`。
⛔ **YAML 合法不代表裡面的 shell 合法**：對 YAML 來說 `run:` 只是一個字串。
⇒ 那一步從寫出來的那一刻就是壞的，**任何一趟都會失敗**，
  而我讓它帶著 1 小時 50 分鐘的資料去撞。

## ⇒ 這一支做兩件事

1. ⭐ **每一個 `run:` 區塊都通得過 `bash -n`**（只檢查語法，不執行）
2. 共用 `.sh` 也驗

## ⛔ 為什麼不用 PyYAML

第一版 `import yaml`。⚠ 本機有、**runner 上沒有**：

    ModuleNotFoundError: No module named 'yaml'

⇒ **我加的守門自己把管線弄壞了**（run 34434697153）。
⭐ 但它在 **90 秒**失敗，不是 1 小時 50 分——分批＋前置實測的設計是對的。

⇒ 改成**零相依**：自己按縮排掃出 `run:` 區塊。
⛔ 這一支的用途是驗 shell，不是驗 YAML；
  而 YAML 壞掉 GitHub 自己會拒收（那是**大聲**失敗），不需要我攔。

⚠ `${{ ... }}` 在 shell 眼裡不是語法 ⇒ 驗之前先換成佔位字串，
⛔ 不換的話它會誤報，然後這支檢查就會被學會忽略。
"""
import ast
import glob
import io
import os
import re
import subprocess
import sys
import tempfile

EXPR = re.compile(r"\$\{\{[^}]*\}\}")
OK = FAIL = 0


def ck(name, cond, hint=""):
    global OK, FAIL
    if cond:
        OK += 1
        print(f"  ok   {name}")
    else:
        FAIL += 1
        print(f"  ✗    {name}" + (f"｜{hint}" if hint else ""))


def run_blocks(path):
    """→ [(步驟名, shell 原文)]。⛔ 零相依：按縮排掃，不 import yaml。

    要處理的兩種寫法：

        - name: X          - name: Y
          run: |             run: python foo.py
            line1
            line2
    """
    out, name = [], "(無名)"
    lines = io.open(path, encoding="utf-8").read().splitlines()
    i, steps_indent = 0, None
    while i < len(lines):
        ln = lines[i]
        # ⛔ 只認「`steps:` 底下」的 `run:`。
        #   實測代價：`suspend_run.yml` 的 **job 名字就叫 `run`**
        #   （`jobs:` → `  run:`）⇒ 第一版把整個 job 當成一段 shell 吞下去，
        #   然後報「syntax error near unexpected token `('」——
        #   ⚠ **一個假的失敗，而它長得跟真的一模一樣。**
        #   ⭐ 而這正是這支要防的那一族：判準太寬 ⇒ 抓到不該抓的。
        m = re.match(r"^(\s*)steps:\s*$", ln)
        if m:
            steps_indent = len(m.group(1))
        m = re.match(r"^\s*-?\s*name:\s*(.+?)\s*$", ln)
        if m:
            name = m.group(1).strip().strip('"\'')
        m = re.match(r"^(\s*)-?\s*run:\s*(.*)$", ln)
        if m and steps_indent is not None and len(m.group(1)) > steps_indent:
            indent, rest = len(m.group(1)), m.group(2).strip()
            if rest and rest not in ("|", ">", "|-", ">-"):
                out.append((name, rest))           # 單行寫法
            else:
                body, i = [], i + 1
                while i < len(lines):
                    cur = lines[i]
                    if cur.strip() and (len(cur) - len(cur.lstrip())) <= indent:
                        break
                    body.append(cur)
                    i += 1
                out.append((name, "\n".join(body)))
                continue
        i += 1
    return out


# ══════════════════════════════════════════════════════════════════
# ⛔⛔ 同一個 `run:` 裡的多行會**連坐**（`set -e`），而它已經吃掉東西了
#
# 2026-09-15 現場證據：`daily.yml`「除權息與減資（當月）」是五行裸跑，
#   `feeds:exright`／`reduce`／`parvalue`／`etfsplit` 四塊都是**今天 00:17**，
#   ⛔ 而第五行寫的 `otcparvalue` 那一塊停在 **2026-09-11**
#   ⇒ ⚠ 四天沒跑，而 run 是綠的、那一步也沒有紅。
#
# ⇒ 而全 repo 掃一次：**34 個**多呼叫的 run 區塊沒有 RC-GUARD。
# ⛔ 不能一次機械式全改：其中有些是**有順序相依**的（前一行的產出是後一行的輸入）
#   ⇒ 讓失敗的那一行後面照樣跑，可能寫出**錯的資料**，而那比連坐更糟。
#
# ⇒ ⭐ 所以這一道是一個**只能往下的台帳**（跟 `lowwater.DOWN` 同一個道理）：
#     ① 名單**外**出現新的沒守護區塊 ⇒ 紅（⛔ 不准再欠新的）
#     ② 名單**裡**的區塊已經守護好了 ⇒ 也紅（⭐ 逼人把名單刪短）
#   ⚠ 只做①的話名單會永遠停在 34：修好了沒有人會去刪它。
# ══════════════════════════════════════════════════════════════════
def _is_gate(ln):
    """這一發 python 是不是【自測閘門】。⛔ 比被呼叫的腳本，不是整行文字。

    ⭐ `python selftest_x.py` 與 `python ci_step.py selftest_x.py` 都算；
    ⛔ 只要同一行還叫了別的 .py 就不算（那不是純閘門）。
    """
    scripts = [p for p in ln.split() if p.endswith(".py") and p != "ci_step.py"]
    return bool(scripts) and all(
        os.path.basename(p).startswith("selftest_") for p in scripts)


def _drop_leading_gates(calls):
    """把【開頭連續的】自測呼叫拿掉再判。

    ⛔⛔ 為什麼：閘門必須連坐（判準壞了就不可以往下抓），
      ⚠ 而「每發都要 || RC=」會要求它被守起來 ⇒ 兩條互相矛盾。
    ⭐ 只放過【開頭連續】的那幾發：⛔ 夾在中間或後面的自測呼叫不算閘門。
    """
    i = 0
    while i < len(calls) and _is_gate(calls[i]):
        i += 1
    return calls[i:]


KNOWN_UNGUARDED = {
    # ⭐ 2026-09-23 還掉四筆（兩段式抓取，⛔ 沒有 selftest 閘門 ⇒ 可以全守）：
    #   全市場三大法人（上櫃 TPEx）／面額變更／ETF 分割／漲跌家數
    #   ⇒ 病根與現場證據見 `backfill_coupled_blocks()` 上面那一段。
    # ⚠ 另六步也守了 feeds.py，⛔ 但它們開頭的 selftest 是【閘門】必須連坐
    #   ⇒ 依這一份的判準它們仍然算「沒守門」，所以**留在名單裡**。
    # ⭐⭐ 2026-09-24 一次還掉 10 筆：判準學會認【閘門】了
    #   （`_drop_leading_gates`）⇒ 開頭連續的自測呼叫不再被要求守門。
    #   ⚠ 而「是不是多呼叫區塊」仍然用全部呼叫數判 ⇒ 台帳的份量沒有被稀釋
    #     （⛔ 第一版把閘門拿掉之後才數，台帳 30 掉到 3，逼人去調小那個 20）。
    # ⇒ ⭐ 名單由程式重生成，⛔ 不是手抄（手抄會漏掉三筆同名不同檔的）。
    ('backfill.yml', '回補'),
    ('backfill.yml', '興櫃單日修補（把被刪掉的那一天補回去）'),
    ('daily.yml', '上櫃減資對帳'),
    ('daily.yml', '上櫃減資／除權息的官方判準（各一發請求）'),
    ('daily.yml', '上櫃除權息判準（官方當日，逐日累積）'),
    ('daily.yml', '停止買賣中的名單（上市，⛔ 沒有歷史、漏一天永久少一天）'),
    ('daily.yml', '母體漏列規模（六張官方清單差集，不連外）'),
    ('daily.yml', '無成交列水位（哪幾天已是新語意，不連外）'),
    ('daily.yml', '發行股數對帳（上櫃，官方個股市值排行）'),
    ('daily.yml', '算還原因子'),
    ('daily.yml', '終止上市（下市）清單'),
    ('daily.yml', '逐日 feed 的列數閘門（只讀，不連外）'),
    ('daily.yml', '還原因子 vs 交易所漲跌停（只讀，不連外）'),
    ('feeds.yml', '上櫃減資歷史（官方公告區）＋逐筆掃我方 data/adj 缺哪些'),
    ('feeds.yml', '上櫃除權息歷史（官方公告區，只寫判準檔）'),
    ('feeds.yml', '上櫃除權息與減資（FinMind 回補｜⛔ 免費層）'),
    ('feeds.yml', '上櫃除權息與減資（只補指定的幾檔｜⛔ 免費層）'),
    ('feeds.yml', '回補'),
    ('feeds.yml', '核對每一天的內容'),
    ('feeds.yml', '算還原因子'),
}


def check_rc_debt(files):
    """⭐ 沒有 RC-GUARD 的多呼叫區塊：**只准變少**。"""
    now = set()
    for f in files:
        short = os.path.basename(f)
        for name, body in run_blocks(f):
            # ⛔⛔ 2026-09-23：這裡原本也是逐【實體行】看，而本 repo 的長指令
            #   用反斜線續行、**守門寫在最後一行的行尾** ⇒ 守好了照樣被算成欠債
            #   ⇒ 修好的四步從名單刪掉之後，這一道反而報「新欠的」。
            #   ⭐ 判準抽成一份（第四點五）：跟 `_rc_check` 共用 `_logical_lines()`。
            calls = [ln for ln in _logical_lines(body)
                     if re.match(r"^python\s", ln) and "|| true" not in ln]
            # ⭐ 開頭連續的自測呼叫是【閘門】⇒ 不要求它守門（理由見 `_drop_leading_gates`）
            # ⛔⛔ 而「是不是多呼叫區塊」仍然用【全部】呼叫數判：
            #   ⚠ 第一版把閘門拿掉之後才數 ⇒ 只剩一發的區塊整個不算
            #     ⇒ 台帳 30 筆掉到 3 筆 ⇒ 同一支裡「≥20 個區塊」那一格失效
            #     ⇒ ⛔ 而那會逼人去把 20 調小（＝母體縮小再也不會紅）
            real = _drop_leading_gates(calls)
            if len(calls) >= 2 and any("|| RC=" not in ln for ln in real):
                now.add((short, name))
    added = sorted(now - KNOWN_UNGUARDED)
    fixed = sorted(KNOWN_UNGUARDED - now)
    ck("⛔⛔ 沒有新的「多行裸跑」區塊"
       "（⚠ `set -e` 會讓前一行掛掉時，後面幾行一次都不跑，而 run 是綠的）",
       not added, f"⛔ 新欠的：{[a[1][:40] for a in added]}")
    ck("⭐ 而名單裡已經修好的要**從名單刪掉**"
       "（⛔ 只擋新的 ⇒ 名單永遠停在原地，修好了沒有人會去刪它）",
       not fixed, f"⭐ 已修好、請從 KNOWN_UNGUARDED 刪除：{[a[1][:40] for a in fixed]}")
    ck(f"★ 而這一道真的掃到了（⛔ 0 個區塊跟全部通過長得一樣）｜目前欠 {len(now)} 個",
       len(now) + len(fixed) >= 20, f"只掃到 {len(now)} 個")


def covering_tests(module_file, here=None):
    """→ 會**測到** `module_file` 的那幾支 `selftest_*.py`（檔名，已排序）。

    ## ⛔ 為什麼要有這一份：`.githooks/pre-commit` 的對應規則是**檔名相等**

    ```
    *.py  ⇒  selftest_<同名>.py
    ```
    ⚠ 而這個 repo 的命名**不是一對一**：

    ```
    mops_probe.py／tpex_probe.py／keys_probe.py …（14 支）⇒ selftest_probes.py
    shares_check.py                                      ⇒ selftest_shares.py
    ```
    ⇒ ⛔ 那道 hook 對這幾族**靜靜什麼都沒做**，只印一行
    「⚠ 這一層沒跑」——⭐ 而它跟「跑過了全綠」在捲動的畫面上長得一樣。

    ⚠ 而它已經付過代價：2026-09-16 我在 `tpex_probe` 裡寫了第二份去標籤
    （`re.sub(r"<[^>]+>", "", …)`），`selftest_probes.py` ⑭ 抓得到，
    ⛔ 而 hook 印的是「這一層沒跑」⇒ 我就這樣 commit 出去了。

    ## ⇒ ⭐ 判準是**資料自己**，⛔ 不是一張我維護的對照表

    「哪一支自測測得到 X」這件事，**自測自己的 import 就講得出來**
    （CLAUDE.md：判準要問「這一列自己說了什麼」，⛔ 不要去另一張表查）。
    ⇒ 逐支 `selftest_*.py` 掃 **AST 的 import**，反向建索引。
    ⚠ 掃 AST ⛔ 不掃字串：那些模組名在說明文字裡到處都是（第七點第八個）。
    """
    here = here or os.path.dirname(os.path.abspath(__file__))
    want = os.path.basename(module_file)
    if want.endswith(".py"):
        want = want[:-3]
    out = []
    for t in sorted(glob.glob(os.path.join(here, "selftest_*.py"))):
        try:
            tree = ast.parse(io.open(t, encoding="utf-8").read())
        except SyntaxError:
            continue
        # ① import 了它
        names = set()
        for n in ast.walk(tree):
            if isinstance(n, ast.Import):
                names.update(a.name.split(".")[0] for a in n.names)
            elif isinstance(n, ast.ImportFrom) and n.module and n.level == 0:
                names.add(n.module.split(".")[0])
        # ② ⭐ 或者：它的名字是一個**非 docstring 的字串常數**
        #   ⇒ `selftest_probes.py` 的 `SECTIONS` 就是這樣列 14 支探針的
        #     （它用 importlib 動態載入 ⇒ ⛔ AST 看不到任何 import）。
        #   ⛔ 要扣掉 docstring：那幾個名字在說明文字裡到處都是（第七點第八個）。
        if want in names:
            out.append((0, os.path.basename(t)))
        elif want in _nondoc_strings(tree):
            out.append((1, os.path.basename(t)))
    # ⭐⭐ **排序有意義**：import 的那幾支排前面。
    #   ⛔ 理由是「亂認一支比沒認更糟」：`selftest_ca_chain.py` 逐檔掃原始碼
    #   ⇒ 它的字串常數裡有**每一支探針的檔名** ⇒ ②會把它認成所有人的自測，
    #   ⚠ 而它一支都沒有真的測到（它只驗「沒有人把 TLS 驗證關掉」）。
    #   ⇒ 呼叫端（hook）**全部都跑**，而排序讓真正對應的那支先被看到。
    return [n for _, n in sorted(out)]


def _nondoc_strings(tree):
    """→ 這棵 AST 裡**扣掉 docstring**之後的字串常數集合。

    ⛔ docstring 自己也是 `ast.Constant` ⇒ 不扣掉的話，
    「我在說明文字裡提到 X」會被當成「我測了 X」——⚠ 而那比沒認到更糟：
    hook 會去跑一支根本不測它的自測，然後印綠的。
    """
    doc_ids = set()
    for n in ast.walk(tree):
        if isinstance(n, (ast.Module, ast.FunctionDef,
                          ast.AsyncFunctionDef, ast.ClassDef)):
            b = getattr(n, "body", None)
            if (b and isinstance(b[0], ast.Expr)
                    and isinstance(getattr(b[0], "value", None), ast.Constant)
                    and isinstance(b[0].value.value, str)):
                doc_ids.add(id(b[0].value))
    return {n.value for n in ast.walk(tree)
            if isinstance(n, ast.Constant) and isinstance(n.value, str)
            and id(n) not in doc_ids}


# ══════════════════════════════════════════════════════════════════
# ⭐⭐ 「把程式同步到 main」必須排在**任何會留下未 commit 檔的步驟之前**
#
# ⛔ 2026-09-22 run 35709086864 付過代價（`crypto.yml`，從建立起就排錯）：
#   「執行」那一步的 `runlog.Run()` 在工作樹寫出未 commit 的
#   `data/meta/_last_run.md` ⇒ 排在它後面的 `sync_code.sh` 做
#   `git checkout -q -B _sync origin/main` 被 git 拒絕（本機有未 commit 的變更）
#   ⇒ 它依契約印「⚠ 切不過去」然後 **exit 0**（同步失敗不該賠掉整趟抓取）。
#   ⚠ 失敗的樣子：**那一步是綠的、run 是綠的、資料照樣落地**，
#     ⛔ 而那一趟的程式一個字都沒上 main——而排程跑的正是 main 上的程式。
#   ⭐ 逐位對過：它積欠的 4 個檔／351 行，是**下一趟**的 sync（1435f15f8）才補搬的。
#
# ⇒ ⭐ 而在這之前，這條規矩只活在兩個地方：步驟名稱後面那句「趁 checkout 還新」，
#   和 73073399b 的 commit 訊息。⛔ 兩個都**不會自己生效**
#   ——CLAUDE.md 第四點二⑨那一句：一條寫在註解裡的警告，不會隨著規模長大而自己生效。
#
# ⚠ 判準的範圍要標清楚：這一條只管**順序**。
#   「零相依自測不會在工作樹留下檔案」是它們自己的契約，⛔ 守那個契約的是
#   各支自測裡「★ 沒有動到 repo 真的 ___」那一族斷言（CLAUDE.md 第七點第五個），
#   ⛔ 不是這一條。這裡只假設它們**依契約**乾淨；其餘任何 `run:` 一律當成會寫檔。
# ══════════════════════════════════════════════════════════════════
SYNC_CALL = "sync_code.sh"
# ⛔ 只認「整段 shell 從頭到尾只有 `python selftest_*.py`」那一種零相依步驟。
#   ⚠ `ci_step.py selftest_X.py` **不算**：它自己要記下 rc（寫檔）⇒ 是會寫檔的那一族。
_SAFE_LINE = re.compile(r"^python3?\s+selftest_[A-Za-z0-9_]+\.py$")


def _live_lines(body):
    """→ 這段 shell 裡不是註解、不是空行的那幾行。

    ⛔ 比**非註解**那幾行，⚠ 不是「這個字串在不在這段裡」——`crypto.yml`
    的說明註解裡就有一份 `sync_code.sh`，照字串比會把它當成有同步步驟。
    """
    return [ln.strip() for ln in body.split("\n")
            if ln.strip() and not ln.strip().startswith("#")]


def _is_zero_dep_selftest(body):
    live = _live_lines(body)
    return bool(live) and all(_SAFE_LINE.match(s) for s in live)


def _calls_sync(body):
    return any(SYNC_CALL in s for s in _live_lines(body))


def sync_order_violations(blocks):
    """→ 排在同步之前、而且會寫檔的那幾步 [(序號, 步驟名, 同步的序號)]。

    `blocks` 是 `run_blocks()` 的輸出（**有序**）。
    ⭐ 三種結果要分得開（第七點第四個）：
      `None` ＝ 這支沒有同步步驟 ⇒ **這條不適用**（⛔ 不是「通過」）
      `[]`   ＝ 有同步步驟而且排在最前面 ⇒ 通過
      非空   ＝ 這幾步排在同步之前 ⇒ 同步會被它們留下的未 commit 檔擋掉
    """
    sync_at = [k for k, (_n, body) in enumerate(blocks) if _calls_sync(body)]
    if not sync_at:
        return None
    first = sync_at[0]
    return [(k, blocks[k][0], first) for k in range(first)
            if not _is_zero_dep_selftest(blocks[k][1])]


# ══════════════════════════════════════════════════════════════════
# ⭐⭐ 只讀的對帳，不可以跟【會連外抓取】的指令放在同一個 `run:` 區塊
#
# ⛔ 2026-09-23 付過代價（`otc_adj_compare`，交接檔③那條「未解」的病根）：
#   `daily.yml`「上櫃減資／除權息的官方判準」一個區塊裡有 12 個指令，
#   shell 是 `bash -e`、而且 `continue-on-error: true`
#   ⇒ 前面任何一個 rc≠0，後面全部**不跑**，⚠ 而 step 照樣顯示 success。
#   ⇒ 實測兩趟，觸發完全不同而後果一模一樣：
#     run 35752267833：第 4 個指令抓 `revivt` 被對方斷線 ⇒ 後面 8 個沒跑
#     run 35366739319：低水位閘門**正常觸發** rc=1 ⇒ 同樣把後面全部掐死
#   ⇒ 兩趟的 `otc_adj_compare` runlog 區塊都停在上一趟 ⇒ 而 `freshness_check`
#     排在更前面 ⇒ 要等好幾天才有人發現。
#
# ⭐ 判準是【相依方向】，⛔ 不是「不准放一起」：
#   會連外抓取的那幾支，它們的產出是後面 `--scan-only`／`adjust.py` 的輸入
#   ⇒ 那一段**連坐是對的**。而只讀的對帳不需要「這一趟真的抓到」才有意義
#   ⇒ 它被連坐掉是**純損失**。
# ⚠ 順序仍然要在抓取之後（早跑會拿到昨天的官方清單）——那由步驟順序保證，
#   ⛔ 不是由「同一個區塊」保證。
# ══════════════════════════════════════════════════════════════════
READONLY_AUDIT = "otc_adj_compare.py"
# ⛔ 判準是「這一行會不會連外」，⚠ 不是檔名：同一支程式帶 `--scan-only` 就不連外。
FETCHERS = ("otc_reduce_history.py", "otc_exright_history.py", "otc_adj.py")


def _fetches(line):
    """這一行會不會【連外抓取，而且掛掉會把後面連坐掉】。

    ⛔⛔ 第一版兩個地方都選錯了對象（2026-09-23 當場被真的 workflow 打臉）：
      ① 用子字串比 ⇒ `selftest_otc_reduce_history.py` 也命中
         ——⚠ 那是自測，⛔ 不是抓取
      ② 沒看守護 ⇒ `feeds.yml` 那一段**每一行都帶 `|| RC=1`**
         ⇒ 它本來就不會連坐，判它違規等於叫人把已經對的東西改掉
    ⇒ ⭐ 判準要問兩件事：**被叫的是哪一支**、**這一行掛掉會不會往下傳**。
    """
    s = line.strip()
    if not s.startswith("python"):
        return False
    if "--scan-only" in s:
        return False                      # ⛔ 掃描那一半不連外
    if "|| RC=" in s or "|| true" in s:
        return False                      # ⭐ 有守護 ⇒ 掛掉不會連坐
    parts = s.split()
    if len(parts) < 2:
        return False
    return parts[1] in FETCHERS           # ⛔ 比**被叫的那一支**，不是子字串


def coupled_audit_blocks(blocks):
    """→ [(步驟名, 那一行抓取指令)]；空 list ＝ 沒有人把對帳綁在抓取後面。"""
    bad = []
    for name, body in blocks:
        live = [ln for ln in body.split("\n")
                if ln.strip() and not ln.strip().startswith("#")]
        if not any(READONLY_AUDIT in ln for ln in live):
            continue
        for ln in live:
            if _fetches(ln):
                bad.append((name, ln.strip()))
                break
    return bad


# ══════════════════════════════════════════════════════════════════
# ⛔⛔ 抽掉回補：**當日抓取掛掉 ⇒ 回補一次都不跑**（2026-09-23 加）
#
# ⭐⭐ 這一條跟上面「只讀對帳不可與抓取同區塊」是同一族，⛔ 而損失形狀不同：
#   這幾步一律是【兩段式】——第一段抓當日，第二段 `--limit N` 回補漏掉的日子。
#   ⇒ ⭐ 而第二段存在的**唯一理由**，就是補第一段留下的洞
#     ⇒ `set -e` 讓第一段非零時，第二段**一次都不跑**
#     ⇒ ⛔ 它剛好在【最需要它】的那一趟缺席，而 run 是綠的。
#
# ⚠ 現場證據（run 35852672461，2026-09-23 19:15 台北）：
#   `[margin] 完成：有資料 0 天、無資料/休市 0 天、失敗 1 天` ⇒ exit 1
#   ⇒ 同一步的 `per`／`otcmargin`／`otcper` 與**兩段回補迴圈全部沒跑**
#   ⇒ `otcmargin`／`otcper` 停在 09-21，⚠ 而 09-22 是真的交易日
#     （`data/universe/daily/2026-09-22.csv` 在）。
#   ⭐ 而 margin 那一發的失敗是**例行的**：19:00 那一趟交易所還沒發布當日融資融券
#     ⇒ ⛔ 所以這不是「偶爾掛一次」，是**每一趟 19:00 都會**。
#
# ⛔ 而「全部 `|| true`」不算修好：那是把失敗吞掉，比連坐更糟
#   ⇒ 判準要的是 `|| RC=`，配區塊收尾的 `exit $RC`（與本檔 617 那一步同一套）。
# ══════════════════════════════════════════════════════════════════
FEED_RUN = "feeds.py --run"


def _logical_lines(body):
    """→ 把反斜線續行併起來的活行（⛔ 已排掉註解與空行）。

    ⚠ 非併不可：守門寫在**最後一個實體行**的行尾
      ⇒ 逐行看會把 `python feeds.py ... \\` 判成「沒守門」（誤報）。
    """
    out, buf = [], ""
    for ln in body.split("\n"):
        s = ln.strip()
        if not s or s.startswith("#"):
            continue
        buf = (buf + " " + s) if buf else s
        if buf.endswith("\\"):
            buf = buf[:-1]
            continue
        out.append(buf)
        buf = ""
    if buf:
        out.append(buf)
    return out


def backfill_coupled_blocks(blocks):
    """→ [(步驟名, 會賠掉後面那幾發的那一發)]；空 list ＝ 乾淨。

    判準逐字：**同一個 `run:` 區塊裡有兩發以上 `feeds.py --run` 時，
      每一發都必須帶 `|| RC=`。**

    ⚠ 2026-09-23 的突變驗把第一版的判準推翻了一半：原本寫「除了最後一發」，
      理由是「它後面沒有東西可以賠」。⛔ 而突變②（拿掉**回補**那一發的守門）
      量到的結果是【這一條不會紅】——⇒ 那一發掛掉時，
      ⛔ 收尾的 `exit $RC` 讀不到它 ⇒ **整步的 rc 變成 0 ⇒ 失敗被吞掉**。
      ⇒ ⭐ 所以最後一發**也要守**：守門不只是為了不連坐後面，
        也是為了讓 `exit $RC` 講得出這一趟到底有沒有出事。

    ⛔⛔ 而這一條**只套在有 `schedule:` 的 workflow 上**（呼叫端過濾），
      ⚠ 理由不是省事，是**第一發的角色不同**：
        ・排程檔（daily）第一發是【當日抓取】⇒ 它失敗是例行的
          ⇒ ⛔ 拿它去擋回補＝在最需要修的那一趟不修，而沒有人在看。
        ・手動檔（feeds／backfill）第一發是【長工前的一天實測】
          ⇒ ⭐ 那是**刻意的閘門**：實測不過就不該開始長工，而且有人在看。
      ⇒ 2026-09-23 第一版沒分，當場誤報了 `feeds.yml`「回補」。
    """
    bad = []
    for name, body in blocks:
        calls = [l for l in _logical_lines(body) if FEED_RUN in l]
        if len(calls) < 2:
            continue
        for l in calls:
            if "|| RC=" not in l:
                bad.append((name, l))
                break
    return bad


def backfill_swallowed_blocks(blocks):
    """→ [步驟名]；有守門卻**沒有把 RC 吐出去**的區塊。

    ⛔ 少了收尾等於把失敗吞掉，而本檔多處逐字寫著「吞掉失敗比連坐更糟」
      ⇒ 兩件要一起守，⛔ 只守一半會換來另一種病。

    ⚠ 2026-09-23 第一版只認 `exit $RC` ⇒ **誤報了兩個寫對的區塊**：
      `feeds.yml`／`backfill.yml`「回補」收在
      `[ "$RC" = 0 ] || { echo …; exit 1; }` —— ⭐ 那一樣沒有吞掉。
      ⇒ 改成 `exit $RC` 與 `exit 1` 都算（與 `_rc_check` 同一套判準），
        ⛔ 而且比**程式**不比註解：註解裡也寫著 exit 1。
    """
    bad = []
    for name, body in blocks:
        lines = _logical_lines(body)
        if not any("|| RC=" in l for l in lines):
            continue
        code = [l.split("#", 1)[0] for l in lines]
        if not any("exit $RC" in c or "exit 1" in c for c in code):
            bad.append(name)
    return bad


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    files = sorted(glob.glob(os.path.join(here, ".github", "workflows", "*.yml")))
    ck("找得到 workflow", bool(files), "一支都沒有")
    n_run = 0
    for f in files:
        short = os.path.basename(f)
        blocks = run_blocks(f)
        ck(f"{short} 掃得出 run 區塊", bool(blocks), "一個都沒掃到")
        for name, body in blocks:
            n_run += 1
            src = EXPR.sub("X", body)
            p = subprocess.run(["bash", "-n"], input=src,
                               capture_output=True, text=True)
            ck(f"{short}｜「{name}」的 shell 語法",
               p.returncode == 0, p.stderr.strip()[:200])

    # ⭐ 共用腳本也要驗——push_data.sh 是八支 workflow 的最後一步，它壞掉＝全壞
    for sh in sorted(glob.glob(os.path.join(here, "*.sh"))):
        p = subprocess.run(["bash", "-n", sh], capture_output=True, text=True)
        ck(f"{os.path.basename(sh)} 語法", p.returncode == 0,
           p.stderr.strip()[:200])

    # ⭐⭐ `.githooks/` 底下的 hook **也是 shell**，而 2026-09-16 之前
    #   **沒有任何地方驗它的語法**——⚠ 而六點五那一整節講的就是
    #   「shell 合法要在 commit 的那一刻驗」，⛔ 結果驗它的那支自己沒人驗。
    #   ⭐ 而母體大小自己要是一道斷言（第七點第九個）：
    #     ⛔ glob 掃不到（例如有人把 hook 改名或搬走）與「全部通過」長得一樣。
    _hooks = sorted(g for g in glob.glob(os.path.join(here, ".githooks", "*"))
                    if os.path.isfile(g))
    ck("⭐ `.githooks/` 底下真的有 hook（⛔ 掃到 0 個跟全部通過長得一樣）",
       len(_hooks) >= 1, f"{len(_hooks)} 個：{[os.path.basename(h) for h in _hooks]}")
    for _h in _hooks:
        _p = subprocess.run(["bash", "-n", _h], capture_output=True, text=True)
        ck(f".githooks/{os.path.basename(_h)} 語法", _p.returncode == 0,
           _p.stderr.strip()[:200])

    # ══════════════════════════════════════════════════════════════
    # ⭐⭐ 每一支自測都要**有人跑它**（2026-09-10 加）
    #
    # ⛔ 這條的代價當場就看得到：`selftest_reduce.py` **紅了不知道多久**，
    #   而沒有任何地方會叫——因為八支 workflow 的自測是**逐支列名**的，
    #   ⚠ 新增一支自測時，沒有任何東西提醒你去列它。
    #   （它紅的原因也很典型：`ADJ_HEADER` 插了一欄，測試裡寫死的位置就錯位了。）
    #
    # ⚠ 這跟 CLAUDE.md 第四點二同一個形狀：**「自測存在」≠「自測會被跑」**。
    #   ⛔ 一支沒有人跑的自測，跟沒有那支自測**完全等價**，
    #     ⭐ 而它更糟：它會讓人以為那一塊有守門。
    #
    # ⚠ 判準是「**有沒有任何一支 workflow 提到它的檔名**」，
    #   ⛔ 不是「跑起來會不會過」——那是各支自測自己的事。
    # ══════════════════════════════════════════════════════════════
    wf_text = "".join(io.open(f, encoding="utf-8").read() for f in files)
    orphan = [os.path.basename(t)
              for t in sorted(glob.glob(os.path.join(here, "selftest_*.py")))
              if os.path.basename(t) not in wf_text]
    ck("⭐⭐ 每一支 selftest_*.py 都至少有一支 workflow 會跑它",
       not orphan,
       f"⛔ 沒有任何 workflow 跑：{orphan}"
       "　⇒ 它紅了也不會有人知道（`selftest_reduce.py` 就是這樣紅著的）")

    # ⭐ 而**反方向**也要驗：workflow 叫得出來的 selftest 必須**存在**。
    #   ⚠ 上面那道只擋「自測沒人跑」，⛔ 擋不住「workflow 叫了一個不存在的檔」
    #     ——而後者會讓那一步在 Actions 上**跑起來才失敗**，
    #     ⭐ 而失敗的位置往往在一大段抓取之後（第六點五那條 1h50m 的同一族）。
    #   ⚠ 2026-09-10 差點發生：`stophalt` 那一步先寫進 daily.yml，
    #     `selftest_stophalt.py` 還沒寫——⛔ 而孤兒那一道**是綠的**。
    # ⛔⛔ 2026-09-15：這一道**要找兩個地方**，⚠ 而我是撞上去才知道的。
    #   回測線的 8 支自測住在 `backtest/`（⛔ 不在 repo 根），
    #   ⇒ 只找根目錄的話，任何一句提到 `selftest_exits.py` 的**註解**
    #     都會讓這一道紅——⚠ 而它紅得**沒有道理**：那個檔是存在的。
    #   ⭐ 而這正是第七點⑧那一族從另一邊咬：這一道**本來就**是比原始碼字串的
    #     （它問的是「有沒有人提到這個檔名」）⇒ ⛔ 它連**註解裡**的檔名也會撿走。
    #     ⚠ 這裡不改成 AST：比字串是這一道的**本意**（提到就算數），
    #     ⛔ 錯的是「該去哪裡找那個檔」，不是「該不該比字串」。
    SELFTEST_DIRS = (here, os.path.join(here, "backtest"))
    called = sorted(set(re.findall(r"(selftest_[A-Za-z0-9_]+\.py)", wf_text)))
    missing = [n for n in called
               if not any(os.path.exists(os.path.join(d, n)) for d in SELFTEST_DIRS)]
    ck("⭐⭐ workflow 叫到的每一支 selftest 都**存在**",
       not missing,
       f"⛔ 叫得到但檔不在（找過 {[os.path.basename(d) or '.' for d in SELFTEST_DIRS]}）：{missing}"
       "　⇒ 那一步會在 Actions 上跑起來才失敗，⚠ 而且往往在抓完之後")

    # ── ⭐⭐ `forward.yml` 那個「至少 N 支」的下限，**沒有人在守**（2026-09-16 加）
    #
    # ⛔ 突變 W2（把 `-lt 9` 改成 `-lt 0`）**全綠** ⇒ 那個下限可以被靜靜調小，
    #   ⚠ 而調小之後「glob 沒掃到 ⇒ 母體縮小」那件事就**再也不會紅**
    #   ——它正是第七點⑨那一族（母體被判準悄悄縮小），只是主詞換成門檻自己。
    #
    # ⭐ 判準是 **`下限 == backtest/ 底下自測的支數`**：
    #   ⛔ 用 `<=` 會放行「調小」（就是 W2）；
    #   ⛔ 用 `>=` 會在**加了一支還沒調**的那一刻紅——⚠ 而那是對的時機：
    #     兩者本來就該在**同一個 commit** 裡動（六點五：先改門檻 ⇒ main 必然紅）。
    _fw = os.path.join(here, ".github", "workflows", "forward.yml")
    if os.path.isfile(_fw):
        _m = re.search(r'\[\s*"\$N"\s+-lt\s+(\d+)\s*\]',
                       io.open(_fw, encoding="utf-8").read())
        _n_bt = len([n for n in os.listdir(os.path.join(here, "backtest"))
                     if n.startswith("selftest_") and n.endswith(".py")]) \
            if os.path.isdir(os.path.join(here, "backtest")) else 0
        ck("⭐⭐ `forward.yml` 的「至少 N 支」下限 == `backtest/` 底下的自測支數"
           "（⛔ 調小 ⇒ 母體縮小再也不會紅；⚠ 加了一支沒調也要紅，兩者該同一個 commit）",
           bool(_m) and int(_m.group(1)) == _n_bt,
           f"下限 {_m.group(1) if _m else '找不到'}｜實際 {_n_bt} 支")

    # ⛔⛔ 而**孤兒那一道刻意不擴到 `backtest/`**，理由要寫下來，
    #   ⚠ 否則下一個人會「順手補齊」，而那會讓它天天紅：
    #   `forward.yml` 跑那 8 支用的是 **glob ＋ `-m backtest.<name>`**
    #   ⇒ ⛔ **它們的檔名一個都不會出現在 workflow 文字裡**
    #   ⇒ 照基本名去找會判它們全是孤兒——⚠ 而它們每一支都真的有人跑。
    #   ⭐ 那一層的守門改由 `forward.yml` 自己帶：「跑了 N 支」且 N < 8 就紅
    #     （第七點⑨：母體大小自己要是一道斷言）。

    # ══════════════════════════════════════════════════════════════
    # ⭐⭐ 而第三道：**自測本身必須零相依**（2026-09-15 加，付過兩次代價）
    #
    # CLAUDE.md 六點五寫死了：「第二步的自測是【零相依】的，⛔ 這是硬規定不是習慣」
    # ⚠ 而那條規矩**沒有任何地方在守**——它只寫在判準檔裡。
    #
    # ⛔ 實際發生（probe run 84／86，2026-09-15）：
    #   `selftest_tdcc.py` 的 ⑦ 節裸 `import pyarrow.parquet`
    #   ⇒ runner 上沒有 pyarrow ⇒ 這支 **traceback**（⛔ 不是印 ✗）
    #   ⇒ `set -e` 把同一個 job 後面**六個步驟**掐死，
    #     其中一個是「**把程式同步到 main**」⇒ 那兩趟什麼都沒搬。
    # ⚠ 而畫面上看起來只是「有一支自測紅了」——⛔ 沒有任何地方會說
    #   「因為它，另外六步沒跑」。
    #
    # ⇒ 判準：`selftest_*.py` 裡凡是 import 選用套件的，一定要包在 `try` 裡。
    #   ⭐ 而**包起來之後要做什麼**這支管不到（那是各支自己的事）——
    #     ⛔ 這道只擋「缺套件就整支炸掉」這一種。
    # ⚠ 而它跟上面兩道是同一族：
    #   「自測存在」≠「自測會被跑」≠「自測**跑得起來**」。
    # ══════════════════════════════════════════════════════════════
    OPTIONAL = ("pyarrow", "numpy", "pandas", "yaml", "certifi",
                "requests", "zstandard", "py7zr", "lxml", "bs4")
    naked = []
    for t in sorted(glob.glob(os.path.join(here, "selftest_*.py"))):
        tree = ast.parse(io.open(t, encoding="utf-8").read())
        guarded = {id(sub)
                   for n in ast.walk(tree) if isinstance(n, ast.Try)
                   for sub in ast.walk(n)
                   if isinstance(sub, (ast.Import, ast.ImportFrom))}
        for n in ast.walk(tree):
            if not isinstance(n, (ast.Import, ast.ImportFrom)):
                continue
            if id(n) in guarded:
                continue
            mods = ([a.name for a in n.names] if isinstance(n, ast.Import)
                    else [n.module or ""])
            for m in mods:
                if m.split(".")[0] in OPTIONAL:
                    naked.append(f"{os.path.basename(t)}:{n.lineno} {m}")
    ck("⭐⭐ 沒有任何自測**裸 import** 選用套件（⛔ 缺套件要印字，不是炸掉）",
       not naked,
       f"⛔ {naked}"
       "　⇒ 那一支在 runner 上會 traceback，⚠ 而 `set -e` 會把同一個 job 後面"
       "的步驟（含『把程式同步到 main』）一起掐死"
       if naked else f"掃了 {len(glob.glob(os.path.join(here, 'selftest_*.py')))} 支")

    # ══════════════════════════════════════════════════════════════
    # ⭐⭐ **job 的 timeout 必須大於任何單一步驟的 timeout**（2026-09-15 加）
    #
    # ⛔⛔ `probe.yml` 本來 job 是 **15**，而「跑十四支探針」那一步**自己就是 15**
    #   ⇒ 探針一跑滿，整個 job 先被 job-level timeout 砍掉
    #   ⇒ 畫面上是 `cancelled`，⚠ 而真正的後果是**後面四步一步都沒跑**：
    #     「MOPS 橋接」「長期停止買賣探針」「Commit 回 repo」全部沒有
    #   ⇒ ⭐ **那一趟什麼都沒推**，而 run 的樣子只是「被取消」。
    # ⚠ 實測 2026-09-15 吃掉四趟（run 86／87／97／98，都在開始後約 15 分被砍）
    #   ——⛔ 而我一度把它讀成「基礎設施問題」，⚠ 那讓我少查了一整天。
    #
    # ⚠ 而判準**不是**「各步驟 timeout 的合計 > job」：
    #   `feeds.yml`／`daily.yml` 有一堆互斥的 `if:` 步驟，一趟只跑其中一個
    #   ⇒ 那樣寫會誤報兩支（實測：合計 459 與 450，而它們其實沒問題）。
    #   ⭐ 對的判準是**單一步驟 ≥ job**——那一步自己就吃得完整個 job。
    # ══════════════════════════════════════════════════════════════
    for path in files:
        txt = io.open(path, encoding="utf-8").read()
        lines = txt.split("\n")
        job = [int(m.group(1)) for m in
               (re.match(r"^    timeout-minutes:\s*(\d+)", l) for l in lines) if m]
        step = [(int(m.group(1)), i + 1) for i, l in enumerate(lines)
                for m in [re.match(r"^        timeout-minutes:\s*(\d+)", l)] if m]
        if not job:
            continue
        j = min(job)
        bad = [(v, ln) for v, ln in step if v >= j]
        ck(f"⭐⭐ {os.path.basename(path)}：沒有**單一步驟**的 timeout ≥ job 的 "
           f"({j} 分)（⛔ 有的話那一步吃得完整個 job，後面的步驟一步都不跑）",
           not bad,
           f"⛔ {[(v, f'行 {ln}') for v, ln in bad]}"
           "　⇒ 那一趟會顯示 `cancelled`，⚠ 而真正的後果是**什麼都沒推**")

    # ══════════════════════════════════════════════════════════════
    # ⭐⭐ 「蒐證」那一步要排在「修好」**之後**（2026-09-15 加）
    #
    # ⛔ `feeds.yml` 的 `otc-adj-official`：`otc_reduce_history.py` 與
    #   `otc_exright_history.py` **同時**做兩件事——抓官方判準檔，
    #   以及「逐筆掃我方 `data/adj` 缺哪些」。
    #   ⚠ 而它們排在 `adjust.py` **前面** ⇒ 掃到的是**還沒補之前**的狀態
    #   ⇒ ⭐ 這個 mode **每一趟都以那兩塊紅著收尾**，⛔ 即使這一趟補的
    #     正好就是它報的那幾筆（run 150 實測：09:33 報三筆缺、09:34 就補進去了）。
    # ⚠ 而「一道天天紅的閘門」的代價 CLAUDE.md 寫過：**會被學會忽略**。
    # ⇒ 判準：那兩支必須**也**出現在 `adjust.py` 之後。
    #   ⛔ 不是「只能在後面」——①那一次是拿官方判準檔當輸入，本來就該在前面。
    # ⚠ 這跟 `daily.yml` 那條（`adj_gap` 讀 transpose 的產出 ⇒ 要排在它後面）
    #   是**同一族**：**「讀別人產出的那一步」排在產出之前，量到的是上一趟。**
    # ══════════════════════════════════════════════════════════════
    # ⚠ `run_blocks()` 回的是 **(步驟名, shell 原文)**，⛔ 不是字串
    #   ——第一版我當成字串去 `in` ⇒ 每一塊都被 `continue` 掉
    #   ⇒ ⛔ **掃到 0 塊，而輸出跟「全部通過」一模一樣**（第七點④）。
    #   ⇒ ⭐ 所以底下多一條「這道判準真的掃到東西」。
    _evi = ("otc_reduce_history.py", "otc_exright_history.py")
    _seen = 0
    for path in files:
        for step, body in run_blocks(path):
            if "adjust.py" not in body:
                continue
            i_adj = body.rindex("adjust.py")
            for name in _evi:
                if name not in body:
                    continue
                _seen += 1
                ck(f"⭐⭐ {os.path.basename(path)}／{step}：`{name}` 也排在 "
                   f"`adjust.py` **之後**（⛔ 否則它量到的是補之前的狀態）",
                   body.rindex(name) > i_adj,
                   "⛔ 最後一次出現在 adjust.py 之前"
                   "　⇒ 這個 step 會**以那一塊紅著收尾**，"
                   "而它報的缺口可能就是同一趟補掉的")
    ck("★ 這道「蒐證排在修好之後」真的**掃到了**（⛔ 0 塊跟全部通過長得一樣）",
       _seen >= 2, f"{_seen} 塊")

    # ══════════════════════════════════════════════════════════════
    # ⭐⭐ 逐年分批的迴圈：**一批失敗不可以賠掉後面的批次**（2026-09-10 加）
    #
    # ⛔ run 104：`tib` 的 2023 那批有**一天**回 HTML 不是 JSON ⇒ 程式 exit 1
    #   ⇒ `set -e` 當場結束整個 step ⇒ **2024／2025／2026 三年一天都沒跑**。
    # ⚠ 而 CLAUDE.md 第四點寫的是「逐年分批 ⇒ **任何失敗最多賠一年**」
    #   ——⛔ 那句話當時**沒有被程式兌現**，而且沒有任何東西會說。
    #
    # ⇒ 判準：迴圈裡呼叫 `python` 的那一行必須帶 `|| RC=`，
    #   ⭐ 而且迴圈**之後**必須有一個「RC 不是 0 就 exit 1」
    #   （⛔ 只做前半 ＝ 把失敗吞掉，那比連坐更糟）。
    # ══════════════════════════════════════════════════════════════
    # ⭐ 判準抽成**一份**（第四點五）：逐年迴圈與 `RC-GUARD` 區塊共用它。
    def _rc_calls(body):
        """→ 該段裡呼叫 `python` 的行。⚠ 明示 `|| true` 的不算（那是刻意容錯）。

        ⛔⛔ 2026-09-23 修掉一個**盲點**：這一支原本逐【實體行】看，
          ⚠ 而本 repo 的長指令是用反斜線續行、**守門寫在最後一行的行尾**
          ⇒ `python feeds.py ... \\` 這一行看起來「沒帶 `|| RC=`」⇒ 誤報。
          ⭐ 改成跟 `backfill_coupled_blocks()` 共用 `_logical_lines()`
            （第四點五：判準抽成一份）。
        """
        return [ln for ln in _logical_lines(body)
                if re.match(r"^python\s", ln) and "|| true" not in ln]

    def _rc_check(label, body, after):
        # ⭐ 同上：開頭連續的自測呼叫是閘門，⛔ 它必須連坐 ⇒ 不要求它守門
        calls = _drop_leading_gates(_rc_calls(body))
        ck(f"{label}｜每個 python 呼叫都帶 `|| RC=`（⛔ 一行失敗不可以賠掉後面的）",
           bool(calls) and all("|| RC=" in ln for ln in calls),
           f"⛔ 沒帶的：{[ln.strip()[:60] for ln in calls if '|| RC=' not in ln]}")
        # ⛔⛔ 2026-09-15 當場抓到：這一條本來比的是文字裡有沒有 `exit 1`，
        #   ⚠ 而既有每一個區塊的寫法是 `exit $RC` ＋ 一句**註解**
        #   「⭐ 記下來之後仍然 exit 1：⛔ 吞掉失敗比連坐更糟。」
        #   ⇒ ⛔ **它一直是被那句註解滿足的**（第七點第八個：那幾個字在註解裡也有一份）
        #   ⇒ 把 `exit $RC` 整行刪掉、只留註解，這一條**照樣綠**。
        # ⇒ ⭐ 改成**先把註解剝掉**再比，而且 `exit $RC` 與 `exit 1` 都算
        #   （前者是這個 repo 的慣例，⛔ 而註解不算數）。
        _code = "\n".join(ln.split("#", 1)[0] for ln in after.splitlines())
        ck(f"{label}｜而**之後**真的有 `exit $RC`／`exit 1`"
           "（⛔ 比**程式**不比註解——註解裡也寫著 exit 1）",
           "RC" in after and ("exit $RC" in _code or "exit 1" in _code),
           f"後面那一段（剝掉註解）：{_code.strip()[:80]}")

    # ⛔⛔ 2026-09-13 當場踩到：這個 pattern 原本寫死 `for Y in $(seq`，
    #   ⚠ 而我把迴圈改成 `for Y in $YEARS`（為了支援 newest 順序）⇒ **一條都沒match**
    #   ⇒ 那兩道檢查**靜靜不再檢查**，而總數從 186 掉到 184——
    #   ⛔ 「掃到 0 個迴圈、全部通過」跟「掃到 2 個迴圈、全部通過」在紙上一模一樣。
    # ⇒ 兩件：① pattern 放寬成任何 `for Y in `
    #        ② ⭐ **數出來的迴圈數要自己是一道檢查**（下面 `_loops`）
    _loops = 0
    _loops_by = {}
    for f in files:
        short = os.path.basename(f)
        src = io.open(f, encoding="utf-8").read()
        for m in re.finditer(r"for Y in .*?\n(.*?)\n\s*done\n(.*?)\n",
                             src, re.S):
            _loops += 1
            _loops_by[short] = _loops_by.get(short, 0) + 1
            _rc_check(f"{short}｜逐年迴圈", m.group(1), m.group(2))

        # ══════════════════════════════════════════════════════════════
        # ⭐⭐ `RC-GUARD`：**同一個 step 裡的多行**也會連坐（2026-09-11 加）
        #
        # ⛔ run 107：`otc-adj-official` 那一步的第 4 行 `otc_reduce_history.py`
        #   因為兩條**常駐假紅** exit 1 ⇒ `set -e` ⇒ 後面六行（含換供料本體
        #   `otc_adj.py --official` 與 `adjust.py`）**一行都沒跑**，全程 10 秒。
        #   ⇒ 四檔的除息事件沒進 `data/adj/` ⇒ ⚠ **那四檔今天的漲跌是錯的**。
        # ⚠ 跟 run 104（賠掉三年）是同一族，⛔ 只是當時只修了逐年迴圈。
        #
        # ⇒ 凡是標了 `RC-GUARD` 的 run 區塊，套用同一組判準。
        #   ⚠ 判準是**有沒有標記**，⛔ 不是「看起來像不像」——
        #     後者會對整個 repo 的每一個多行 step 誤判，然後被學會忽略。
        # ══════════════════════════════════════════════════════════════
        # ⚠ ⛔ 第一版用 regex 加 lookahead 抓區塊邊界——**它貪吃了整個檔**
        #   （run 區塊裡每一行都有縮排，`\n\S` 永遠等不到）⇒ 一次噴 12 條假違規。
        #   ⇒ 改成**照縮排切**：從 `run: |` 往下收，遇到縮排 ≤ 它自己的非空行就停。
        lines = src.split("\n")
        for i, ln in enumerate(lines):
            m = re.match(r"^( *)run: \|\s*$", ln)
            if not m:
                continue
            ind = len(m.group(1))
            body = []
            for nxt in lines[i + 1:]:
                if nxt.strip() and len(nxt) - len(nxt.lstrip()) <= ind:
                    break
                body.append(nxt)
            if not any("RC-GUARD" in b for b in body):
                continue
            _rc_check(f"{short}｜RC-GUARD 區塊（第 {i + 1} 行起）",
                      "\n".join(body), "\n".join(body[-3:]))

    # ── ⛔ 反向驗：這支檢查自己有沒有效 ──
    #   ⚠ 沒有這一段的話，一支「永遠說 ok」的檢查跟真的一模一樣。
    broken = subprocess.run(["bash", "-n"], input="if true; then echo x",
                            capture_output=True, text=True)
    ck("★ 反向驗：故意少一個 `fi` 時 `bash -n` 真的會抓到",
       broken.returncode != 0, "⛔ 連壞的都說好 ⇒ 這支檢查是死的")
    # ⭐ 孤兒那一道也要反向驗：⛔ 沒證明過會失敗的檢查不算檢查。
    ck("★ 反向驗：一個不存在於任何 workflow 的檔名**確實**會被判成孤兒",
       "selftest_這支不存在_zzz.py" not in wf_text,
       "⛔ 判準是子字串比對，而它連假名字都說有 ⇒ 這一道是死的")
    ck("★ 反向驗：兩道方向**相反**——孤兒看「檔在、沒人叫」，"
       "這一道看「有人叫、檔不在」",
       bool(called) and len(called) >= 5, f"workflow 裡叫到 {len(called)} 支")
    # ⭐ 逐年迴圈那一道的反向驗：⛔ 沒證明過會失敗的檢查不算檢查。
    _bad = ('for Y in $(seq 1 3); do\n  python x.py\n  done\n  echo done\n')
    _calls = [ln for ln in re.search(r"for Y in \$\(seq.*?\n(.*?)\n\s*done",
                                     _bad, re.S).group(1).split("\n")
              if re.search(r"^\s*python\s", ln)]
    ck("★ 反向驗：一個**沒帶** `|| RC=` 的逐年迴圈確實會被判成不合格",
       _calls and not all("|| RC=" in ln for ln in _calls),
       f"⛔ 連沒帶的都說有 ⇒ 這一道是死的（掃到 {_calls}）")
    # ⭐ RC-GUARD 那一道的反向驗，⚠ 而且要**兩個方向**：
    _g_bad = "          # RC-GUARD\n          python a.py\n          python b.py\n"
    ck("★ 反向驗：`RC-GUARD` 區塊裡沒帶 `|| RC=` 的行**確實**掃得出來",
       len(_rc_calls(_g_bad)) == 2
       and not all("|| RC=" in ln for ln in _rc_calls(_g_bad)),
       f"⛔ 掃到 {_rc_calls(_g_bad)}")

    # ══════════════════════════════════════════════════════
    # ⭐⭐ 閘門判準（2026-09-24 加）：⛔ 它自己要有反向樣本
    #   ⚠ 一條「什麼都當閘門」的判準會讓整本台帳歸零，而報告上看不出來
    # ══════════════════════════════════════════════════════
    ck("⭐ `python selftest_x.py` 算閘門", _is_gate("python selftest_x.py"))
    ck("⭐ `python ci_step.py selftest_x.py` 也算",
       _is_gate("python ci_step.py selftest_x.py"))
    ck("★ `python feeds.py --run` ⛔ 不算閘門",
       not _is_gate("python feeds.py --run --feed per"))
    ck("★★ 同一行還叫了別的 .py ⇒ ⛔ 不算純閘門",
       not _is_gate("python selftest_x.py && python feeds.py --run"))
    ck("★ 沒有任何 .py（例如 `python -c`）⇒ ⛔ 不算閘門",
       not _is_gate("python -c \"import json\""))
    _G = "python selftest_a.py"
    _R1 = "python feeds.py --run --feed per"
    _R2 = "python adjust.py"
    ck("⭐ 開頭的閘門會被拿掉",
       _drop_leading_gates([_G, _R1, _R2]) == [_R1, _R2])
    ck("⭐ 連續兩發閘門都拿掉",
       _drop_leading_gates([_G, _G, _R1]) == [_R1])
    ck("★★ 夾在中間的自測呼叫 ⛔ **不**拿掉（那不是閘門，是漏守）",
       _drop_leading_gates([_R1, _G, _R2]) == [_R1, _G, _R2])
    ck("★ 整區塊都是閘門 ⇒ 回空的（⇒ 沒有東西要守）",
       _drop_leading_gates([_G, _G]) == [])
    _g_ok = ("          # RC-GUARD\n          RC=0\n          python a.py || RC=1\n"
             "          python z.py || true\n")
    ck("★ 反向驗（另一方向）：明示 `|| true` 的行**不算**"
       "（⚠ 那是刻意容錯，⛔ 把它也判成違規會讓這道被學會忽略）",
       len(_rc_calls(_g_ok)) == 1
       and all("|| RC=" in ln for ln in _rc_calls(_g_ok)),
       f"⛔ 掃到 {_rc_calls(_g_ok)}")

    # ⭐⭐ 「取 main 的資料」一定要排在**用那份資料的步驟之前**。
    #   2026-09-12 付過代價：feeds.yml 的「取 main 的日檔與台帳」寫在
    #   `回補` **後面** 180 行 ⇒ ⛔ 回補讀的是**分支那份過期的 data/**，
    #   ⚠ 而那一步照樣 `skipped`／`success`，**沒有任何地方會說**。
    #   ⇒ 判準是**順序**，⛔ 不是「有沒有這一步」——有這一步但排在後面，
    #     跟沒有這一步的後果一模一樣（CLAUDE.md 四點六）。
    def _order(text):
        """→ (取 main 那一步的位置, 用它的那一步的位置)；找不到回 None。"""
        a = text.find("- name: 取 main 的日檔與台帳")
        b = text.find("- name: 回補")
        return (a, b) if a >= 0 and b >= 0 else None

    _fe = io.open(".github/workflows/feeds.yml", encoding="utf-8").read()
    _o = _order(_fe)
    ck("★ feeds.yml：「取 main 的日檔與台帳」排在「回補」**之前**",
       _o is not None and _o[0] < _o[1],
       f"⛔ 位置 {_o} ⇒ 回補拿到的是分支那份過期的 data/")
    # 反向驗（⛔ 沒證明過會失敗的檢查不算檢查）
    _rev = "x\n      - name: 回補\ny\n      - name: 取 main 的日檔與台帳\n"
    _ro = _order(_rev)
    ck("★ 反向驗：把兩步對調的 workflow **確實**會被判成不合格",
       _ro is not None and not (_ro[0] < _ro[1]),
       f"⛔ 對調了還說通過（位置 {_ro}）⇒ 這一道是死的")

    # ⛔ 判準要**指名那一支**：`_loops >= 1` 全庫加總的話，
    #   feeds.yml 的迴圈改寫法時 backfill.yml 那個還在 ⇒ 照樣綠（突變 M1 實測）。
    ck("★ `feeds.yml` 的逐年迴圈真的**掃到了**（⛔ 掃到 0 個跟全部通過長得一樣）",
       _loops_by.get("feeds.yml", 0) >= 1,
       f"⛔ feeds.yml 只掃到 {_loops_by.get('feeds.yml', 0)} 個 `for Y in …`"
       "　⇒ 多半是迴圈改寫法了、而這道 pattern 沒跟上")

    # ══════════════════════════════════════════════════════════════
    # ⭐⭐ `order: newest` 那一支：⛔ 不比字串，**真的把那幾行交給 bash 跑**
    #
    # 使用者 2026-09-13 要「先跑 2026 的讓我先用」⇒ 逐年順序要能反過來。
    # ⚠ 而「順序錯了」的表現是：它照樣成功、照樣推、照樣寫 runlog，
    #   ⛔ 只是先補的是 2015——**要三小時之後才看得出來**。
    # ⇒ 這一節把 workflow 裡算 `YEARS` 的那幾行抽出來，兩種 order 各跑一次。
    # ══════════════════════════════════════════════════════════════
    _fe = io.open(".github/workflows/feeds.yml", encoding="utf-8").read()
    _m = re.search(r"( *Y0=.*?\n)(.*?\n *fi\n)", _fe, re.S)

    def _years(order):
        """→ bash 真的算出來的年份序列（字串）。⛔ 算不出來回 ''。"""
        if not _m:
            return ""
        frag = (_m.group(1) + _m.group(2)).replace(
            "${{ inputs.start }}", "2015-01-01").replace(
            "${{ inputs.end }}", "2026-09-12").replace(
            "${{ inputs.order }}", order)
        r = subprocess.run(["bash", "-c", frag + "\necho $YEARS"],
                           capture_output=True, text=True)
        return " ".join(r.stdout.split())

    _old, _new = _years("oldest"), _years("newest")
    ck("★ `order=oldest` ⇒ bash 真的算出 2015 → 2026",
       _old.startswith("2015 ") and _old.endswith(" 2026"), f"⛔ 算出 {_old!r}")
    ck("★⭐ `order=newest` ⇒ bash 真的算出 **2026 → 2015**"
       "（⛔ 不是比字串——把那一支拿掉時字串檢查照樣綠）",
       _new.startswith("2026 ") and _new.endswith(" 2015"), f"⛔ 算出 {_new!r}")
    ck("★ 反向驗：兩種順序**真的不同**，而且年份集合一樣"
       "（⛔ 只換順序，不可以換範圍）",
       bool(_old) and _old != _new and sorted(_old.split()) == sorted(_new.split()),
       f"oldest={_old!r}｜newest={_new!r}")

    # ══════════════════════════════════════════════════════════════
    # ⭐⭐ YAML 本身合不合法。⛔ 這一道**本來完全沒有**，而它今天出事了
    #
    # CLAUDE.md 六點五 記的是「**YAML 合法 ≠ 裡面的 shell 合法**」，
    # ⇒ 我們做了 shell 那一半，⚠ 而 YAML 那一半因為 runner 上沒有 `yaml`
    #   被拿掉了，**從此沒有任何地方驗它**。
    #
    # 2026-09-13 的災情（`forward.yml`）：
    #     run: bash push_data.sh "forward: 前瞻紀錄（…）"
    #   單行 `run:` 的值裡有 `forward: `（冒號＋空白）⇒ YAML 讀成對映 ⇒ **整份解析失敗**。
    # ⛔⛔ 而 GitHub **照樣把它註冊成一支 workflow**（`state: active`），
    #   只是名字顯示成檔案路徑、`workflow_dispatch` **靜靜不存在**
    #   ——派工時才回「Workflow does not have 'workflow_dispatch' trigger」。
    #   ⚠ 排程那一半會不會跑？**沒有任何地方會說。**
    #
    # ⇒ 兩層：① 有 `yaml` 就真的 parse（本機 pre-commit 一定有）
    #        ② ⭐ 沒有也擋得住這一類：**單行 `run:` 的值含 `: ` 就要整串加引號**
    #          ——零相依，而且 runner 上跳不掉。
    # ══════════════════════════════════════════════════════════════
    try:
        import yaml as _yaml
    except ImportError:
        _yaml = None
    # ⛔⛔ 這裡**不可以用 `ck`**。第一版我寫成斷言 ⇒ runner 上沒有 `yaml`
    #   ⇒ 這一步 `exit 1` ⇒ ⛔ **九支 workflow 的第二步全部當場紅**，
    #   而「把程式同步到 main」在它後面 ⇒ 那一趟什麼都沒搬（實測 probe run 52）。
    # ⚠ 這一節本來就是「有就多驗一層」——⛔ 環境缺套件不是**這個 repo** 壞掉。
    # ⇒ 大聲印出來，但不算失敗；真正跳不掉的是下面那道零相依的。
    print("  " + ("--   有 `yaml`，多驗一層（parse／name／workflow_dispatch）"
                  if _yaml is not None else
                  "--   ⚠ 這台**沒有** `yaml` ⇒ 上面那一層整個沒跑，"
                  "只剩下面那道零相依的（⛔ 不要把這行讀成『驗過了』）"))
    if _yaml is not None:
        for f in files:
            short = os.path.basename(f)
            try:
                doc = _yaml.safe_load(io.open(f, encoding="utf-8"))
                bad = None
            except Exception as ex:                            # noqa: BLE001
                doc, bad = None, str(ex).replace("\n", " ")[:120]
            ck(f"{short}｜YAML 真的 parse 得過", bad is None, f"⛔ {bad}")
            if doc:
                # ⛔ YAML 1.1 把 `on:` 讀成布林 True ⇒ 要兩個鍵都問
                trig = doc.get(True, doc.get("on"))
                ck(f"{short}｜有 `name:` 與觸發條件"
                   "（⛔ 缺 name 時 GitHub 會拿檔案路徑當名字，那是解析壞掉的徵兆）",
                   bool(doc.get("name")) and bool(trig),
                   f"name={doc.get('name')!r} 觸發={trig!r}")
                # ⭐ 每一支都要有 `workflow_dispatch`，⛔ 不是「有觸發就好」。
                #   CLAUDE.md 四點六③：**排程與 push 觸發的一律是 `main`**
                #   ⇒ 要驗分支上剛加的東西，**只能** `workflow_dispatch` 指定分支。
                #   ⚠ 沒有它，分支上的新步驟永遠只能「等排程跑到」——而那跑的是另一份程式。
                ck(f"{short}｜有 `workflow_dispatch`"
                   "（⛔ 沒有的話，分支上剛改的東西沒有任何辦法驗）",
                   isinstance(trig, dict) and "workflow_dispatch" in trig,
                   f"⛔ 觸發只有 {list(trig) if isinstance(trig, dict) else trig}")

    # ⭐ 零相依那一道：單行 `run:`（⛔ 不是 `run: |`）的值含 `: ` 就一定要整串加引號。
    _rx = re.compile(r"^\s*run:\s*(?![|>])(.+)$")
    for f in files:
        short = os.path.basename(f)
        for i, ln in enumerate(io.open(f, encoding="utf-8").read().split("\n"), 1):
            m = _rx.match(ln)
            if not m:
                continue
            v = m.group(1).strip()
            quoted = (v[:1] == v[-1:] and v[:1] in ("'", '"'))
            ck(f"{short}:{i}｜單行 `run:` 的值含 `: ` 時有整串加引號"
               "（⛔ 沒加 ⇒ YAML 讀成對映 ⇒ 整份解析失敗，而 GitHub 照樣註冊）",
               (": " not in v) or quoted, f"⛔ {v[:70]}")

    # ══════════════════════════════════════════════════════════════
    # ⭐⭐ `sync_code.sh` 的排除清單 ＝「main 是唯一寫入者」的樹
    #
    # ⚠ 2026-09-13 付過代價：`forward.yml` 在 main 上寫了
    #   `backtest/forward/runlog.md` 的 02:42 區塊，⇒ 同步那一步把**分支上那份舊的**
    #   搬過去 ⇒ 那一塊被刪掉（−4 行）。⛔ 而 `git diff` 看起來完全正常、那一趟是綠的。
    #   ⭐ 這正是 CLAUDE.md 四點六，只是主詞從 `data/` 換成 `backtest/forward/`。
    #
    # ⇒ 這一節**真的把那幾行交給 bash 跑**，⛔ 不是比字串——
    #   排除清單打錯字的話，它照樣同步、照樣綠，而累積檔會被蓋掉。
    # ══════════════════════════════════════════════════════════════
    _sc = io.open("sync_code.sh", encoding="utf-8").read()
    _m2 = re.search(r"(EXCLUDE_TREES=\"\n.*?\n\")", _sc, re.S)
    ck("★ `sync_code.sh` 有排除清單", bool(_m2), "⛔ 找不到 EXCLUDE_TREES")
    _spec = []          # ⛔ 先給預設值：下面那一層在 main 上是**唯一**的守衛，
                        #   ⚠ 而它讀 `_spec` ⇒ 抓不到區塊時要判紅，⛔ 不是 NameError
    if _m2:
        _frag = (_m2.group(1) + '\nSPEC=""\n'
                 'for T in $EXCLUDE_TREES; do SPEC="$SPEC :(exclude)$T"; done\n'
                 'echo $SPEC')
        _r = subprocess.run(["bash", "-c", _frag], capture_output=True, text=True)
        _spec = _r.stdout.split()
        ck("★ bash 真的算出 `:(exclude)data`（⛔ 少了它，別的 workflow 剛寫的資料會被蓋）",
           ":(exclude)data" in _spec, f"⛔ 算出 {_spec}")
        ck("★ bash 真的算出 `:(exclude)backtest/forward`"
           "（⛔ 少了它，main 上的前瞻紀錄會被分支那份舊的蓋掉）",
           ":(exclude)backtest/forward" in _spec, f"⛔ 算出 {_spec}")
    # ⛔ 比**非註解**那幾行，⚠ 不是「這個路徑在不在檔案裡」
    #   ——它在說明註解裡也有一份 ⇒ 第一版突變全綠（2026-09-13，今天第四次）。
    _scbody = "\n".join(ln for ln in _sc.split("\n")
                        if not ln.lstrip().startswith("#"))
    # ⛔ 而且要比**真的取檔那一行**：只比「這個路徑有沒有出現」的話，
    #   前面那道 `git cat-file -e` 就足以讓它綠，⚠ 而 checkout 那行早就壞了。
    _rulechk = [ln for ln in _scbody.split("\n")
                if "git checkout" in ln and "backtest/forward/RULE.md" in ln]
    ck("★ 而 `RULE.md` 有例外放行（⛔ 整個目錄排除的話，判準檔永遠到不了 main）",
       len(_rulechk) == 1, f"⛔ 取 RULE.md 的那一行：{_rulechk}")
    # ⭐ 累積檔**不可以留在這個分支上**——留著的話，排除清單一旦被拿掉就會再犯一次。
    #   ⚠ 這是第二道，跟排除清單是**兩層**，⛔ 不是重複。
    #
    # ⛔⛔ 2026-09-13 付過代價：第一版直接斷言「工作區裡沒有這些檔」，
    #   ⚠ 而它的**主詞是分支**——在 **main** 上那些檔本來就該在（forward.yml 寫的）
    #   ⇒ ⛔ 這一步在 main 上一跑就紅 ⇒ **九支 workflow 的第二步全部紅**，
    #     而「把程式同步到 main」排在它後面 ⇒ 那一趟什麼都沒搬。
    #   ⭐ 這跟今天早上那條 `yaml` 斷言是**同一個形狀**（六點五）：
    #     ⛔ 一條「在某個環境下必然不成立」的斷言，等於把整條線鎖死。
    # ⇒ 只在**不是 main** 的 ref 上驗；在 main 上**大聲印出這一層沒跑**。
    _ref = (os.environ.get("GITHUB_REF_NAME")
            or subprocess.run(["git", "rev-parse", "--abbrev-ref", "HEAD"],
                              capture_output=True, text=True).stdout.strip())
    # ⭐⭐ 2026-09-15 加後兩個：`p4_types/` 的 `universe.csv` 與 `records.csv`。
    #   ⚠ 它們 09-15 之前是**回測線分支上的種子檔**，我一次性搬上 main
    #   ⇒ ⭐ **從那一刻起它們換了寫入者**：main 上的 `forward.yml` 每月 append
    #     （`universe.csv` 的 `first_seen` 取小／`last_seen` 取大是讀既有檔算的）
    #   ⇒ ⛔ 分支上再留一份，就是四點六那個「分支那份永遠是舊的」。
    # ⚠ 而同一個目錄的 `README.md` 與 `v0_…md` **不進這張清單**：
    #   它們是靜態文件、沒有人在 append ⇒ ⛔ 判準是**誰寫它**，不是「同一個目錄」。
    _accum = ("backtest/forward/runlog.md", "backtest/forward/state_N30.json",
              "backtest/forward/state_N40.json", "backtest/forward/_runs.jsonl",
              "backtest/forward/p4_types/universe.csv",
              "backtest/forward/p4_types/records.csv")
    if _ref == "main":
        # ⛔ 這一行要寫成**不會被讀成「驗過了」**的樣子（六點五）
        print("  --   ⚠ 這一趟在 **main** 上 ⇒ 「分支不留累積檔」那一層**整個沒跑**"
              "（⛔ 不要把這行讀成『驗過了』；那些檔在 main 上本來就該在）")
    else:
        for _bad in _accum:
            ck(f"★ 分支（{_ref}）上**沒有** `{_bad}`（⛔ 那是 main 上 forward.yml 寫的累積檔）",
               not os.path.exists(_bad),
               "⛔ 它在分支上 ⇒ 排除清單一旦失效就會蓋掉 main 的")
    # ⭐ 而**不論在哪個 ref**，排除清單都必須擋住它們——⛔ 上面那一層跳過時，
    #   這一層就是唯一的守衛，所以它不可以跟著跳過。
    for _bad in _accum:
        ck(f"★ 排除清單真的擋得住 `{_bad}`（⛔ 這一層在 main 上也要跑）",
           any(_bad.startswith(x[len(":(exclude)"):])
               for x in _spec if x.startswith(":(exclude)"))
           or _bad == "backtest/forward/RULE.md",
           f"⛔ 排除清單算出來是 {_spec}")

    # ⭐ 八支的同步段只准有一份實作（四點五）——⛔ 這一段本來逐字抄了八份。
    _inline = [os.path.basename(f) for f in files
               if "git checkout -q -B _sync origin/main" in
               io.open(f, encoding="utf-8").read()]
    ck("★ 沒有任何 workflow 還把同步邏輯 inline 抄一份（⛔ 一律呼叫 `sync_code.sh`）",
       not _inline, f"⛔ 還 inline 的：{_inline}")

    # ══════════════════════════════════════════════════════════════
    # ⭐ 相依套件要裝在**用它之前**。⛔ 判準是**順序**，不是「有沒有那一步」
    #   （跟上面「取 main 排在回補之前」同一個形狀）。
    # ⚠ 2026-09-13 回測線在我的分支上讀出來的：`forward.yml` 少了
    #   `pip install pandas numpy` ⇒ 會在「跑前瞻紀錄」那步 ImportError，
    #   ⛔ 而失敗的樣子是「那個月沒跑」——正是前瞻紀錄最怕的形狀。
    # ══════════════════════════════════════════════════════════════
    for f in files:
        src = io.open(f, encoding="utf-8").read()
        use = src.find("backtest.forward_and")
        if use < 0:
            continue
        inst = src.find("pip install")
        ck(f"{os.path.basename(f)}｜`pip install` 排在跑 `forward_and` **之前**",
           0 <= inst < use,
           f"⛔ 位置 pip={inst} / forward_and={use}"
           "　⇒ 會 ImportError，而失敗的樣子是「那個月沒跑」")
        # ⛔ 比的是**那一行 `pip install` 本身**，⚠ 不是「這兩個字在不在檔案裡」
        #   ——第一版我寫 `"numpy" in src`，而 `numpy` 在我自己的註解裡也有一份
        #   ⇒ 把 numpy 從安裝行拿掉的突變 **全綠**（2026-09-13 當場踩到）。
        _pipln = [ln for ln in src.split("\n")
                  if "pip install" in ln and not ln.lstrip().startswith("#")]
        ck(f"{os.path.basename(f)}｜`pip install` 那一行**真的**同時裝 pandas 與 numpy"
           "（⛔ `forward_and` 兩個都 import）",
           bool(_pipln) and all("pandas" in ln and "numpy" in ln for ln in _pipln),
           f"⛔ 安裝行：{_pipln}")

    # ══════════════════════════════════════════════════════════════
    # ⭐⭐ `push_data.sh` 的 `PUSH_TREES`：⛔ 預設值壞掉 ＝ **八支全部推空**
    #
    # 2026-09-13 為了 `forward.yml`（輸出在 `backtest/forward/`，不在 `data/`）
    # 把三個寫死的 `data` 換成 `$TREES`。⚠ 而如果預設值打錯，
    # 八支 workflow 會**照樣綠、照樣說「沒有變動，不 commit」**——
    # ⛔ 那正是 CLAUDE.md 四點二那一族：中間那一步成功了，就被當成整件事成功了。
    # ⇒ 這一節**真的把那一行交給 bash 跑**，⛔ 不是比字串。
    # ══════════════════════════════════════════════════════════════
    _pd = io.open("push_data.sh", encoding="utf-8").read()
    _defline = [ln for ln in _pd.split("\n") if ln.startswith("TREES=")]
    ck("★ `push_data.sh` 有且只有一行定義 `TREES`", len(_defline) == 1, _defline)
    if _defline:
        _r = subprocess.run(["bash", "-c", _defline[0] + "; echo $TREES"],
                            capture_output=True, text=True)
        ck("★ 不帶 `PUSH_TREES` 時，bash 真的算出 `data`"
           "（⛔ 八支 workflow 全靠這個預設值）",
           _r.stdout.strip() == "data", f"⛔ 算出 {_r.stdout.strip()!r}")
        _r2 = subprocess.run(
            ["bash", "-c", "PUSH_TREES=backtest/forward; " + _defline[0]
             + "; echo $TREES"], capture_output=True, text=True)
        ck("★ 帶了 `PUSH_TREES` 時真的換過去", _r2.stdout.strip() == "backtest/forward",
           f"⛔ 算出 {_r2.stdout.strip()!r}")
    _hard = [ln for ln in _pd.split("\n")
             if ("git add -A data" in ln or 'git diff --name-only "$BASE" "$DC" -- data' in ln)
             and not ln.lstrip().startswith("#")]
    ck("★ 沒有任何一處還寫死 `data`（⛔ 漏改一處 ⇒ 那一處永遠只搬 data）",
       not _hard, f"⛔ 還寫死的：{_hard}")

    # ══════════════════════════════════════════════════════════════
    # ⭐⭐ 前瞻紀錄那三道**要一起成立**（回測線 2026-09-15 0141 §一）
    #
    # `p4_types/universe.csv` 的 `first_seen` 取小／`last_seen` 取大，
    # 是 `forward_p4` 讀既有檔時算的 ⇒ ⛔ 它算得對的**前提**有三個：
    #
    #   ① `forward.yml` 有「只准在 main 上跑」            ⇒ 讀到的是最新那份
    #   ② `sync_code.sh` 的 EXCLUDE_TREES 有 backtest/forward ⇒ 分支不會反向蓋回去
    #   ③ `push_data.sh` 的 LEDGERS 有那兩個檔            ⇒ 推回去時逐鍵合併不掉列
    #
    # ⛔ 缺**任何一道**，取小取大就會錯，⚠ 而錯的樣子是「某個月不見了」
    #   ——⭐ 而前瞻紀錄**補不回來**（重算出來的就不是前瞻了）。
    # ⇒ 三道釘成**一條**斷言：拿掉任何一道都紅，⛔ 不是分成三條讓人以為可以少一道。
    # ══════════════════════════════════════════════════════════════
    _sc = io.open(os.path.join(here, "sync_code.sh"), encoding="utf-8").read()
    _fw = io.open(os.path.join(here, ".github", "workflows",
                               "forward.yml"), encoding="utf-8").read()
    _three = {
        "① forward.yml 只准在 main 上跑": '"$BR" != "main"' in _fw,
        "② sync_code.sh 排除 backtest/forward":
            re.search(r"EXCLUDE_TREES=\"[^\"]*backtest/forward", _sc) is not None,
        "③ push_data.sh 的 LEDGERS 有 p4_types 那兩個檔":
            "backtest/forward/p4_types/records.csv:" in _pd
            and "backtest/forward/p4_types/universe.csv:" in _pd,
    }
    _bad3 = [k for k, v in _three.items() if not v]
    ck("⭐⭐ 前瞻紀錄那三道**全部**還在（⛔ 缺一道，`first_seen`／`last_seen` 就會錯）",
       not _bad3,
       f"⛔ 沒了：{_bad3}"
       "　⇒ 錯的樣子是「某個月不見了」，⚠ 而前瞻紀錄**補不回來**"
       if _bad3 else "三道都在")

    # ══════════════════════════════════════════════════════════════
    # ⭐⭐ 而 G2（`longhalt.csv`）是這一族裡**唯一補不回來**的那一個
    #
    # 那三條端點只有當日（`Date` 相異值 1 種）⇒ ⛔ 被整檔覆蓋掉就是**永久損失**，
    # ⚠ 而它的樣子跟四點六開頭那句一字不差：`git diff` 一加一減，像「重算過」。
    # ⇒ 兩道要一起成立，⛔ 缺一道都會靜悄悄地掉列：
    #   ① `push_data.sh` 的 LEDGERS 有它  ⇒ 推回去時逐鍵合併，main 的列不會消失
    #   ② `longhalt.save()` 自己擋「列數變少」⇒ 本機那一趟也不會把自己寫少
    # ══════════════════════════════════════════════════════════════
    _lh = io.open(os.path.join(here, "longhalt.py"), encoding="utf-8").read()
    _two_lh = {
        "① push_data.sh 的 LEDGERS 有 longhalt.csv":
            "data/meta/longhalt.csv:" in _pd,
        "② longhalt.save() 自己擋「合併後列數變少」":
            "if len(cur) < before:" in _lh,
    }
    _bad_lh = [k for k, v in _two_lh.items() if not v]
    ck("⭐⭐ G2 累積檔那兩道**全部**還在（⛔ 缺一道 ⇒ 靜悄悄掉列，而它**補不回來**）",
       not _bad_lh, f"⛔ 沒了：{_bad_lh}" if _bad_lh else "兩道都在")
    # ⭐ 而主鍵要跟程式**真的用的那一個**一致：⛔ 只寫 (src, stock_id) 的話，
    #   同一檔的第二筆案件會被**吃掉**，⚠ 而畫面上只是「那一列又更新了一次」。
    _lk = re.search(r"data/meta/longhalt\.csv:([^\s]+)", _pd)
    ck("⭐ 而 LEDGERS 的主鍵含 `start_date` **與** `flags`"
       "（⛔ 兩種形狀各用一個，少一個就會吃掉另一種）",
       bool(_lk) and "start_date" in _lk.group(1) and "flags" in _lk.group(1),
       _lk.group(1) if _lk else "⛔ 清單裡找不到它")

    # ⭐⭐ 而第四道：**排程本身**。⛔ 上面那三道都在、而 cron 被拿掉的話，
    #   那一支從此再也不會跑，⚠ 而畫面上什麼都不會說（沒有失敗、沒有紅）
    #   ——正是「不累積就永久失去」那一族最怕的形狀。
    # ⇒ 判準**兩個方向都比**（三點1）：
    #   ① 每一條 cron 都有人認得（⛔ 否則那一趟會 `exit 1`，白跑）
    #   ② 每一個 case 分支都對得上一條 cron（⛔ 否則是 cron 被拿掉了，而分支留著）
    _crons = set(re.findall(r'-\s*cron:\s*"([^"]+)"', _fw))
    _arms = set(re.findall(r'^\s*"([0-9*/, -]+)"\)\s*RUN_', _fw, re.M))
    ck("⭐⭐ forward.yml：每一條 cron 都有對應的分支"
       "（⛔ 少一條 ⇒ 那一趟 exit 1 白跑）",
       _crons <= _arms, f"⛔ 沒人認得：{sorted(_crons - _arms)}｜cron={sorted(_crons)}")
    ck("⭐⭐ 而反過來：每一個分支都對得上一條 cron"
       "（⛔ 對不上 ＝ **cron 被拿掉了**，而那一支從此不會跑、沒有任何地方會說）",
       _arms <= _crons, f"⛔ 沒有 cron 的分支：{sorted(_arms - _crons)}")
    ck("★ 這兩道真的**掃到了**（⛔ 0 條 cron 跟全部通過長得一樣）",
       len(_crons) >= 2, f"{len(_crons)} 條 cron｜{len(_arms)} 個分支")

    # ══════════════════════════════════════════════════════════════
    # ⭐⭐ 自測步驟紅了，**有沒有任何地方會說**（2026-09-15 加）
    #
    # ⛔ 已經發生過：`probe.yml` 的「驗十四支探針跑得完」寫成
    #   `run: python selftest_probes.py`，而註解說「不加 continue-on-error
    #   ⇒ 連跑都跑不完就不必往下打」。⚠ **那句話是假的**：後面兩步都是
    #   `if: always()` ⇒ 它紅了，整趟照樣跑完、照樣 commit，
    #   ⛔ 而 `_last_run.md` 裡沒有任何一塊提到它。
    #
    # ⇒ 判準：**一支 workflow 只要有任何 `if: always()` 的步驟，
    #   它裡面的自測步驟就一定要走 `ci_step.py`**（記下 rc ⇒ 進 runlog ⇒ 進 commit）。
    # ⚠ 例外是「零相依」那幾道：它們排在 `if: always()` 步驟**之前**而且
    #   本來就該擋住同步，⛔ 而那個「擋得住」現在也只是說法——
    #   ⇒ 所以判準只放行**檔名帶 `selftest_` 而且在同一支裡沒有 always 步驟**的。
    # ══════════════════════════════════════════════════════════════
    for f in files:
        short = os.path.basename(f)
        txt = io.open(f, encoding="utf-8").read()
        if "if: always()" not in txt:
            continue
        naked = re.findall(r"^\s*run:\s*python3?\s+(selftest_[A-Za-z0-9_]+\.py)\s*$",
                           txt, re.M)
        # ⭐ 零相依那幾道（排在同步之前、要擋住同步的）不算：它們是**擋門**的，
        #   ⛔ 走 ci_step 會把它們變成「記一筆就放行」。
        gate = set(re.findall(r"零相依[^\n]*\n\s*run:\s*python3?\s+"
                              r"(selftest_[A-Za-z0-9_]+\.py)", txt))
        gate |= set(re.findall(r"run:\s*python3?\s+(selftest_[A-Za-z0-9_]+\.py)"
                               r"[\s\S]{0,200}?零相依", txt))
        bare = [n for n in naked if n not in gate]
        ck(f"⭐⭐ {short}：自測步驟紅了會被說出來"
           "（⛔ `if: always()` 在後面 ⇒ 不走 `ci_step.py` 的紅**沒有任何地方會說**）",
           not bare, f"⛔ 這幾支是裸跑的：{sorted(set(bare))}")
        # ⛔ 比的是**真的有一行 `run:` 在跑它**，⚠ 不是「這三個字出現在檔案裡」
        #   ——`probe.yml` 的註解裡本來就寫著 `ci_report.py`
        #   ⇒ 比字串的話這一條永遠綠（突變 R3 當場證明）。
        runs_step = re.search(r"^\s*run:\s*python3?\s+ci_step\.py\b", txt, re.M)
        runs_report = re.search(r"^\s*run:\s*python3?\s+ci_report\.py\b", txt, re.M)
        if runs_step:
            ck(f"  {short}：有 `ci_step.py` 就一定要有 `ci_report.py`"
               "（⛔ 只記不說 ＝ 沒說）", bool(runs_report),
               "⛔ 記了 rc 卻沒有人把它寫成 runlog 區塊")

    # ══════════════════════════════════════════════════════════════
    # ⛔⛔ 單行 `run:` **不可以有續行**（2026-09-15 付過代價）
    #
    # ```yaml
    # run: python ci_step.py selftest_mops_history.py
    #   python selftest_revenue_complete.py        ← ⛔ 這是**續行**
    # ```
    # ⇒ YAML 把它折成**一個純量**：
    #   `python ci_step.py selftest_mops_history.py python selftest_revenue_complete.py`
    # ⇒ ⭐ 第二支**從來沒有被跑過**，⚠ 而它的檔名出現在 workflow 裡
    #   ⇒ 「每一支自測都有人跑」那道守門一直是綠的。
    #
    # ⇒ ⭐ 這是四點二的又一個：**「檔名在 workflow 裡」≠「它會被執行」。**
    # ⚠ 要兩個方向都有人守：這一道擋 YAML 折行，`ci_step.py` 自己擋多餘參數。
    # ══════════════════════════════════════════════════════════════
    for f in files:
        short = os.path.basename(f)
        lines = io.open(f, encoding="utf-8").read().splitlines()
        folded = []
        for i, ln in enumerate(lines):
            m = re.match(r"^(\s*)run:\s*(?!\||>)(\S.*)$", ln)
            if not m:
                continue
            ind = len(m.group(1))
            nxt = lines[i + 1] if i + 1 < len(lines) else ""
            if nxt.strip() and not nxt.lstrip().startswith("#") \
                    and len(nxt) - len(nxt.lstrip()) > ind:
                folded.append(f"第 {i + 1} 行：{m.group(2)[:50]} ← {nxt.strip()[:40]}")
        ck(f"⛔⛔ {short}：單行 `run:` 沒有續行"
           "（⚠ 有續行 ⇒ YAML 折成一串 ⇒ 後面那支**根本沒被跑**，而守門照樣綠）",
           not folded, "；".join(folded))

    # ⛔⛔ 每一支都要 `fetch-depth: 0`（2026-09-15 加）
    #   shallow clone（預設 depth 1）⇒ `push_data.sh` 的 rebase 與
    #   `sync_code.sh` 的比較都拿不到歷史，⚠ 而失敗的方式包含「看起來正常」。
    #   ⭐ 而它最安靜的後果是：在 shallow clone 裡量「倉庫多大／歷史佔多少」
    #     **一律是錯的**——2026-09-15 我照那個數字連錯三次，三次都作廢。
    for f in files:
        short = os.path.basename(f)
        txt = io.open(f, encoding="utf-8").read()
        # ⭐ 2026-10-16：完全不 checkout 的 workflow（例 daily_watchdog.yml 只打 GitHub API）
        #   沒有 clone ⇒ 沒有 rebase／比較 ⇒ 這條的理由不適用 ⇒ 不要求（⛔ 有 checkout 就一定要 depth 0）
        if "actions/checkout" not in txt:
            continue
        m = re.search(r"uses:\s*actions/checkout@[^\n]*\n(?:[^\n]*\n){0,12}?"
                      r"\s*fetch-depth:\s*0", txt)
        ck(f"⛔ {short}：checkout 有 `fetch-depth: 0`"
           "（⚠ shallow clone ⇒ rebase／比較拿不到歷史，而失敗方式包含「看起來正常」）",
           bool(m), "⛔ 沒有 ⇒ 預設 depth 1")

    check_rc_debt(files)

    # ══════════════════════════════════════════════════════════════
    # ⭐⭐ `.githooks/pre-commit` 的「改到 X.py 就跑 selftest_X.py」那一道，
    #   對**命名不是一對一**的那兩族靜靜什麼都沒做 ⇒ `covering_tests()` 補上。
    #   ⛔ 而這裡驗的是**終點**：那兩族真的對應得到，而且 hook 真的會去問它。
    # ══════════════════════════════════════════════════════════════
    probes = sorted(os.path.basename(x) for x in
                    glob.glob(os.path.join(here, "*_probe.py"))
                    if not os.path.basename(x).startswith("selftest_"))
    # ⚠ 母體要標清楚：**不是每一支探針都有自測**（實測 5 支沒有：
    #   bsr／finmind／otc_adj／reduce／reduce_ratio）⇒ ⛔ 這裡不可以斷言「全部都有」，
    #   那會把一條「我知道它沒有」的事實寫成紅燈，然後被學會忽略（四點五）。
    #   ⇒ ⭐ 斷言改成「**`selftest_probes.py` 的 SECTIONS 列到的那幾支**都對應得到」
    #     ——那才是這一道要守的東西（hook 對整族靜靜什麼都沒做）。
    import selftest_probes as _SP
    listed = sorted(_SP.SECTIONS)
    miss = [b for b in listed
            if "selftest_probes.py" not in covering_tests(b + ".py", here)]
    ck(f"⭐⭐ `SECTIONS` 列到的 {len(listed)} 支探針都對應得到 `selftest_probes.py`"
       "（⛔ 檔名相等那條規則對整族都是「這一層沒跑」）",
       bool(listed) and not miss, f"⛔ 對應不到：{miss}")
    # ⭐ 順帶把「哪幾支探針一個自測都沒有」**印出來**——⛔ 不算失敗，
    #   ⚠ 但它不可以是隱形的（六點五：條件不成立就大聲印「這一層沒跑」）。
    naked = [b for b in probes if not covering_tests(b, here)]
    if naked:
        print(f"  ⚠ **這一層沒跑**：{len(naked)} 支探針一個自測都對應不到"
              f"　{naked}　⇒ ⛔ 不算失敗，但改到它們時 hook 幫不上忙")
    # ⭐ 母體大小自己是一道斷言（第七點第九個：⛔ 不是 0 筆，是母體被判準縮小了）
    ck("⭐ 母體沒有被判準縮小（`*_probe.py` 至少 20 支）",
       len(probes) >= 20, f"只掃到 {len(probes)} 支：{probes}")
    # ⭐ 排序：import 的那一支要排在「只掃原始碼」那種弱的前面
    #   （`mops_probe` 同時被 `selftest_probes`（import）與 `selftest_ca_chain`
    #     （字串常數）沾到 ⇒ ⛔ 順序反了的話，讀 log 的人會以為前者沒跑）
    _mp = covering_tests("mops_probe.py", here)
    # ⛔ 這裡本來寫 `_mp[0] == "selftest_probes.py"` —— 把「強」寫死成一個檔名。
    #   ⚠ 2026-09-24 新增 `selftest_mops_probe.py`（檔名一對一而且 import）
    #     ⇒ 它【本來就該排第一】，而那條斷言把它判成紅 ⇒ 紅在一個假原因上。
    #   ⇒ ⭐ 改成講意圖：強的（import／檔名一對一）要排在弱的（只掃原始碼）前面。
    _STRONG = ("selftest_mops_probe.py", "selftest_probes.py")
    _WEAK = "selftest_ca_chain.py"
    ck("⭐ 排序：**強的**（import／檔名一對一）排最前（⛔ 不是只掃原始碼的那種）",
       bool(_mp) and _mp[0] in _STRONG, str(_mp))
    # ★ 反向樣本：弱的那一支【必須仍然在名單裡】，
    #   ⛔ 否則上面那條會退化成「名單非空」而永遠綠
    ck("★ 而只掃原始碼的那一支仍然在名單裡、⛔ 只是不排第一",
       _WEAK in _mp and _mp[0] != _WEAK, str(_mp))
    ck("⭐ 命名不一對一的另一族也對應得到（`shares_check.py`）",
       "selftest_shares.py" in covering_tests("shares_check.py", here),
       str(covering_tests("shares_check.py", here)))
    # ⛔ 反向：一個**沒有人測**的模組要回空的，⛔ 不可以亂認一支
    ck("⛔ 沒有人測的模組回**空的**（⚠ 亂認一支比沒認更糟）",
       covering_tests("__沒有這個模組__.py", here) == [], "")
    # ⛔⛔ 而「②要扣掉 docstring」得**拿合成的 AST 驗**，⛔ 不是拿現場的檔
    #   ——現場沒有「只在 docstring 出現」的模組名 ⇒ 那個突變會全綠
    #   （第七點第七個：拿現場資料驗判準，等於把斷言綁在「還沒發生」上）。
    _t = ast.parse('"""說明裡提到 xyz_probe。"""\nA = "abc_probe"\n')
    _ss = _nondoc_strings(_t)
    ck("⛔⛔ `_nondoc_strings` **扣掉 docstring**（⚠ 不扣就會亂認）",
       "abc_probe" in _ss and not any("xyz_probe" in x for x in _ss), str(_ss))
    # ⭐⭐ 而 hook 真的會去問它——⛔ 不是「我寫了一個函式」就算數（四點二）
    hook = os.path.join(here, ".githooks", "pre-commit")
    htxt = io.open(hook, encoding="utf-8").read() if os.path.exists(hook) else ""
    ck("⭐⭐ `.githooks/pre-commit` 真的有一行去問 `--tests-for`"
       "（⛔ 只有函式存在不算——沒有人叫它就等於沒有）",
       "--tests-for" in htxt and "NOTEST=" in htxt,
       "⛔ hook 裡找不到 `--tests-for`")

    # ⭐⭐ 2026-09-24：hook 要清掉 git 匯出的環境變數
    #   ⛔ 不清 ⇒ 自測在暫存目錄建的沙盒 git 倉會被 GIT_DIR／GIT_INDEX_FILE
    #     導回真的 repo ⇒ 三支自測在 hook 裡假紅、單獨跑全過
    #   ⚠ 假紅比沒有檢查更糟：它教人用 `--no-verify`
    _hk = io.open(hook, encoding="utf-8").read()
    ck("⭐⭐ `.githooks/pre-commit` 有 `unset GIT_DIR`／`GIT_INDEX_FILE`"
       "（⛔ 不清 ⇒ 沙盒自測會被導回真 repo ⇒ 假紅）",
       "unset GIT_DIR" in _hk and "GIT_INDEX_FILE" in _hk,
       "hook 裡找不到那一行")
    ck("★ 而它排在 `STAGED=` **之後**（⛔ 之前 ⇒ 那一行會讀錯索引）",
       _hk.find("unset GIT_DIR") > _hk.find("STAGED="),
       "unset 在 %d／STAGED 在 %d"
       % (_hk.find("unset GIT_DIR"), _hk.find("STAGED=")))

    # ═══════════════════════════════════════════════════════════
    # ⭐⭐ **掃全庫的那一族自測，一定要進 hook 的跨檔守門清單**
    #
    # ⛔ 病根已經發生兩次，兩次都是同一個形狀：
    #   run 134  `selftest_no_data_delete` 紅 ⇒ step 6 failure ⇒ 步驟 7~16 skipped
    #   run 139  `selftest_zero_dep`（裡面是 `selftest_feed_days` 的全庫掃描）紅
    #            ⇒ 同樣 skip 掉「把程式同步到 main」⇒ ⭐ **兩個 commit 卡在分支上三天**，
    #            ⚠ 而我照著「main 上沒有我的修正」去讀資料，差一點判成「那個修正沒效」
    #
    # ⭐ 而這兩支的共同點是**掃全庫**：動到任何一支 .py 都可能讓它們紅，
    #   ⛔ 而 hook 的第三道只跑「同名的那一支自測」⇒ 這一族它天生看不到。
    # ⇒ 所以清單**不可以用手抄的**（四點五第九次：手抄名單放寬一次就漏 6 處）
    #   ——這一條**自己算**：誰掃全庫，誰就要在清單裡。
    # ⚠ 而「太慢 ⇒ 不收」是**正當**的出口（hook 的判準本來就是秒數）
    #   ⇒ ⭐ 那就要**具名寫出來**：`# SLOW-SCANNERS:` 那一行。
    #   ⛔ 不可以默默不收——那跟漏掉一支長得一模一樣。
    _hook_list = _slow = ""
    for _ln in htxt.splitlines():
        if _ln.strip().startswith("for G in ") and "selftest_" in _ln:
            _hook_list += _ln
        if _ln.strip().startswith("# SLOW-SCANNERS:"):
            _slow += _ln
    _scanners = []
    for _p in sorted(glob.glob(os.path.join(here, "selftest_*.py"))):
        _b = os.path.basename(_p)
        try:
            _st = ast.parse(io.open(_p, encoding="utf-8").read())
        except SyntaxError:
            continue
        for _n in ast.walk(_st):
            # `glob.glob(os.path.join(HERE, "*.py"))` ＝ 這一支在掃全庫
            if (isinstance(_n, ast.Call)
                    and getattr(_n.func, "attr", "") == "join"
                    and any(isinstance(_a4, ast.Constant) and _a4.value == "*.py"
                            for _a4 in _n.args)):
                _scanners.append(_b)
                break
    ck("⭐ 找得到「掃全庫」那一族（⛔ 0 支跟『全部都在清單裡』長得一樣）",
       len(_scanners) >= 2, f"{_scanners}")
    _miss = [b for b in _scanners if b not in _hook_list and b not in _slow]
    ck("⭐⭐ 掃全庫的自測**每一支**都在 hook 的跨檔守門清單裡，或具名列在"
       " `# SLOW-SCANNERS:`（⛔ 漏一支 ⇒ 它紅的那天會把「同步到 main」整步 skip 掉）",
       not _miss, f"⛔ 兩邊都沒有：{_miss}" if _miss else
       f"{len(_scanners)} 支｜慢的那幾支：{_slow.split(':', 1)[-1].strip()}")
    # ⛔ 而那條出口不可以變成「全部都丟進 SLOW」⇒ 釘住「hook 裡真的有幾支」
    ck("⭐ 而跨檔守門清單裡**真的有東西**（⛔ 全部丟進 SLOW ＝ 這道 hook 空了）",
       sum(1 for b in _scanners if b in _hook_list) >= 1,
       f"{[b for b in _scanners if b in _hook_list]}")

    # ═══════════════════════════════════════════════════════════
    # ⭐⭐ daily 的上櫃還原因子：**先抓 → 再補 → 才掃**
    #
    # 市場情報分析線 0020 §三裁定：接進 daily，⛔ **而排序要改**。
    # ⇒ 而順序錯的後果不是「少補一筆」，是**一道天天紅的閘門**
    #   （掃描排在補之前 ⇒ 即使這一趟補的正好就是它報的那幾筆）
    #   ⇒ ⭐ 而天天紅的閘門會被學會忽略（四點五）。
    #
    # ⛔ 而這一條不可以靠人記得——下一個人動那一步的時候，
    #   順序看起來只是幾行 `python xxx.py` 的先後。
    # ═══════════════════════════════════════════════════════════
    _dy = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                       ".github", "workflows", "daily.yml")
    _sh = "\n".join(b for _n, b in run_blocks(_dy))
    # ⛔⛔ 第一版用 `_sh.index(<字串>)` 找位置 ⇒ **當場踩到第七點⑧**：
    #   我自己在 daily.yml 寫的那段說明裡就有一行
    #   「② ⭐ **補**：`otc_adj.py --official` ＋ `adjust.py`」
    #   ⇒ 它**比真正要執行的那一行早** ⇒ 順序判斷當場翻車。
    # ⇒ ⭐ 改成只看**真的會執行的行**（去掉縮排後以 `python ` 開頭）。
    _cmds = [ln.strip() for ln in _sh.splitlines()
             if ln.strip().startswith("python ")]

    def _at(t):
        for i, ln in enumerate(_cmds):
            if t in ln:
                return i
        return -1
    _fetch = _at("otc_exright_history.py --no-scan")
    _fix = _at("otc_adj.py --official")
    # ⛔ `adjust.py` 在 daily 裡**有兩處**（早的那一處是上市那一輪）
    #   ⇒ 要找的是 **`--official` 之後**那一處，⛔ 不是第一處
    #   ——第一版拿到 idx 86（< fix 97）當場誤報：
    #   ⭐ 第九個那一族，**判準自己把對象選錯了**。
    _adj = next((i for i, ln in enumerate(_cmds)
                 if i > _fix >= 0 and "adjust.py" in ln), -1)
    _scan = _at("otc_exright_history.py --scan-only")
    ck("⭐ daily 裡三段都在（--no-scan／--official／--scan-only）",
       _fetch >= 0 and _fix >= 0 and _scan >= 0,
       f"fetch={_fetch}｜fix={_fix}｜scan={_scan}")
    ck("⭐⭐ 順序是**先抓 → 再補 → 才掃**"
       "（⛔ 掃描排在補之前 ＝ 一道天天紅的閘門）",
       0 <= _fetch < _fix < _scan,
       f"fetch={_fetch}｜fix={_fix}｜scan={_scan}")
    ck("⭐ 而 `adjust.py` 在**補之後、掃之前**"
       "（⛔ 不重算的話，`data/adj/` 還是舊的）",
       0 <= _fix < _adj < _scan, f"fix={_fix}｜adjust={_adj}｜scan={_scan}")
    ck("⛔ 而那兩支**不可以**再用不帶旗標的寫法跑"
       "（⚠ 那等於又把抓與掃綁回一起）",
       not [ln for ln in _cmds
            if ln in ("python otc_exright_history.py",
                      "python otc_reduce_history.py")],
       "daily 裡還有不帶旗標的那一行")


    # ══════════════════════════════════════════════════════════════
    # ⭐⭐ 同步步驟的順序（病根與範圍寫在 `sync_order_violations()` 上面）
    # ══════════════════════════════════════════════════════════════
    _synced = []
    for f in files:
        short = os.path.basename(f)
        _bad = sync_order_violations(run_blocks(f))
        if _bad is None:
            continue                      # ⛔ 沒有同步步驟 ⇒ 不適用，不是通過
        _synced.append(short)
        ck(f"⭐⭐ {short}｜`sync_code.sh` 排在所有會寫檔的步驟**之前**",
           not _bad,
           "⛔ 這幾步排在同步前："
           + "；".join(f"#{k + 1}「{n}」" for k, n, _s in _bad)
           + "　⇒ 它們留下未 commit 的檔 ⇒ `git checkout -B _sync` 被拒"
             " ⇒ 同步印「⚠ 切不過去」後 exit 0"
             " ⇒ ⚠ **綠燈，而這一趟的程式沒有上 main**")
    # ⭐ 母體自己要是一道斷言（第七點第九個）：掃到 0 支跟「全部通過」長得一樣。
    #   ⛔ 而母體要跟**原始檔裡非註解的** `sync_code.sh` 對得上——不對得上就代表
    #   `run_blocks()` 漏掃了那一步，⚠ 而漏掃的表現正是「這一支靜靜地不適用」。
    _raw = sorted(os.path.basename(f) for f in files
                  if [ln for ln in io.open(f, encoding="utf-8").read().split("\n")
                      if SYNC_CALL in ln and not ln.lstrip().startswith("#")])
    ck(f"★ 有同步步驟的母體（{len(_synced)} 支）跟原始檔對得上"
       "（⛔ 掃到 0 支跟全部通過長得一樣）",
       bool(_synced) and sorted(_synced) == _raw,
       f"⛔ 掃出 {sorted(_synced)}｜原始檔裡有 {_raw}")

    # ★★ 反向驗：⛔ 一條「永遠不會紅」的斷言，跟一條有效的斷言長得一模一樣。
    #   ⇒ 拿**真的出事的那一版**（9d5f548db 的 `crypto.yml`，run 35709086864
    #     跑的就是它）當樣本：判準必須當場指出「執行」排在同步之前。
    #   ⚠ 而修好的那一版（73073399b 之後）必須是乾淨的——⛔ 少了這一半，
    #     一條「看到什麼都說紅」的判準也會通過上面那一條。
    _bad_yml = (
        "jobs:\n  run:\n    steps:\n"
        "      - name: 自測（零相依，不連網）\n"
        "        run: python selftest_crypto.py\n"
        "      - name: 取 main 現有的虛擬貨幣資料\n"
        "        run: |\n          git fetch origin main\n"
        "          git checkout origin/main -- data/crypto || true\n"
        "      - name: 執行\n"
        "        run: |\n          python crypto.py --mode daily\n"
        "      - name: 把程式同步到 main\n"
        "        run: bash sync_code.sh\n"
        "      - name: Commit 回 repo\n"
        "        run: bash push_data.sh \"crypto(daily)\"\n")
    _good_yml = (
        "jobs:\n  run:\n    steps:\n"
        "      - name: 自測（零相依，不連網）\n"
        "        run: python selftest_crypto.py\n"
        "      - name: 把程式同步到 main（趁 checkout 還新）\n"
        "        run: bash sync_code.sh\n"
        "      - name: 取 main 現有的虛擬貨幣資料\n"
        "        run: |\n          git fetch origin main\n"
        "          git checkout origin/main -- data/crypto || true\n"
        "      - name: 執行\n"
        "        run: |\n          python crypto.py --mode daily\n"
        "      - name: Commit 回 repo\n"
        "        run: bash push_data.sh \"crypto(daily)\"\n")
    with tempfile.TemporaryDirectory() as _td:
        _bp = os.path.join(_td, "bad.yml")
        _gp = os.path.join(_td, "good.yml")
        io.open(_bp, "w", encoding="utf-8").write(_bad_yml)
        io.open(_gp, "w", encoding="utf-8").write(_good_yml)
        _vb = sync_order_violations(run_blocks(_bp))
        _vg = sync_order_violations(run_blocks(_gp))
        # ⛔ 先驗樣本**分得出來**：解不出步驟的話兩邊都會是 None／[]，
        #   ⚠ 而那跟「判準有效」長得一樣（突變沒套上去那一族）。
        ck("★ 反向驗的樣本真的解得出 5 個步驟（⛔ 解不出來的話下面兩條沒有意義）",
           len(run_blocks(_bp)) == 5 and len(run_blocks(_gp)) == 5,
           f"⛔ 壞的解出 {len(run_blocks(_bp))} 步｜好的解出 {len(run_blocks(_gp))} 步")
        ck("★ 反向驗：9d5f548db 那一版（同步排在「執行」之後）**判得出來**",
           bool(_vb) and any(n == "執行" for _k, n, _s in _vb),
           f"⛔ 判出 {_vb}　⇒ 這條斷言抓不到它真的發生過的那一次")
        ck("★ 而 73073399b 之後那一版是**乾淨的**"
           "（⛔ 少了這一半，「看到什麼都說紅」也會通過上面那條）",
           _vg == [], f"⛔ 判出 {_vg}")


    # ══════════════════════════════════════════════════════════════
    # ⭐⭐ 只讀對帳不可以跟抓取同區塊（病根與判準寫在 `coupled_audit_blocks()` 上面）
    # ══════════════════════════════════════════════════════════════
    _audit_hosts = []
    for f in files:
        short = os.path.basename(f)
        _blocks = run_blocks(f)
        if not any(READONLY_AUDIT in b for _n, b in _blocks):
            continue
        _audit_hosts.append(short)
        _bad = coupled_audit_blocks(_blocks)
        ck(f"⭐⭐ {short}｜`{READONLY_AUDIT}` **沒有**跟會連外抓取的指令同一個 `run:` 區塊",
           not _bad,
           "⛔ 綁在一起了："
           + "；".join(f"「{n}」裡的 `{c}`" for n, c in _bad)
           + "　⇒ 那一行 rc≠0 就會把對帳連坐掉，⚠ 而 step 照樣 success")
    # ⭐ 母體自己要是一道斷言（第七點第九個）：掃到 0 支跟「全部通過」長得一樣。
    ck(f"★ 真的有 workflow 在跑 `{READONLY_AUDIT}`（{_audit_hosts}）",
       bool(_audit_hosts), "⛔ 一支都沒掃到 ⇒ 上面那一條等於沒跑")

    # ★★ 反向驗：⛔ 一條永遠不會紅的斷言跟一條有效的斷言長得一樣。
    _coupled_yml = (
        "jobs:\n  run:\n    steps:\n"
        "      - name: 官方判準（綁在一起的壞版本）\n"
        "        run: |\n"
        "          python otc_reduce_history.py --no-scan\n"
        "          python otc_adj_compare.py\n")
    _split_yml = (
        "jobs:\n  run:\n    steps:\n"
        "      - name: 官方判準\n"
        "        run: |\n          python otc_reduce_history.py --no-scan\n"
        "      - name: 只讀對帳\n"
        "        run: |\n"
        "          RC=0\n          python otc_adj_compare.py || RC=$?\n          exit $RC\n")
    _scanonly_yml = (
        "jobs:\n  run:\n    steps:\n"
        "      - name: 掃描那一半（⛔ 不連外）\n"
        "        run: |\n"
        "          python otc_exright_history.py --scan-only\n"
        "          python otc_adj_compare.py\n")
    with tempfile.TemporaryDirectory() as _td:
        def _w(nm, txt):
            p = os.path.join(_td, nm)
            io.open(p, "w", encoding="utf-8").write(txt)
            return run_blocks(p)
        _b1, _b2, _b3 = (_w("a.yml", _coupled_yml), _w("b.yml", _split_yml),
                         _w("c.yml", _scanonly_yml))
        ck("★ 反向驗的樣本解得出步驟（⛔ 解不出來的話下面三條沒有意義）",
           (len(_b1), len(_b2), len(_b3)) == (1, 2, 1),
           f"⛔ 解出 {len(_b1)}／{len(_b2)}／{len(_b3)} 步")
        ck("★ 反向驗：抓取與對帳**綁在同一個區塊** ⇒ 判得出來",
           bool(coupled_audit_blocks(_b1)), "⛔ 沒判出來 ⇒ 這條斷言是假的")
        ck("★ 而拆成兩步之後是**乾淨的**（⛔ 少了這一半，「看到什麼都說紅」也會通過上面那條）",
           coupled_audit_blocks(_b2) == [], "⛔ 誤報")
        ck("★ ⭐ 而 `--scan-only`（⛔ 不連外）跟對帳同區塊**不算違規**"
           "（⚠ 判準是會不會連外，不是檔名）",
           coupled_audit_blocks(_b3) == [], "⛔ 把不連外的也判成違規了")
        # ⛔⛔ 下面兩條是第一版**真的誤報過**的兩種（`feeds.yml` 當場打臉）
        _guarded = _w("d.yml", (
            "jobs:\n  run:\n    steps:\n"
            "      - name: 每一行都有守護\n"
            "        run: |\n          RC=0\n"
            "          python otc_reduce_history.py || RC=1\n"
            "          python otc_adj_compare.py || RC=1\n          exit $RC\n"))
        ck("★ ⭐⭐ 每一行都帶 `|| RC=` 的區塊**不算違規**"
           "（⚠ 有守護就不會連坐，⛔ 判它違規等於叫人改掉已經對的東西）",
           coupled_audit_blocks(_guarded) == [], "⛔ 誤報（第一版就是這樣）")
        _selftest_only = _w("e.yml", (
            "jobs:\n  run:\n    steps:\n"
            "      - name: 只有自測\n"
            "        run: |\n"
            "          python selftest_otc_reduce_history.py\n"
            "          python otc_adj_compare.py\n"))
        ck("★ ⭐ `selftest_otc_reduce_history.py` **不是**抓取"
           "（⛔ 子字串比會把它算進去——第一版就是）",
           coupled_audit_blocks(_selftest_only) == [], "⛔ 子字串誤報")

    # ══════════════════════════════════════════════════════════════
    # ⭐⭐ 當日抓取不可以連坐掉回補（病根寫在 `backfill_coupled_blocks()` 上面）
    # ══════════════════════════════════════════════════════════════
    _n_two_stage = 0
    for f in files:
        short = os.path.basename(f)
        # ⛔ 只看排程檔：手動檔的第一發是刻意的長工前實測閘門（見函式 docstring）
        if not re.search(r"^ +schedule:", io.open(f, encoding="utf-8").read(),
                         re.M):
            continue
        _blocks = run_blocks(f)
        _n_two_stage += sum(
            1 for _n, _b in _blocks
            if len([l for l in _logical_lines(_b) if FEED_RUN in l]) >= 2)
        _bad = backfill_coupled_blocks(_blocks)
        ck(f"⭐⭐ {short}｜兩段式抓取的區塊裡，**前面每一發 `feeds.py --run` 都有 `|| RC=`**",
           not _bad,
           "⛔ 沒守門："
           + "；".join(f"「{n}」裡的 `{c[:70]}`" for n, c in _bad)
           + "　⇒ 那一發 rc≠0 就會把**同一區塊的回補**連坐掉，"
             "⚠ 而回補存在的理由就是補它留下的洞")
        _sw = backfill_swallowed_blocks(_blocks)
        ck(f"⭐ {short}｜有 `|| RC=` 的區塊都收尾在 `exit $RC`（⛔ 否則等於把失敗吞掉）",
           not _sw, f"⛔ 有守門卻沒有 exit $RC：{_sw}")
    # ⭐ 母體自己要是一道斷言（第七點第九個）：掃到 0 個跟「全部通過」長得一樣。
    ck(f"★ 真的掃到兩段式抓取的區塊（{_n_two_stage} 個）",
       _n_two_stage >= 10, f"⛔ 只掃到 {_n_two_stage} 個 ⇒ 上面兩條等於沒跑")

    # ★★ 反向驗：⛔ 一條永遠不會紅的斷言跟一條有效的斷言長得一樣。
    _bf_bad = 'jobs:\n  run:\n    steps:\n      - name: 兩段式（沒守門的壞版本）\n        run: |\n          python feeds.py --run --feed margin --start "$DAY"\n          python feeds.py --run --feed margin --start 2015-01-01 --limit 20\n'
    _bf_ok = 'jobs:\n  run:\n    steps:\n      - name: 兩段式（守好的）\n        run: |\n          RC=0\n          python feeds.py --run --feed margin --start "$DAY" || RC=1\n          python feeds.py --run --feed margin --start 2015-01-01 --limit 20 || RC=1\n          exit $RC\n'
    _bf_cont = 'jobs:\n  run:\n    steps:\n      - name: 守門寫在續行的最後一行\n        run: |\n          RC=0\n          python feeds.py --run --feed margin --start "$DAY" \\\n                          --end "$DAY" || RC=1\n          python feeds.py --run --feed margin --limit 20 || RC=1\n          exit $RC\n'
    _bf_one = 'jobs:\n  run:\n    steps:\n      - name: 只有一發（⛔ 不算兩段式）\n        run: |\n          python feeds.py --run --feed margin --start "$DAY"\n'
    with tempfile.TemporaryDirectory() as _td:
        def _wbf(nm, txt):
            p = os.path.join(_td, nm)
            io.open(p, "w", encoding="utf-8").write(txt)
            return run_blocks(p)
        _q1, _q2 = _wbf("p.yml", _bf_bad), _wbf("q.yml", _bf_ok)
        _q3, _q4 = _wbf("r.yml", _bf_cont), _wbf("s.yml", _bf_one)
        ck("★ 反向驗的樣本解得出步驟（⛔ 解不出來的話下面幾條沒有意義）",
           (len(_q1), len(_q2), len(_q3), len(_q4)) == (1, 1, 1, 1),
           f"⛔ 解出 {len(_q1)}／{len(_q2)}／{len(_q3)}／{len(_q4)} 步")
        ck("★ 反向驗：兩段式而前一發**沒守門** ⇒ 判得出來",
           bool(backfill_coupled_blocks(_q1)), "⛔ 沒判出來 ⇒ 這條斷言是假的")
        ck("★ 而守好的版本是**乾淨的**"
           "（⛔ 少了這一半，「看到什麼都說紅」也會通過上面那條）",
           backfill_coupled_blocks(_q2) == [], "⛔ 誤報")
        ck("★ ⭐ 守門寫在續行的**最後一行**也算數"
           "（⚠ 逐行看會誤報，而本 repo 的寫法正是續行）",
           backfill_coupled_blocks(_q3) == [], "⛔ 續行誤報")
        ck("★ 只有一發的區塊**不算違規**（⛔ 它後面沒有回補可以賠）",
           backfill_coupled_blocks(_q4) == [], "⛔ 誤報")
        _last_bare = _wbf("w.yml", _bf_ok.replace(
            "--start 2015-01-01 --limit 20 || RC=1", "--start 2015-01-01 --limit 20"))
        ck("★ ⭐ **最後一發**（回補）沒守門也要判得出來"
           "（⚠ 突變②量到：不守它，`exit $RC` 就讀不到它的失敗 ⇒ 被吞掉）",
           bool(backfill_coupled_blocks(_last_bare)), "⛔ 沒判出來")
        ck("★ ⭐ 有守門卻沒有 `exit $RC` ⇒ 判得出來（吞掉失敗）",
           backfill_swallowed_blocks(
               _wbf("t.yml", _bf_ok.replace("          exit $RC\n", ""))) != [],
           "⛔ 沒判出來")
        ck("★ 而有 `exit $RC` 的是乾淨的",
           backfill_swallowed_blocks(_q2) == [], "⛔ 誤報")
        # ⛔⛔ 下面這條是第一版**真的誤報過**的那一種（feeds.yml 當場打臉）
        _exit1 = _wbf("u.yml", _bf_ok.replace(
            "          exit $RC\n",
            '          [ "$RC" = 0 ] || { echo "⛔ 有批次失敗" >&2; exit 1; }\n'))
        ck("★ ⭐ 收在 `[ \"$RC\" = 0 ] || { …; exit 1; }` 的**也算沒吞掉**"
           "（⚠ 第一版只認 `exit $RC` ⇒ 誤報了兩個寫對的區塊）",
           backfill_swallowed_blocks(_exit1) == [], "⛔ 誤報")
        _only_note = _wbf("v.yml", _bf_ok.replace(
            "          exit $RC\n", "          # exit 1（只是註解）\n"))
        ck("★ 而**只有註解**寫著 exit 1 ⇒ 仍然判它吞掉（⛔ 比程式不比註解）",
           backfill_swallowed_blocks(_only_note) != [], "⛔ 被註解騙過去了")

    # ⭐ 2026-12-26：用 `github.event.schedule` 挑班次的條件，字串要跟檔頭的 cron 一字不差
    #   （10-02 改了 cron 沒改條件 ⇒ 傍晚那趟的「轉置」近三個月一次都沒跳過，也沒有人看得出來）
    def _dead_schedules(txt):
        crons = set(re.findall(r'^\s*-\s*cron:\s*["\']([^"\']+)["\']', txt, re.M))
        body = "\n".join(x for x in txt.split("\n") if not x.lstrip().startswith("#"))
        used = re.findall(r'github\.event\.schedule\s*(?:\}\}["\']?)?\s*[!=]=?\s*["\']([^"\']+)["\']', body)
        return used, sorted(set(used) - crons)
    _n_used, _dead = 0, []
    for _p in files:
        _u, _d = _dead_schedules(io.open(_p, encoding="utf-8").read())
        _n_used += len(_u)
        _dead += ["%s：%s" % (os.path.basename(_p), x) for x in _d]
    ck("⭐⭐ 用 `github.event.schedule` 挑班次的字串都在該檔的 cron 裡", not _dead, str(_dead))
    ck("★ 而這一條真的掃到了", _n_used > 0, "0 個")
    ck("★ 反向驗：字串對不上 ⇒ 判得出來", _dead_schedules(
        'on:\n  schedule:\n    - cron: "1 2 * * *"\nrun: |\n  if [ "${{ github.event.schedule }}" = "0 11 * * 1-5" ]; then\n')[1] == ["0 11 * * 1-5"])

    print(f"\n[selftest] 檢查了 {len(files)} 支 workflow、{n_run} 個 run 區塊"
          f"｜通過 {OK}｜失敗 {FAIL}")
    return 1 if FAIL else 0


if __name__ == "__main__":
    # ⭐ `--tests-for X.py` 只是把 `covering_tests()` 印出來給 `.githooks/pre-commit` 用。
    #   ⛔ 它**不是**一個測試模式：不跑任何斷言、rc 一律 0。
    #   ⚠ 而多餘的參數要**大聲拒絕**（四點二⑦：靜靜忽略正是那種 bug 藏那麼久的原因）。
    if len(sys.argv) > 1:
        if sys.argv[1] != "--tests-for" or len(sys.argv) != 3:
            sys.stderr.write("用法：selftest_workflows.py [--tests-for <檔名.py>]\n")
            sys.exit(2)
        print("\n".join(covering_tests(sys.argv[2])))
        sys.exit(0)
    sys.exit(main())
