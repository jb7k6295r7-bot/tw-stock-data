# USREG-B15（sha 8aff61963dbd90e0）、B17（sha 2d9c7878589880f7）頻率表；C2 申報時刻更正的影響（⛔ 都不含訊號後報酬）
- B17：us-stock-data c7f2b7236a（data/item1a）；B15：3d1cad8705（data/fundamentals）；世界檔 0b381d96e8 截到 2026-11-30
- 獨立核對 researchUSREG_b15b17_freq_check.py：B17 抽 80 對餘弦、4 個月分組，B15 抽 4 個月，全部相符
- C2：researchUSC_late_c2_shift.py，用原事件函式比 b33bde6814（舊時刻）對 3d1cad8705（更正），只數事件

## 報酬（seq552 核可）
- B15：researchUSREG_b15.py → B15_jia／B15_yi／B15_monthly_ret／B15_yearly_ret；B17：researchUSREG_b17.py → B17_jia／B17_yi／…
- 獨立核對 researchUSREG_b15b17_check.py（另寫股數帳本）：月差、逐日淨值全同，見 check.txt
- B15 的 CAA 10 個檔月不排（分割表未補）。世界檔從 2015-11 開始，B17 的 2010～2015 描述段沒有個股價格，做不到
- C2 更正重跑在 resultsUSC/late_c2fix（只換申報檔 3d1cad8705；原程式未改）
