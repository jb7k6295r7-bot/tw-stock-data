# seq542-A 重大訊息事件研究：回測線獨立重算
- 登錄 PREREG_EVENT.md（sha256 前 16 碼 64522ff62d69a9d0）；事件 events_final.json（產業線交付，md5 7719bc74…）；資料庫 commit f26c9d864。
- 程式 backtest/recompute_event542.py（sha256 前 16 碼 c5ed7c1de6811b09）：照登錄＋裁定核的三處執行細節自寫，未讀產業線 run_event.py／analyze_event.py。
- compare.txt：每類「產業線／回測線」並列。recompute.json：本線全部數字。
- 類 17 Bonferroni（0.05÷17，同一按月重抽，只換區間寬度）：2,000 次 [−41.8%, +4.9%]；20,000 次 [−43.1%, +5.2%]。描述。
