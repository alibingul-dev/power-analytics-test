import json,sys,base64,subprocess,threading,http.server,functools,os
from playwright.sync_api import sync_playwright
lang=sys.argv[1];stills=[float(v) for v in sys.argv[2].split(',')] if len(sys.argv)>2 else None
S=json.load(open('spec.json'));G=json.load(open('geo.json'));tr=lang=='tr'
pk=S['fc'].index(max(S['fc']));d=S['fc'][pk]-S['off'][pk]
n4=round(S['share']*4);assert n4==3 and d>0 and pk==12,'copy below is written for this day'
LAB=dict(date='26 Aralık 2026, Cumartesi',t1=["Yarın Britanya'da","rüzgâr güçlü esecek"],kmh='km/sa',s1a='ortalama rüzgâr hızı,',s1b='yaklaşık 100 m yükseklikte',
 t2=['Rüzgârdan beklediğimiz üretim'],s2='24 saatin ortalaması',t3=['Gereken elektriğin','yaklaşık dörtte üçü kadar'],s3=['Yarın Britanya iletim şebekesinden','çekilmesi beklenen elektriğe göre.'],
 t4=['En güçlü saat',f'{pk:02d}:00'],t5=['Öğlen resmi tahminin','üstündeyiz'],us='Bizim tahmin',of='Resmi tahmin',t6=['Kim haklı','çıkacak?'],s6=f'Saat {pk:02d}:00 için iki tahmin',us2='BİZ',of2='RESMİ TAHMİN',
 t7=['Gerçek üretim'],cta='27 Aralık Pazar günü bu sayfada',src="Saatler Britanya saati · Veri: Open-Meteo.com (CC BY 4.0), Elexon · Deneme tahmini") if tr else \
 dict(date='Saturday, 26 December 2026',t1=["Strong winds across",'Great Britain tomorrow'],kmh='km/h',s1a='average wind speed,',s1b='about 100 m above ground',
 t2=['Wind power we expect'],s2='average of 24 hours',t3=['About three quarters of','the electricity needed'],s3=["Compared with the demand expected on",'the GB transmission grid tomorrow.'],
 t4=['Strongest hour',f'{pk:02d}:00'],t5=['At noon we are above','the official forecast'],us='Our forecast',of='Official forecast',t6=['Who will','be right?'],s6=f'Two forecasts for {pk:02d}:00',us2='US',of2='OFFICIAL',
 t7=['The actual result'],cta='Sunday 27 December, on this page',src='UK time · Data: Open-Meteo.com (CC BY 4.0), Elexon · Trial forecast')
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*a):pass
srv=http.server.ThreadingHTTPServer(('127.0.0.1',0),Q);threading.Thread(target=srv.serve_forever,daemon=True).start()
with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--no-sandbox']);g=b.new_page();g.on('pageerror',lambda e:print('ERR',e))
    g.goto(f'http://127.0.0.1:{srv.server_port}/clip.html');g.evaluate('([a,b,c,d])=>init(a,b,c,d)',[S,G,lang,LAB])
    if stills:
        for t in stills: open(f'still_{lang}_{t:04.1f}.jpg','wb').write(base64.b64decode(g.evaluate('n=>grab(n)',int(t*30))))
    else:
        ff=subprocess.Popen(['ffmpeg','-y','-v','error','-f','image2pipe','-framerate','30','-c:v','mjpeg','-i','-','-c:v','libx264','-preset','medium','-crf','23','-pix_fmt','yuv420p','-movflags','+faststart',f'tmp_{lang}.mp4'],stdin=subprocess.PIPE)
        for n in range(720): ff.stdin.write(base64.b64decode(g.evaluate('n=>grab(n)',n)))
        ff.stdin.close();assert ff.wait()==0;os.replace(f'tmp_{lang}.mp4',f'wind-2026-12-26-{lang}.mp4')
    b.close()
