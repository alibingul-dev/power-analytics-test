const t=require('topojson-client'),w=require('world-atlas/countries-10m.json'),fs=require('fs');
const out=[];for(const f of t.feature(w,w.objects.countries).features){const g=f.geometry,ps=g.type==='Polygon'?[g.coordinates]:g.coordinates;
 for(const p of ps){const r=p[0];if(!r.some(c=>c[0]>-13&&c[0]<9&&c[1]>48&&c[1]<62.5))continue;
  const cx=r.reduce((a,c)=>a+c[0],0)/r.length,cy=r.reduce((a,c)=>a+c[1],0)/r.length;const uk=f.properties.name==='United Kingdom';const ni=uk&&cx<-5.4&&cx>-8.3&&cy>54&&cy<55.4;
  const q=r.filter((c,i)=>r.length<60||i%2===0).map(c=>[+c[0].toFixed(3),+c[1].toFixed(3)]);out.push({gb:uk&&!ni,p:q});}}
fs.writeFileSync('geo.json',JSON.stringify(out));console.log(out.length,out.filter(x=>x.gb).length,fs.statSync('geo.json').size);
