"""Yunanistan aylık üretim karışımı, talep ve net ithalat: Ember aylık elektrik verisi -> gr/mix.json (elle giriş yok).
Model eksiklerini (hidro, rüzgâr/güneş, ithalat, talep) değerlendirmek için. GitHub Actions'ta çalışır (gr-mix.yml)."""
import csv, io, json, os, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
URLS = ["https://storage.googleapis.com/emb-prod-bkt-publicdata/public-downloads/generation/outputs/release_generation_monthly_global.csv",
        "https://storage.googleapis.com/emb-prod-bkt-publicdata/public-downloads/europe_monthly_full_release_long_format.csv",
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
    rows = list(csv.DictReader(io.StringIO(txt)))
    if rows and "new_url" in rows[0]:
        nu = rows[0]["new_url"]; print("notice ->", nu)
        with urllib.request.urlopen(urllib.request.Request(nu, headers={"User-Agent": "gr-mix"}), timeout=180) as r:
            rows = list(csv.DictReader(io.StringIO(r.read().decode("utf-8-sig"))))
    def pick(row, *names):
        low = {k.lower(): k for k in row}
        for n in names:
            if n in low: return row[low[n]]
        return ""
    shown = 0
    for row in rows:
        cols = cols or list(row.keys())
        area = pick(row, "area", "country", "country_or_region", "entity", "region")
        if area != "Greece":
            continue
        if shown < 3: print("row:", row); shown += 1
        src = row.get("Electricity source")
        if src is not None:  # Ember geniş format (2026): kaynak başına TWh ve pay
            m = row["Date"][:7]
            for col, u in (("Generation (TWh)", "TWh"), ("Share of generation (%)", "%")):
                try: out.setdefault(m, {})[src + "|" + u] = float(row[col])
                except (KeyError, ValueError): pass
            continue
        unit = pick(row, "unit")
        try:
            v = float(pick(row, "value", "generation_twh", "twh"))
        except ValueError:
            continue
        m = pick(row, "date", "month")[:7]
        key = "|".join(x for x in (pick(row, "category"), pick(row, "subcategory"), pick(row, "variable", "series", "fuel"), unit) if x)
        out.setdefault(m, {})[key] = v
    print("columns:", cols)
    print("months:", len(out), min(out), max(out))
    json.dump({"source": URLS[0], "unit_note": "TWh and % of generation", "months": out},
              open(os.path.join(HERE, "mix.json"), "w"), ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    main()
