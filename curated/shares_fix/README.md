# 發行股數更正表（官方源頭少一位或多一位）

⭐ 由 backfill.yml mode=curated 複製到 `data/meta/shares_fix/`。起因：2026-12-26 審查。
`data/universe/daily/` 的 `shares` 與 `data/meta/foreign_holding/` 的 `issued_shares` 照官方原樣存，⛔ 不改原檔；要算市值、周轉率、外資持股比率的人自己套這張表。

- 用法：代號相同、日期在 `start`～`end`、而且股數等於 `raw_shares` ⇒ 改用 `correct_shares`。`correct_shares` 空白＝知道錯、不知道對的是多少 ⇒ 當缺值。
- `foreign_pct`、`foreign_avail_pct` 是官方拿錯的股數算的，那幾個月也要用 `foreign_shares ÷ correct_shares` 重算；`foreign_shares` 本身沒錯。
- 判定：前後都在同一個量級、只有中間這段差約 10 倍；而且去掉或補上一位後與前後一致。同期沒有減資或變更面額。
- 0055、0057 是單日跳動、隔天回到原值 ⇒ 視為登打錯誤。
- ⚠ 其他 ETF 的股數會因申購贖回一天變好幾倍（例 00668 2018-01-16～07-24），分不出真假 ⇒ 不列。
- ⚠ 變更面額（10 元改 1 元，例 4763、6919、8422、7780）股數真的變 10 倍，⛔ 不在表上、不要改。
