# -*- coding: utf-8 -*-
"""USREG-C2 更正重跑（裁定 seq552 §一，N＋0）：⛔ 原程式 researchUSC_late_c2 一行不改，只換申報檔（更正版 us-stock-data 3d1cad8705）。
價格快取（~/us_work/a3，881c86a）、基準（881c86a 快照）不變。用法：python <本檔> <申報檔根目錄（含 .commit）> <輸出夾> <工作夾> [原程式參數…]；環境變數 US_DATA_ROOT＝881c86a 快照。
錨點：用舊申報檔 b33bde6814 跑同一支，要和 resultsUSC/late/C2_summary.json 全同。"""
import os, sys
ROOT, OUT, WORK = [os.path.abspath(x) for x in sys.argv[1:4]]; os.environ["US_DATA_ROOT_CLATE"] = ROOT; sys.path.insert(0, os.path.expanduser("~/tw-p17"))
from backtest import researchUSC_late as L
L.DATA_COMMIT = L.data_commit(); L.OUT = OUT; L.WORK = WORK
from backtest import researchUSC_late_c2 as M
M.WORK = WORK; assert M.INS == os.path.join(ROOT, "data", "insider"); sys.argv = [sys.argv[0]] + sys.argv[4:]
if __name__ == "__main__": M.main()
