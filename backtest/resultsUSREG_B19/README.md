# USREG-B19 美股題材買法三選一（登錄 sha 0ca8f35f1d99c535，裁定 seq554）——件數表與報酬（seq555 核）
- 資料：us-stock-data 4cece126b1（季營收）、0518d98a34（8-K Item 2.02，sha fb4ca4bed3737b53）；世界檔 0b381d96e8 截到 2026-11-30
- 程式 researchUSREG_b19_freq.py（讀法寫在檔頭）；只放彙總，個股資料不進公開庫
- 獨立核對 _chk、_chk3：①②抽 60 檔、③全部重算，全同，見 check.txt
- 銀行保險照登錄用 SIC（資料庫 sic.csv，sha c45c7586410eae10，現在值）；B19_freq_GICS版.json 是換之前的件數，只供看差額
- 報酬：researchUSREG_b19.py（讀法寫在檔頭）→ B19_jia.csv、B19_yi.csv、B19_b.csv、B19_rep.json；獨立核對 _retchk：18,398 筆超額、分群區間、組合 9 條路徑全同
- 判定：甲1 反而較差、甲2 看不出、甲3 有；組合三個都不合格 ⇒「訊號有、但照這樣買沒有贏大盤」（暫定）

## 外部審查後補充（2026-12-25）
- ⚠ 甲3「有」是剛好過線：抱 60 日、相鄰月共用持有窗；Newey-West 落後 2～5 個月的 95% CI 約 −0.1～+1.7 點，含 0；一次判三格的校正（z 約 2.39）也沒過（z 2.34）。甲1「反而較差」修正後仍成立（−1.8～−0.3）（researchUSREG_b19_overlap.py）。判語等裁定
- 描述 e（只留科技、工業、通訊）：①組合年化也有 17.6%、③ 17.7%，好看來自產業，⛔ 不可引用成「③ 在題材產業有效」
- B19_jia.csv 分段與描述列、B19_yi.csv 描述臂也有「判」欄，⛔ 只是描述
- 重跑：`python backtest/researchUSREG_b19.py <us commit> <世界檔夾> <輸出夾> <item202.csv> <sic.csv>`；核對 `_chk`、`_chk3`、`_retchk`（參數見檔頭）。美股價格在私有庫
