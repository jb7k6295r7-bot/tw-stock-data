# USREG-B15（sha 8aff61963dbd90e0）、B17（sha 2d9c7878589880f7）頻率表；C2 申報時刻更正的影響（⛔ 都不含訊號後報酬）
- B17：us-stock-data c7f2b7236a（data/item1a）；B15：3d1cad8705（data/fundamentals）；世界檔 0b381d96e8 截到 2026-11-30
- 獨立核對 researchUSREG_b15b17_freq_check.py：B17 抽 80 對餘弦、4 個月分組，B15 抽 4 個月，全部相符
- C2：researchUSC_late_c2_shift.py，用原事件函式比 b33bde6814（舊時刻）對 3d1cad8705（更正），只數事件
