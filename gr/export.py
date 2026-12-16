"""engine_gr çıktısını sitenin okuduğu gr/outlook.json'a ve dondurulmuş çalıştırma dosyasına yazar.
Çalıştır: python3 gr/export.py   (veri: gr/data.json varsa o, yoksa gr/data.py)"""
import json, os, math, calendar, statistics as st, datetime as dt
import engine_gr as E

HERE = os.path.dirname(os.path.abspath(__file__))
R = lambda x, n=1: None if x is None else round(x, n)
Z50, Z80 = 0.6745, 1.2816
RK, RG = 0.92, 0.95
t = E.LAST; fc, inf = E.RES[t]
ev = E.evaluate()
def hrs(j): y, m = E.ym(j); return calendar.monthrange(y, m)[1] * 24

# ---------- karne: her hedef ay için 1/3/6/12 ay önce ne dedik ----------
score = []
for j in range(E.idx(2018, 1), E.LAST + 1):
    row = {"m": E.key(j), "act": R(E.USD[j])}
    for h in (1, 3, 6, 12):
        s = j - h
        if s in E.RES:
            v = E.RES[s][0][j]; row[f"h{h}"] = [R(v["lo"]), R(v["base"]), R(v["hi"])]
    score.append(row)

# ---------- hata ayrıştırma: gaz sürprizi mi, oran (k) sürprizi mi? ----------
CRISIS = (E.idx(2021, 7), E.idx(2023, 3))
rows = []
for s in E.ORIG:
    f, info = E.RES[s]
    for j, v in f.items():
        if j > E.LAST: continue
        h = j - s
        Gh = info["G"] * RG ** h + info["Gbar"] * (1 - RG ** h)
        kh = info["k12"] * RK ** h + info["kLR"] * (1 - RK ** h)
        e = math.log(E.USD[j] / v["base"])
        eG = math.log(E.GU[j] / Gh)
        eK = math.log((E.USD[j] / E.GU[j]) / kh)
        lo80 = v["base"] * math.exp(-Z80 * v["sig_h"] * info["kband"]); hi80 = v["base"] * math.exp(Z80 * v["sig_h"] * info["kband"])
        rows.append(dict(s=s, j=j, h=h, e=e, eG=eG, eK=eK, ae=abs(E.USD[j] - v["base"]), crisis=CRISIS[0] <= j <= CRISIS[1],
                         in80=lo80 <= E.USD[j] <= hi80, nv=abs(E.USD[s] - E.USD[j])))

def r2(xs, ys):
    if len(xs) < 3 or st.pvariance(xs) == 0 or st.pvariance(ys) == 0: return 0.0
    mx, my = st.mean(xs), st.mean(ys)
    c = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    return c * c / (sum((x - mx) ** 2 for x in xs) * sum((y - my) ** 2 for y in ys))

attr = []
for a, b, l in E.BUCK:
    rr = [x for x in rows if a <= x["h"] <= b]
    if not rr: continue
    e = [x["e"] for x in rr]
    attr.append({"h": l, "n": len(rr),
                 "gas_r2": R(100 * r2([x["eG"] for x in rr], e)),
                 "ratio_r2": R(100 * r2([x["eK"] for x in rr], e)),
                 "gas_sd": R(100 * st.pstdev([x["eG"] for x in rr])),
                 "ratio_sd": R(100 * st.pstdev([x["eK"] for x in rr])),
                 "cov80": R(100 * st.mean(1 if x["in80"] else 0 for x in rr))})

def per(sel, lab):
    rr = [x for x in rows if sel(x) and x["h"] <= 12]
    return {"period": lab, "n": len(rr), "mae": R(st.mean(x["ae"] for x in rr)), "naive": R(st.mean(x["nv"] for x in rr)),
            "skill": R(100 * (1 - st.mean(x["ae"] for x in rr) / st.mean(x["nv"] for x in rr)))}
periods = [per(lambda x: x["crisis"], "Gas crisis, Jul-21 to Mar-23"),
           per(lambda x: not x["crisis"] and x["j"] < CRISIS[0], "Before the crisis, 2018 to Jun-21"),
           per(lambda x: x["j"] > CRISIS[1], "After the crisis, Apr-23 to Nov-26")]

worst = sorted([x for x in rows if x["h"] == 3], key=lambda x: -x["ae"])[:10]
worst = [{"made": E.key(x["s"]), "target": E.key(x["j"]), "fc": R(E.RES[x["s"]][0][x["j"]]["base"]), "act": R(E.USD[x["j"]]),
          "gas_pct": R(100 * (math.exp(x["eG"]) - 1)), "ratio_pct": R(100 * (math.exp(x["eK"]) - 1)),
          "cause": "gas" if abs(x["eG"]) >= abs(x["eK"]) else "ratio"} for x in worst]

