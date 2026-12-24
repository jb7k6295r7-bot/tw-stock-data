# 台股短期題材股「先買半份、營收再補」對原買法（登錄 sha 498d08992b88b72d，裁定 seq554）——件數表與報酬（seq555 核）
- 資料：tw-stock-data fabf98b5f422；程式 researchTWShortTheme_freq.py（讀法寫在檔頭）
- 和產業線 11/10 的 4,930 筆對帳：4,930 筆全在；多 175 筆＝已下市公司的營收後來補進來 68 筆＋當時「同群不到 4 檔就不用」濾掉的 107 筆
- 獨立核對：_chk（事件，150 檔全同）、_simchk（持有過程，80 檔 629 段全同），見 check.txt
- freq.json 彙總、yearly.csv 逐年、events_*.csv.gz 訊號日與代號（沒有價格、沒有報酬）
- 報酬：researchTWShortTheme.py（讀法寫在檔頭）→ jia.csv（單筆）、yi.csv（組合）、f_add.csv、rep.json；獨立核對 _retchk：單筆抽 1,940 筆、組合 4 條路徑全同
- 判定：甲「較差」、乙「變差」。⚠ 沒有把「原因是硬話」這一關算進去；120 日不重疊窗只有 19.2 個、月平均一階自相關 0.39，甲的區間偏窄
