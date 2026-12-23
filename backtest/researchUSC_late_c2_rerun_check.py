"""C2 更正重跑的獨立核對：呼叫既有 researchUSC_late_check 的 X4～X6（另寫的逐筆重算），只把資料夾換成更正版。"""
import json, os, sys
sys.path.insert(0, os.path.expanduser("~/tw-p17")); from backtest import researchUSC_late_check as C
C.ROOT, C.OUT, C.WORK = [os.path.expanduser(x) for x in sys.argv[1:4]]
from backtest import researchUSC_late_c2 as K
K.INS = C.ROOT + "/insider"; C.x4_6(None); print(json.dumps(C.RES, ensure_ascii=False, default=float))
