# -*- coding: utf-8 -*-
"""USREG-B17（sha 2d9c7878589880f7）文字相似度：同一 chain 相鄰兩份年報 Item 1A 的詞頻餘弦、Jaccard。⛔ 不碰任何價格。
處理：轉小寫，非 a～z 一律當空白（去標點與數字），不去停用詞。用法：python <本檔> <commit> <輸出 csv> [procs]"""
import gzip, hashlib, io, json, math, os, re, subprocess, sys
from collections import Counter
from multiprocessing import Pool
import pandas as pd
C, OUT = sys.argv[1:3]; NP = int(sys.argv[3]) if len(sys.argv) > 3 else 2; G = ["git", "-C", os.path.expanduser("~/us-stock-data"), "show"]
raw = lambda p: subprocess.run(G + [f"{C}:data/item1a/{p}"], capture_output=True, check=True).stdout
RX = re.compile(r"[^a-z]+")
def load(f):
    b = raw(f); return hashlib.sha256(b).hexdigest(), {(d := json.loads(l))["accession"]: Counter(RX.sub(" ", d["text"].lower()).split()) for l in gzip.decompress(b).decode("utf-8").split("\n") if l.strip()}
def pair(a, b):
    na, nb = (math.sqrt(sum(v * v for v in x.values())) for x in (a, b)); dot = sum(v * b[k] for k, v in a.items() if k in b); i = len(a.keys() & b.keys()); return dot / na / nb, i / len(a.keys() | b.keys()), sum(a.values()), sum(b.values())
def work(j):                               # 一次只放兩個申報年的文字
    y, P = j; txt = {}
    for f in sorted({x[2] for x in P} | {x[3] for x in P}): txt[f] = load(f)[1]
    return [(a, b) + pair(txt[fa][a], txt[fb][b]) for a, b, fa, fb in P]
if __name__ == "__main__":
    ib = raw("index.csv"); assert hashlib.sha256(ib).hexdigest()[:16] == "5b8159bbe8d703c3"; mf = raw("_manifest.csv"); assert hashlib.sha256(mf).hexdigest()[:16] == "f3bad99564bc1cd4"
    X = pd.read_csv(io.BytesIO(ib), dtype=str); X["words"] = X.words.astype(float); m = pd.read_csv(io.BytesIO(mf), dtype=str).set_index("file").sha256
    for f in m.index[m.index.str.startswith("text/")]: assert hashlib.sha256(raw(f)).hexdigest() == m[f], f
    X = X.sort_values(["chain", "accepted_et", "period_end"]).reset_index(drop=True); X["prev"] = X.groupby("chain").accession.shift(); X["prev_ok"] = X.groupby("chain").ok.shift(); X["prev_at"] = X.groupby("chain").accepted_et.shift(); X["prev_end"] = X.groupby("chain").period_end.shift(); X["prev_file"] = X.groupby("chain").file.shift(); X["prev_form"] = X.groupby("chain").form.shift()
    Q = X[(X.ok == "1") & (X.prev_ok == "1")]; J = {}
    for a, b, fa, fb in zip(Q.accession, Q.prev, Q.file, Q.prev_file): J.setdefault(fa, []).append((a, b, fa, fb))
    with Pool(NP) as p: r = [z for L in p.imap_unordered(work, sorted(J.items()), chunksize=1) for z in L]
    r = pd.DataFrame(r, columns=["accession", "prev", "cos", "jac", "w1", "w0"]).drop_duplicates(["accession", "prev"]); X = X.merge(r, on=["accession", "prev"], how="left"); X.to_csv(OUT, index=False); print(len(X), "列；可比", int(X.cos.notna().sum()), "表單", X.form.value_counts().to_dict(), "失敗", X[X.ok != "1"].method.value_counts().to_dict()); print(X.cos.describe().round(4).to_dict())
