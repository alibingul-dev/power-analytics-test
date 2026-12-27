"""Daily wind clip (24 s, TR + EN) for the "Wind forecast" page.

Reads our forecast, the official forecast and the wind field from the public wind log, demand from Elexon,
and writes media/wind/<day>-{tr,en}.{mp4,jpg} + index.json. Days that already have a clip are skipped.
Usage: make.py            all forecast days from today on that have no clip yet
       make.py --stills D one contact sheet per language for day D (no files written to media/)
"""
import base64, collections, csv, functools, http.server, io, json, math, os, subprocess, sys, threading, urllib.request
from datetime import date, datetime, timedelta, timezone
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "..", "media", "wind")
LOG = os.environ.get("WIND_LOG", "https://raw.githubusercontent.com/baseload-ai-company/wind-forecast-log-public/main/forecasts/")
KEEP = 7  # clips kept on the site
TM = "Ocak Şubat Mart Nisan Mayıs Haziran Temmuz Ağustos Eylül Ekim Kasım Aralık".split()
TD = "Pazartesi Salı Çarşamba Perşembe Cuma Cumartesi Pazar".split()


def get(u):
    try:
        with urllib.request.urlopen(u, timeout=60) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise


def path(d):
    return f"{d:%Y}/{d:%m}/{d}"


def demand(d):
    if os.environ.get("DEMAND_MW"):  # local tests where Elexon is not reachable
        return float(os.environ["DEMAND_MW"])
    raw = get(f"https://data.elexon.co.uk/bmrs/api/v1/forecast/demand/day-ahead/latest?from={d}T00:00Z&to={d}T23:30Z&format=json")
    v = [x["transmissionSystemDemand"] for x in json.loads(raw or b"{}").get("data", [])
         if x["startTime"][:10] == str(d) and x.get("transmissionSystemDemand")]
    return sum(v) / len(v) if len(v) >= 46 else None


def spec(d):
    """All numbers in the clip, or None while something is still missing."""
    fc = get(LOG + "model/" + path(d) + ".json")
    if not fc:
        return None
    fc = json.loads(fc)["forecast_mw"]
    snap = d - timedelta(days=1)
    wf = json.loads(get(LOG + path(snap) + ".windfor.json") or b"{}").get("data", [])
    off = {int(x["startTime"][11:13]): x["generation"] for x in wf if x["startTime"][:10] == str(d)}
    dem, raw = demand(d), get(LOG + path(snap) + ".csv")
    if len(fc) != 24 or len(off) != 24 or not dem or not raw:
        print(d, "waiting:", "official", len(off), "/ 24 h, demand", dem, ", weather", bool(raw))
        return None
    acc, pos = collections.defaultdict(list), {}
    for r in csv.DictReader(io.StringIO(raw.decode())):
        if r["time_utc"][:10] == str(d) and r["wind_speed_100m"] and r["wind_direction_100m"]:
            s, a = float(r["wind_speed_100m"]), math.radians(float(r["wind_direction_100m"]))
            pos[r["point_id"]] = (float(r["lat"]), float(r["lon"]))
            acc[r["point_id"], int(r["time_utc"][11:13])].append((-s * math.sin(a), -s * math.cos(a), s))
    m = lambda p, h, i: sum(x[i] for x in acc[p, h]) / len(acc[p, h])
    sites = [dict(lat=la, lon=lo, u=[m(p, h, 0) for h in range(24)], v=[m(p, h, 1) for h in range(24)]) for p, (la, lo) in sorted(pos.items())]
    speed = sum(m(p, h, 2) for p in pos for h in range(24)) / 24 / len(pos)
    return dict(date=str(d), fc=fc, off=[off[h] for h in range(24)], share=sum(fc) / 24 / dem, sites=sites, mean_ms=speed)


