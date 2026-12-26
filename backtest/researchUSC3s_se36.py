# -*- coding: utf-8 -*-
"""USREG-C3s：36 個月年化超額報酬的標準誤（裁定 seq559 §四；只描述、N＋0；⛔ 不改動作表、不改判準）。
用法：python -m backtest.researchUSC3s_se36 <輸出夾>（要先跑過 researchUSC3s_desc，讀它存的權益）

讀法（2026-12-26 18:51 台北寫死並 commit，之後才算）：
 看過段 2017-01～2026-09 共 117 個月，C3s（原成本口徑）與 ^SP500TR 的月報酬成對抽（同一個月一起抽，保留相關）。
 環狀區塊拔靴：區塊 6 個月、每次接成 36 個月、10,000 次、rng＝default_rng([20261226, 559])。
 每次算「C3s 年化 − ^SP500TR 年化」（都是幾何、36÷12 年）；標準誤 ＝ 10,000 個差的標準差（ddof=1）。
 只報標準誤與它的 95% 寬度（第 2.5～97.5 百分位相減）；分布的中心來自看過段，⛔ 不報、不當預期。
"""
import json, os, sys
import numpy as np, pandas as pd


def months():
    z = np.load(os.path.expanduser("~/us_work/c/c3s/desc_eq.npz")); w = np.load(os.path.expanduser("~/us_work/a4/world_20261006_881c86a.npz")); cal = pd.DatetimeIndex(w["cal"])
    b = pd.read_csv(os.path.expanduser("~/usdata/0b381d96e8_to20261130/data/macro/yahoo_SP500TR.csv"), dtype={"date": str}).set_index("date")["adjclose"]; b.index = pd.to_datetime(b.index)
    d = pd.DataFrame({"s": z["e0"], "b": b.reindex(cal).ffill().to_numpy()}, index=cal).loc[:"2026-09-30"]
    m = d.groupby(d.index.strftime("%Y-%m")).last().pct_change().loc["2017-01":"2026-09"]; assert len(m) == 117 and np.allclose(m.s, z["me"], atol=1e-12); return m.to_numpy()


if __name__ == "__main__":
    M = months(); n = len(M); g = np.random.default_rng([20261226, 559]); st = g.integers(0, n, (10000, 6)); ix = ((st[:, :, None] + np.arange(6)) % n).reshape(10000, 36)
    a = np.prod(1 + M[ix], axis=1) ** (1 / 3) - 1; x = a[:, 0] - a[:, 1]
    J = {"件": "USREG-C3s 36 個月年化超額標準誤（seq559 §四，只描述）", "月數": n, "區塊": 6, "次數": 10000, "標準誤（點）": float(x.std(ddof=1) * 100), "95%寬度（點）": float((np.percentile(x, 97.5) - np.percentile(x, 2.5)) * 100)}
    os.makedirs(sys.argv[1], exist_ok=True); json.dump(J, open(sys.argv[1] + "/C3s_se36.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1); print(J)
    # 獨立寫法：逐次迴圈連乘
    y = []
    for r in range(10000):
        s = b = 1.0
        for k in range(6):
            for h in range(6): q = M[(int(st[r, k]) + h) % n]; s *= 1 + q[0]; b *= 1 + q[1]
        y.append(s ** (1 / 3) - b ** (1 / 3))
    mu = sum(y) / 10000; print("獨立重算差", abs((sum((v - mu) ** 2 for v in y) / 9999) ** .5 * 100 - J["標準誤（點）"]))
