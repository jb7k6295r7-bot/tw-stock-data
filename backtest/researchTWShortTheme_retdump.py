"""產生 _retchk 要比對的檔（主程式的逐筆 120 日報酬與兩臂種子 0、1 的組合結果）。用法：<快照夾> <signals_no_returns.csv> <主程式輸出夾>"""
import sys, os
f = os.path.expanduser("~/tw-p17/backtest/researchTWShortTheme.py"); __file__ = f; exec(open(f, encoding="utf-8").read().split('if __name__ == "__main__":')[0])
ev = mk(E); FW = {}; ts = sorted({t for t, _ in ev}); FW = {t: fwdret(t, 120) for t in ts}; dic = lambda M: {t: [int(j) for j in np.flatnonzero(M[t])] for t in range(w0, w1) if M[t].any()}
sd = np.array([[met(pf(a, s, O, k)[0]) for k in (0, 1)] for a, s in (("改", dic(E)), ("原", dic(O)))])
np.savez(OUTR + "/_chk.npz", d=[cal[t] for t, _ in ev], s=[ids[j] for _, j in ev], x=[FW[t][j] for t, j in ev], seed=sd)