def labels(S, tr):
    d = date.fromisoformat(S["date"]); n = d + timedelta(days=1)
    pk = S["fc"].index(max(S["fc"])); gap = S["fc"][pk] - S["off"][pk]; hh = f"{pk:02d}:00"; pct = round(S["share"] * 100)
    lvl = 0 if S["mean_ms"] >= 12 else 1 if S["mean_ms"] >= 8 else 2
    side = 0 if abs(gap) < 100 else 1 if gap > 0 else 2
    if tr:
        return dict(date=f"{d.day} {TM[d.month-1]} {d.year}, {TD[d.weekday()]}",
                    t1=["Britanya'da rüzgâr", ["güçlü esecek", "orta güçte esecek", "zayıf kalacak"][lvl]], kmh="km/sa",
                    s1a="ortalama rüzgâr hızı,", s1b="yaklaşık 100 m yükseklikte", t2=["Rüzgârdan beklediğimiz üretim"], s2="24 saatin ortalaması",
                    t3=["Gereken elektriğe", f"oranı yüzde {pct}"], s3=["O gün Britanya iletim şebekesinden", "çekilmesi beklenen elektriğe göre."],
                    t4=["En güçlü saat", hh], t5=[["Resmi tahminle", "aynı noktadayız"], ["Bu saatte resmi", "tahminin üstündeyiz"], ["Bu saatte resmi", "tahminin altındayız"]][side],
                    us="Bizim tahmin", of="Resmi tahmin", t6=["Kim haklı", "çıkacak?"], s6=f"Saat {hh} için iki tahmin", us2="BİZ", of2="RESMİ TAHMİN",
                    t7=["Gerçek üretim"], cta=f"{n.day} {TM[n.month-1]} {TD[n.weekday()]} günü bu sayfada",
                    src="Saatler UTC · Veri: Open-Meteo.com (CC BY 4.0), Elexon · Deneme tahmini")
    return dict(date=f"{d:%A}, {d.day} {d:%B %Y}", t1=[["Strong winds", "Moderate winds", "Light winds"][lvl], "across Great Britain"], kmh="km/h",
                s1a="average wind speed,", s1b="about 100 m above ground", t2=["Wind power we expect"], s2="average of 24 hours",
                t3=[f"About {pct}% of", "the electricity needed"], s3=["Compared with the demand expected on", "the GB transmission grid that day."],
                t4=["Strongest hour", hh], t5=[["Level with", "the official forecast"], ["At this hour we are above", "the official forecast"], ["At this hour we are below", "the official forecast"]][side],
                us="Our forecast", of="Official forecast", t6=["Who will", "be right?"], s6=f"Two forecasts for {hh}", us2="US", of2="OFFICIAL",
                t7=["The actual result"], cta=f"{n:%A} {n.day} {n:%B}, on this page", src="Times in UTC · Data: Open-Meteo.com (CC BY 4.0), Elexon · Trial forecast")


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def main():
    still = sys.argv[1] == "--stills" if len(sys.argv) > 1 else False
    today = datetime.now(timezone.utc).date()
    os.makedirs(OUT, exist_ok=True)
    ip = os.path.join(OUT, "index.json")
    idx = json.load(open(ip)) if os.path.exists(ip) else {"v": 1, "days": []}
    want = [date.fromisoformat(sys.argv[2])] if still else [d for d in (today, today + timedelta(days=1)) if str(d) not in idx["days"]]
    jobs = [s for s in map(spec, want) if s]
    if not jobs:
        print("Nothing to draw"); return
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=HERE))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    geo = json.load(open(os.path.join(HERE, "geo.json")))
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
        for S in jobs:
            for lang in ("tr", "en"):
                g = b.new_page(); errs = []; g.on("pageerror", lambda e: errs.append(str(e)))
                g.goto(f"http://127.0.0.1:{srv.server_port}/clip.html")
                g.evaluate("([a,b,c,d])=>init(a,b,c,d)", [S, geo, lang, labels(S, lang == "tr")])
                grab = lambda n: base64.b64decode(g.evaluate("n=>grab(n)", n))
                base = os.path.join("/tmp" if still else OUT, f"{S['date']}-{lang}")
                if still:
                    ff = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "image2pipe", "-c:v", "mjpeg", "-i", "-", "-vf", "scale=540:-1,tile=3x2", "-frames:v", "1", base + "-sheet.jpg"], stdin=subprocess.PIPE)
                    for t in (3.5, 8.5, 13, 16.4, 19.5, 23): ff.stdin.write(grab(int(t * 30)))
                    ff.stdin.close(); assert ff.wait() == 0
                else:
                    ff = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "image2pipe", "-framerate", "30", "-c:v", "mjpeg", "-i", "-", "-vf", "scale=864:1080", "-c:v", "libx264",
                                           "-preset", "medium", "-crf", "27", "-pix_fmt", "yuv420p", "-movflags", "+faststart", base + ".tmp.mp4"], stdin=subprocess.PIPE)
                    for n in range(720): ff.stdin.write(grab(n))
                    ff.stdin.close(); assert ff.wait() == 0
                    subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", "3.5", "-i", base + ".tmp.mp4", "-frames:v", "1", "-q:v", "4", base + ".jpg"], check=True)
                    os.replace(base + ".tmp.mp4", base + ".mp4")
                assert not errs, errs
                g.close()
            print("Drew", S["date"], labels(S, True)["t1"], labels(S, True)["t3"], labels(S, True)["t5"])
            idx["days"].append(S["date"])
        b.close()
    if still:
        return
    idx["days"] = sorted(set(idx["days"]))[-KEEP:]
    for f in os.listdir(OUT):
        if f[:2] == "20" and f[:10] not in idx["days"]:
            os.remove(os.path.join(OUT, f))
    json.dump(idx, open(ip, "w"))


if __name__ == "__main__":
    main()
