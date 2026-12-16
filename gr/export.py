"""engine_gr çıktısını sitenin okuduğu gr/outlook.json'a yazar. Çalıştır: python3 gr/export.py"""
import json, os, statistics as st, datetime as dt
import engine_gr as E

R = lambda x, n=1: round(x, n)
t = E.LAST; fc, inf = E.RES[t]
ev = E.evaluate()

# Karne: her hedef ay için 1/3/6/12 ay önce ne dedik
score = []
for j in range(E.idx(2018, 1), E.LAST + 1):
    row = {"m": E.key(j), "act": R(E.USD[j])}
    for h in (1, 3, 6, 12):
        s = j - h
        if s in E.RES:
            v = E.RES[s][0][j]; row[f"h{h}"] = [R(v["lo"]), R(v["base"]), R(v["hi"])]
    score.append(row)

fwd = [{"m": E.key(j), "lo": R(v["lo"]), "base": R(v["base"]), "hi": R(v["hi"])} for j, v in fc.items()]
y27 = [v["base"] for j, v in fc.items() if E.ym(j)[0] == 2027]
import calendar
def hrs(j): y, m = E.ym(j); return calendar.monthrange(y, m)[1] * 24
def blk(name, js):
    H = sum(hrs(j) for j in js); hmax = max(j - t for j in js)
    a = lambda k: R(sum(fc[j][k] * hrs(j) for j in js) / H)
    return {"name": name, "hours": H, "lo": a("lo"), "base": a("base"), "hi": a("hi"), "max_h": hmax, "tested": hmax <= 24}
blocks = [blk(f"Q{q}-27", [E.idx(2027, m) for m in range(3 * q - 2, 3 * q + 1)]) for q in (1, 2, 3, 4)]
blocks += [blk(f"Cal-{str(y)[2:]}", [E.idx(y, m) for m in range(1, 13)]) for y in (2027, 2028, 2029, 2030)]

out = {
    "market": "Greece", "zone": "GR", "unit": "€/MWh",
    "generated": dt.date.today().isoformat(),
    "origin": E.key(t), "origin_label": "Forecast made with data to end of " + E.key(t),
    "mtd": {"m": E.PRICE_MTD[0], "price": E.PRICE_MTD[1], "note": "Month to date, incomplete; not used by the engine"},
    "hist": [{"m": E.key(i), "price": R(E.USD[i]), "G": R(E.GU[i]), "k": R(E.USD[i] / E.GU[i], 2), "gas_carry": E.GAS_CARRY[i]} for i in range(len(E.KEYS))],
    "score": score,
    "metrics": [{"h": l, "n": v["n"], "mae": R(v["mae"]), "bias": R(v["bias"]), "mape": R(100 * v["mape"]),
                 "cov": R(100 * v["cov"]), "dir": R(100 * v["dir"]), "naive_last": R(v["nv_last"]),
                 "naive_best": R(min(v["nv_last"], v["nv_yoy"], v["nv_avg12"]))} for l, v in ev.items()],
    "forward": fwd, "blocks": blocks,
    "avg2027": R(st.mean(y27)),
    "drivers": {"G": R(inf["G"]), "Gbar": R(inf["Gbar"]), "k12": R(inf["k12"], 2), "kLR": R(inf["kLR"], 2),
                "sigma": R(100 * inf["sigma"]), "w": E.WSEL[t], "kband": R(inf["kband"], 2)},
    "sources": [
        {"name": "Ember, European wholesale electricity prices (monthly, Greece)", "url": "https://ember-energy.org/data/european-wholesale-electricity-price-data/"},
        {"name": "IMF via FRED, Global price of natural gas, EU (PNGASEUUSDM)", "url": "https://fred.stlouisfed.org/series/PNGASEUUSDM"},
        {"name": "FRED, US dollar to euro exchange rate (EXUSEU)", "url": "https://fred.stlouisfed.org/series/EXUSEU"}],
}
p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "outlook.json")
json.dump(out, open(p, "w"), ensure_ascii=False, separators=(",", ":"))
print(p, os.path.getsize(p), "bytes; 2027 avg", out["avg2027"], "€/MWh")
