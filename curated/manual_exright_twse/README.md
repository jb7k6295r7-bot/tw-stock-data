# 手工補登除權息（上市）

⭐ 由 backfill.yml mode=curated 原樣複製到 `data/meta/manual_exright_twse/`；`adjust.py` 的 EVENT_DIRS 當成 exright 事件讀。
收錄條件：官方除權息計算結果表（TWT49U）沒有那一列，但漲跌停價格表當天的開盤競價基準低於前一日收盤。

2026-12-26 查過 910861 2019-06-12：開盤競價基準 8.14 ＝前一日收盤 8.14 ⇒ 當天沒有除息，不補。
