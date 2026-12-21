"""Yunanistan için ECMWF mevsimsel tahmini (Copernicus C3S, seasonal-monthly-single-levels) -> gr/c3s.json.
Ali, 21 Dec 2026: rüzgâr/güneşin 1 ay önceden tahmini modele katkı veriyor mu, backtest için.
Sızıntı yok: hedef ay t için, t-1 başında başlayan ve t-1 ayının ~10'unda yayımlanan tahminin 2. ayı (leadtime_month=2) kullanılır.
Anahtar: repo secret CDSAPI_KEY. GitHub Actions'ta çalışır (gr-c3s.yml)."""
import json, os, sys, glob, zipfile, time
import cdsapi, xarray as xr

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "c3s.json")
AREA = [42, 19, 34, 29]  # K, B, G, D: Yunanistan kutusu
VARS = ["surface_solar_radiation_downwards", "100m_wind_speed", "10m_wind_speed"]
# system 5: 2017–Eki 2022 gerçek zamanlı; system 51: Kas 2022 sonrası
PLAN = [("5", [str(y) for y in range(2017, 2023)]), ("51", ["2022", "2023", "2024", "2025", "2026"])]


def agg(path):
    """Alan ortalaması: (başlangıç ayı, öncü ay) -> değer."""
    files = [path]
    if zipfile.is_zipfile(path):
        d = path + "_x"; zipfile.ZipFile(path).extractall(d); files = glob.glob(d + "/*.nc")
    res = {}
    for f in files:
        ds = xr.open_dataset(f)
        print("dims:", dict(ds.sizes), "vars:", list(ds.data_vars))
        for v in ds.data_vars:
            da = ds[v]
            sp = [d for d in da.dims if d in ("latitude", "longitude", "number")]
            da = da.mean(sp)
            tdim = [d for d in da.dims if "time" in d or d == "indexing_time"][0]
            ldim = [d for d in da.dims if "month" in d.lower() and d != tdim][0]
            for t in da[tdim].values:
                for l in da[ldim].values:
                    x = float(da.sel({tdim: t, ldim: l}).values)
                    if x == x:
                        res[(str(t)[:7], int(l), v)] = (x, da.attrs.get("units", ds[v].attrs.get("units", "")))
    return res


def _get(c, sysno, var, years, tgt):
    c.retrieve("seasonal-monthly-single-levels", {
        "originating_centre": "ecmwf", "system": sysno, "variable": [var],
        "product_type": ["ensemble_mean"], "year": years,
        "month": [f"{m:02d}" for m in range(1, 13)], "leadtime_month": ["2"],
        "area": AREA, "data_format": "netcdf"}, tgt)


def main():
    # Parçalı çalışma (21 Dec 2026): her iş tek sistem × tek değişken; sonuç ayrı dosyaya, sıra bitince commit
    only_sys, only_var = os.environ.get("C3S_SYS"), os.environ.get("C3S_VAR")
    out = os.path.join(HERE, "c3s", f"{only_sys}_{only_var}.json") if only_sys else OUT
    os.makedirs(os.path.dirname(out), exist_ok=True)
    c = cdsapi.Client(url="https://cds.climate.copernicus.eu/api", key=os.environ["CDSAPI_KEY"])
    data = json.load(open(out)) if os.path.exists(out) else {"rows": {}}
    for sysno, years in PLAN:
        if only_sys and sysno != only_sys: continue
        for var in VARS:
            if only_var and var != only_var: continue
            if any(k.endswith("|" + var) and r.get("sys") == sysno for k, r in data["rows"].items()):
                print("zaten var, atla:", sysno, var); continue
            print("istek:", sysno, var, flush=True)
            tgt = f"/tmp/c3s_{sysno}_{var}.nc"
            for attempt in range(1, 13):  # sıra sınırı reddi: 10 dk bekle, en çok 12 deneme
                try:
                    _get(c, sysno, var, years, tgt); break
                except Exception as e:
                    if "queued requests" in str(e) and attempt < 12:
                        print("sıra dolu, 10 dk bekle, deneme", attempt, flush=True); time.sleep(600); continue
                    print("FAIL", sysno, var, repr(e)[:400]); tgt = None; break
            if not tgt: continue
            try:
                for (start, lead, v), (x, u) in agg(tgt).items():
                    data["rows"][f"{start}|{lead}|{var}"] = {"sys": sysno, "value": x, "unit": u, "nc_var": v}
                print("ok", sysno, var)
            except Exception as e:
                print("FAIL", sysno, var, repr(e)[:400])
    data["note"] = "anahtar: başlangıç ayı|öncü ay (1=başlangıç ayı)|değişken; Yunanistan kutusu alan ortalaması, ensemble ortalaması"
    json.dump(data, open(out, "w"), separators=(",", ":"))
    print("rows:", len(data["rows"]))


if __name__ == "__main__":
    main()