# gaz yolu doğru bilinseydi (ör. masanın TTF vadeli eğrisi doğru çıksaydı) hata ne olurdu? — üst sınır testi
pg = {}
for s_ in E.ORIG:
    f, info = E.RES[s_]
    for j, v in f.items():
        if j > E.LAST: continue
        h = j - s_; w = E.WSEL[s_] ** h; m = E.ym(j)[1]
        kh = info["k12"] * RK ** h + info["kLR"] * (1 - RK ** h)
        b = info["shape"][m] * (w * info["Dt"] + (1 - w) * kh * E.GU[j])
        pg.setdefault(E.bucket(h), []).append(abs(b - E.USD[j]))
for a in attr: a["mae_perfect_gas"] = R(st.mean(pg[a["h"]]))

metrics = [{"h": l, "n": v["n"], "mae": R(v["mae"]), "bias": R(v["bias"]), "mape": R(100 * v["mape"]),
            "cov": R(100 * v["cov"]), "dir": R(100 * v["dir"]), "naive_last": R(v["nv_last"]),
            "skill": R(100 * (1 - v["mae"] / v["nv_last"]))} for l, v in ev.items()]
for m, a in zip(metrics, attr + [None]):
    if a: m["cov80"] = a["cov80"]

# ---------- canlı çalıştırma: motor durumu (sayfa bundan parametrik yeniden hesaplar) ----------
fwd = [{"m": E.key(j), "h": j - t, "hours": hrs(j), "lo": R(v["lo"]), "base": R(v["base"]), "hi": R(v["hi"])} for j, v in fc.items()]
state = {"origin": E.key(t), "first": E.key(t + 1), "n": len(fc), "shape": [R(inf["shape"][m], 4) for m in range(1, 13)],
         "Dt": R(inf.get("Dt", E.USD[t] / inf["shape"][E.ym(t)[1]]), 3), "k12": R(inf["k12"], 4), "kLR": R(inf["kLR"], 4),
         "G": R(inf["G"], 3), "Gbar": R(inf["Gbar"], 3), "eff": E.EFF, "sigma": R(inf["sigma"], 4), "kband": R(inf["kband"], 4),
         "w": E.WSEL[t], "rk": RK, "rg": RG, "last": R(E.USD[t]), "gas_carry": E.GAS_CARRY[t]}

run_id = E.key(t)
out = {
    "market": "Greece", "zone": "GR", "unit": "€/MWh", "engine": "gr-v1 (TR engine18 fuel mode; symmetric band; base = point forecast)",
    "generated": dt.date.today().isoformat(), "run": run_id,
    "mtd": {"m": E.PRICE_MTD[0], "price": E.PRICE_MTD[1]},
    "hist": [{"m": E.key(i), "price": R(E.USD[i]), "G": R(E.GU[i]), "k": R(E.USD[i] / E.GU[i], 2)} for i in range(len(E.KEYS))],
    "score": score, "metrics": metrics, "attr": attr, "periods": periods, "worst": worst,
    "forward": fwd, "state": state,
    "sources": [
        {"name": "Ember, European wholesale electricity prices (monthly, Greece)", "url": "https://ember-energy.org/data/european-wholesale-electricity-price-data/"},
        {"name": "IMF via FRED, Global price of natural gas, EU (PNGASEUUSDM)", "url": "https://fred.stlouisfed.org/series/PNGASEUUSDM"},
        {"name": "FRED, US dollar to euro exchange rate (EXUSEU)", "url": "https://fred.stlouisfed.org/series/EXUSEU"}],
}
json.dump(out, open(os.path.join(HERE, "outlook.json"), "w"), ensure_ascii=False, separators=(",", ":"))

# dondurulmuş çalıştırma: bir kez yazılır, sonra değişmez (Live sekmesi bunları gerçekleşenle karşılaştırır)
rd = os.path.join(HERE, "runs"); os.makedirs(rd, exist_ok=True)
rp = os.path.join(rd, run_id + ".json")
if not os.path.exists(rp):
    json.dump({"run": run_id, "published": out["generated"], "engine": out["engine"], "forward": fwd, "state": state},
              open(rp, "w"), ensure_ascii=False, separators=(",", ":"))
idx = sorted(f[:-5] for f in os.listdir(rd) if f.endswith(".json") and f != "index.json")
json.dump({"runs": idx}, open(os.path.join(rd, "index.json"), "w"))
print("ok", run_id, "runs:", idx)
for a in attr: print(a)
for p in periods: print(p)
for w in worst[:5]: print(w)
