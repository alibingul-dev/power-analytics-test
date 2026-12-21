"""Yunanistan aylık üretim karışımı, talep ve net ithalat: Ember aylık elektrik verisi -> gr/mix.json (elle giriş yok).
Model eksiklerini (hidro, rüzgâr/güneş, ithalat, talep) değerlendirmek için. GitHub Actions'ta çalışır (gr-mix.yml)."""
import csv, io, json, os, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
URLS = ["https://storage.googleapis.com/emb-prod-bkt-publicdata/public-downloads/europe_monthly_full_release_long_format.csv",
        "https://storage.googleapis.com/emb-prod-bkt-publicdata/public-downloads/monthly_full_release_long_format.csv"]


def candidates():
    """Ember bucket listesinden aylık üretim dosyalarını bul (dosya adı değişirse kırılmasın)."""
    found = []
    try:
        api = "https://storage.googleapis.com/storage/v1/b/emb-prod-bkt-publicdata/o?prefix=public-downloads/&fields=items(name,size)&maxResults=1000"
        with urllib.request.urlopen(api, timeout=60) as r:
            items = json.load(r).get("items", [])
        names = [i["name"] for i in items]
        print("bucket monthly files:", [n for n in names if "month" in n.lower()])
        found = ["https://storage.googleapis.com/emb-prod-bkt-publicdata/" + n for n in names
                 if "month" in n.lower() and n.endswith(".csv") and "price" not in n.lower() and "long" in n.lower()]
        found.sort(key=lambda u: (0 if "europe" in u else 1))
    except Exception as e:
        print("list fail", e)
    return found + URLS


def main():
    txt = None
    for u in candidates():
        print("try", u)
        try:
            req = urllib.request.Request(u, headers={"User-Agent": "power-analytics-test/gr-mix"})
            with urllib.request.urlopen(req, timeout=180) as r:
                txt = r.read().decode("utf-8-sig"); break
        except Exception as e:
            print("fail", u, e)
    if txt is None:
        raise SystemExit("Ember indirilemedi")
    out, cols = {}, None
    for row in csv.DictReader(io.StringIO(txt)):
        cols = cols or list(row.keys())
        if (row.get("Area") or row.get("Country") or "") != "Greece":
            continue
        unit = row.get("Unit", "")
        if unit not in ("TWh", "%"):
            continue
        try:
            v = float(row["Value"])
        except (KeyError, ValueError):
            continue
        m = row["Date"][:7]
        out.setdefault(m, {})[row.get("Variable", "") + "|" + unit] = v
    print("columns:", cols)
    print("months:", len(out), min(out), max(out))
    json.dump({"source": URLS[0], "unit_note": "TWh and % of generation", "months": out},
              open(os.path.join(HERE, "mix.json"), "w"), ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    main()
