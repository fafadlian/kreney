(async()=>{
const $=i=>document.getElementById(i);
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const B=await (await fetch('data/base.json')).json();
let H=null;try{const r=await fetch('data/history.json');if(r.ok)H=await r.json()}catch(e){}
let PV=null;try{const r=await fetch('data/provinces.json');if(r.ok)PV=await r.json()}catch(e){}
const L=B.lands,RG=B.regions,S=B.stats,LEG=B.legend;
const KN={};(LEG.koppen||[]).forEach(r=>KN[r.code]=r.name);
const MON=['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
const MONL=['January','February','March','April','May','June','July','August','September','October','November','December'];
const SEA=m=>[11,0,1].includes(m)?'summer':[2,3,4].includes(m)?'autumn':[5,6,7].includes(m)?'winter':'spring';
const MODES=[
 ...(H?[['history','Who ruled']]:[]),
 ...(PV?[['provinces','Provinces (2026 draft)']]:[]),
 ['relief','Terrain'],['koppen','Climate zones'],['biome','Vegetation'],
 ['temp','Temperature'],['rain','Rainfall'],['snow','Snow cover']];
const MONTHLY=new Set(['temp','rain','snow']);
let mode=MODES[0][0],era=H?H.eras.length-1:0,mon=0,sel=null,hl=null;
const E=H?H.eras:[],P=H?H.polities:{},T=H?H.texts:[],C=H?H.cells:[],X=H?H.extra:[];
const cell=(i,e)=>T[C[i][e]];

// hash: #history/1350ce  #temp/jul  #koppen
function readHash(){const [m,s]=location.hash.slice(1).split('/');if(!MODES.some(x=>x[0]===m))return;mode=m;
  if(m==='history'&&s){const i=E.findIndex(e=>e.replace(/\s/g,'').toLowerCase()===s);if(i>=0)era=i}
  if(MONTHLY.has(m)&&s){const i=MON.findIndex(x=>x.toLowerCase()===s);if(i>=0)mon=i}}
function writeHash(){let h=mode;if(mode==='history')h+='/'+E[era].replace(/\s/g,'').toLowerCase();if(MONTHLY.has(mode))h+='/'+MON[mon].toLowerCase();try{history.replaceState(null,'','#'+h)}catch(e){}}
readHash();

// --- svg ---
const svg=$('map'),VB=B.vb;svg.setAttribute('viewBox',VB.join(' '));
const R=B.raster,ins=B.inset;
let body=`<rect x="${VB[0]}" y="${VB[1]}" width="${VB[2]}" height="${VB[3]}" fill="transparent"/><image class="ras" id="ras0" x="${R.x}" y="${R.y}" width="${R.w}" height="${R.h}" preserveAspectRatio="none"/><image class="ras" id="ras" x="${R.x}" y="${R.y}" width="${R.w}" height="${R.h}" preserveAspectRatio="none"/>`;
if(ins)body+=`<rect class="frame" x="${ins[0]}" y="${ins[1]}" width="${ins[2]}" height="${ins[3]}" rx="18"/><text class="tiny" x="${ins[0]+ins[2]/2}" y="${ins[1]+ins[3]+60}" text-anchor="middle" font-size="52">Far south (inset)</text>`;
body+=L.map((l,i)=>`<path class="rg" data-i="${i}" d="${l.d}"/>`).join('');
body+='<g class="rb">'+RG.map(r=>`<path d="${r.d}"/>`).join('')+'</g>';
const PU=PV?PV.units:[],PL=PV?PV.land:{};
if(PV)body+='<g class="pb">'+PU.map(u=>`<path d="${u.d}"/>`).join('')+'</g>';
const rod=X.find(x=>x.pt);
if(rod)body+=`<circle class="rg" id="rod" cx="${rod.pt[0]}" cy="${rod.pt[1]}" r="30"/><text class="tiny" x="${rod.pt[0]+48}" y="${rod.pt[1]+16}" font-size="52">Rodrigues</text>`;
let defs='<defs>';
if(PV)defs+=PU.map((u,i)=>`<pattern id="h-${i}" patternUnits="userSpaceOnUse" width="36" height="36" patternTransform="rotate(-45)"><rect width="36" height="36" fill="${u.c}"/><rect width="14" height="36" fill="${PV.hima_c}"/></pattern>`).join('');
if(H){const pats=new Set(),dots=new Set();T.forEach(t=>{if(t.thin)dots.add(t.p[0]);if(t.p.length>1)pats.add(t.p.join('-'))});
 defs+=[...pats].map(k=>{const[a,b]=k.split('-');return `<pattern id="s-${a}-${b}" patternUnits="userSpaceOnUse" width="40" height="40" patternTransform="rotate(45)"><rect width="40" height="40" fill="${P[a].c}"/><rect width="13" height="40" fill="${P[b].c}"/></pattern>`}).join('')
 +[...dots].map(k=>`<pattern id="d-${k}" patternUnits="userSpaceOnUse" width="34" height="34"><rect width="34" height="34" fill="${P.empty.c}"/><circle cx="9" cy="9" r="8" fill="${P[k].c}"/><circle cx="26" cy="26" r="8" fill="${P[k].c}"/></pattern>`).join('')}
svg.innerHTML=defs+'</defs>'+body+'<g id="labs"></g>';
const shapes=[...svg.querySelectorAll('path.rg')];
const fillOf=c=>c.thin?`url(#d-${c.p[0]})`:c.p.length>1?`url(#s-${c.p[0]}-${c.p[1]})`:P[c.p[0]].c;

$('modes').innerHTML=MODES.map(([k,n])=>`<button data-m="${k}">${esc(n)}</button>`).join('');

const lum=h=>{const n=parseInt(h.slice(1),16);return(0.299*(n>>16)+0.587*(n>>8&255)+0.114*(n&255))/255};
function wrap(s){if(s.length<15)return[s];const w=s.split(' ');let best=[s],bd=1e9;for(let k=1;k<w.length;k++){const a=w.slice(0,k).join(' '),b=w.slice(k).join(' ');const d=Math.max(a.length,b.length);if(d<bd){bd=d;best=[a,b]}}return best}
function labels(){
  const sc=svg.clientWidth/VB[2]||0.2,fs=Math.min(13.5/sc,120);let out='';
  if(mode!=='history'&&mode!=='provinces'){ // region names on climate layers
    RG.forEach(r=>{if(r.area<40000)return;out+=`<text class="lab" font-size="${(fs*0.85).toFixed(0)}" stroke-width="${(fs/5).toFixed(0)}" x="${r.pt[0]}" y="${r.pt[1]}">${esc(r.name)}</text>`});
    $('labs').innerHTML=out;return}
  const prov=mode==='provinces',NM=k=>prov?PU[k].s:P[k].n,CO=k=>prov?PU[k].c:P[k].c;
  const groups={};L.forEach((l,i)=>{const k=prov?(PL[l.k]||[])[0]:cell(i,era).p[0];if(k===undefined)return;(groups[k]=groups[k]||[]).push(l)});
  const placed=[];const ks=Object.keys(groups).map(k=>[k,groups[k].reduce((a,l)=>a+l.a,0)]).sort((a,b)=>b[1]-a[1]);
  for(const [k,tot] of ks){const g=groups[k];
    const cx=g.reduce((a,l)=>a+l.pt[0]*l.a,0)/tot,cy=g.reduce((a,l)=>a+l.pt[1]*l.a,0)/tot;
    const lines=wrap(NM(k)),wpx=Math.max(...lines.map(s=>s.length))*fs*0.52,hpx=lines.length*fs*1.1;
    if(k!=='sheltan'&&!(prov&&PU[k].t!=='province')&&wpx>2.6*Math.sqrt(tot)&&sc<0.25&&tot<60000)continue;
    const cand=[...g].sort((p,q)=>((p.pt[0]-cx)**2+(p.pt[1]-cy)**2)-((q.pt[0]-cx)**2+(q.pt[1]-cy)**2));
    const box=l=>[l.pt[0]-wpx/2,l.pt[1]-hpx/2,l.pt[0]+wpx/2,l.pt[1]+hpx/2];
    const hit=b=>placed.some(p=>b[0]<p[2]&&b[2]>p[0]&&b[1]<p[3]&&b[3]>p[1]);
    const l=cand.slice(0,40).find(c=>!hit(box(c)))||cand[0];placed.push(box(l));
    const inv=lum(CO(k))<0.45?' inv':'',y0=l.pt[1]-(lines.length-1)*fs*0.55,lx=Math.max(VB[0]+wpx/2+8,Math.min(VB[0]+VB[2]-wpx/2-8,l.pt[0]));
    out+=`<text class="lab${inv}" font-size="${fs.toFixed(0)}" stroke-width="${(fs/5).toFixed(0)}" x="${lx.toFixed(0)}" y="${y0.toFixed(0)}">`+lines.map((s,i)=>`<tspan x="${lx.toFixed(0)}" dy="${i?(fs*1.1).toFixed(0):0}">${esc(s)}</tspan>`).join('')+'</text>'}
  if(mode==='history'&&E[era]==='2026 CE'){const SAC=[['LDS-0218','Forbidden forest (leuweung larangan)'],['LDS-0210','Temple forest of Ashvalanduur'],['LDS-0343','Pulu-pulu tapu summit']];const r=fs*0.45;
    SAC.forEach(([k,n])=>{const l=L.find(x=>x.k===k);if(!l)return;const[x,y0]=l.pt,below=k==='LDS-0343',y=below?y0+fs*1.6:y0;out+=`<g class="sac"><circle cx="${x}" cy="${y}" r="${r.toFixed(0)}" stroke-width="${(fs/7).toFixed(0)}"><title>${esc(n)}</title></circle><text class="tiny" x="${below?(x-r).toFixed(0):(x+r*1.5).toFixed(0)}" y="${below?(y+r*2.6).toFixed(0):y}" text-anchor="start" font-size="${(fs*0.85).toFixed(0)}" dominant-baseline="middle">${esc(n.split(' (')[0])}</text></g>`})}
  $('labs').innerHTML=out}

function steps(){
  const st=$('steps');$('ctl').hidden=!(mode==='history'||MONTHLY.has(mode));
  st.classList.toggle('months',MONTHLY.has(mode));
  if(mode==='history')st.innerHTML=E.map((e,i)=>`<button id="st-${i}" data-s="${i}" aria-pressed="${i===era}">${esc(e)}</button>`).join('');
  else if(MONTHLY.has(mode))st.innerHTML=MON.map((m,i)=>`<button id="st-${i}" data-s="${i}" aria-pressed="${i===mon}">${m}<small>${SEA(i)}</small></button>`).join('');
  else st.innerHTML='';
  const b=$('st-'+(mode==='history'?era:mon));if(b)st.scrollLeft=b.offsetLeft-st.clientWidth/2+b.clientWidth/2}

const ramp=(stops,unit)=>{const lo=stops[0][0],hi=stops[stops.length-1][0];
  return `<div class="ramp" style="background:linear-gradient(90deg,${stops.map(([v,c])=>`${c} ${((v-lo)/(hi-lo)*100).toFixed(1)}%`).join(',')})"></div><div class="rampl">${stops.filter((s,i)=>i%2===0||i===stops.length-1).map(([v])=>`<span>${v}${unit}</span>`).join('')}</div>`};
const INFO={
 relief:['Terrain','Elevation shaded from the north-west.','Land height in metres, with hill shading.'],
 koppen:['Climate zones','Köppen climate zones.','Köppen climate classes from the monthly temperature and rainfall model.'],
 biome:['Vegetation','Natural vegetation, before farming and cities.','Biomes from climate, height and soils: the natural cover before people cleared it.'],
 temp:['Temperature','Average temperature in','Monthly mean air temperature, including the cooling with height.'],
 rain:['Rainfall','Rain and snowfall in','Monthly precipitation in millimetres.'],
 snow:['Snow cover','Ground under snow at the end of','From a simple snowpack model: snow builds up when it is below freezing and melts as it warms. White is ground that stays snow-covered. Lilac is where snow falls in cold spells but melts within days. Pale blue never melts (glaciers and permanent snowfields).']};

function legend(){
  if(mode==='history'){const used={};L.forEach((l,i)=>cell(i,era).p.forEach(k=>used[k]=(used[k]||0)+l.a));
    $('lh').textContent='Held by';
    $('chips').className='chips';
    $('chips').innerHTML=Object.keys(used).sort((a,b)=>used[b]-used[a]).map(k=>`<button data-k="${k}" aria-pressed="${hl===k}"><span class="sw" style="background:${P[k].c}"></span>${esc(P[k].n)}</button>`).join('');return}
  if(mode==='provinces'){const used={};PU.forEach(u=>used[u.t]=(used[u.t]||0)+1);
    $('lh').textContent='Kinds of unit';$('chips').className='chips';
    $('chips').innerHTML=Object.keys(PV.types).filter(t=>used[t]).map(t=>{const u=PU.find(x=>x.t===t);const sw=t==='province'?`linear-gradient(90deg,${[...new Set(PU.filter(x=>x.t==='province').map(x=>x.c))].join(',')})`:u.c;
      return `<button data-k="${t}" aria-pressed="${hl===t}"><span class="sw" style="background:${sw}"></span>${esc(PV.types[t])} <small>${used[t]}</small></button>`}).join('')
      +`<button data-k="hima" aria-pressed="${hl==='hima'}"><span class="sw" style="background:repeating-linear-gradient(45deg,${PV.hima_c} 0 4px,#c9c4ec 4px 8px)"></span>Smaller hima reserves inside a province</button>`;return}
  $('lh').textContent='Key';$('chips').className='leg';
  if(mode==='koppen'||mode==='biome')$('chips').innerHTML=LEG[mode].map(r=>`<div><span class="sw" style="background:${r.c}"></span>${r.code?`<span class="code">${esc(r.code)}</span>`:''}<span>${esc(r.name)}</span></div>`).join('');
  else if(mode==='relief')$('chips').innerHTML=ramp(LEG.relief,' m');
  else if(mode==='temp')$('chips').innerHTML=ramp(LEG.temp,'°C');
  else if(mode==='rain')$('chips').innerHTML=ramp(LEG.rain,' mm');
  else if(mode==='snow')$('chips').innerHTML=`<div><span class="sw" style="background:#fff"></span>Snow on the ground</div><div><span class="sw" style="background:#9fd3ff"></span>Snow all year round</div><div><span class="sw" style="background:#c9c2e8"></span>Snow falls on some days, then melts</div><div><span class="sw" style="background:#b4b8bb"></span>No snow</div>`}

function holders(ri){const m={};L.forEach((l,i)=>{if(l.r===ri)m[C[i][era]]=(m[C[i][era]]||0)+l.a});return Object.keys(m).sort((a,b)=>m[b]-m[a]).map(Number)}

function draw(){
  const hist=mode==='history',prov=mode==='provinces';svg.classList.toggle('clim',!hist&&!prov);svg.classList.toggle('prov',prov);
  document.querySelectorAll('#modes button').forEach(b=>b.setAttribute('aria-pressed',b.dataset.m===mode));
  const mm=String(mon+1).padStart(2,'0');
  $('ras').setAttribute('href',hist||prov?'':mode==='relief'?'layers/relief.webp':mode==='koppen'?'layers/koppen.webp':mode==='biome'?'layers/biome.webp':`layers/${mode}_${mm}.webp`);
  $('ras0').setAttribute('href',mode==='snow'?'layers/grey.webp':'');
  shapes.forEach((s,i)=>{
    if(hist){const c=cell(i,era);s.setAttribute('fill',fillOf(c));s.classList.toggle('hl',hl!==null&&c.p.includes(hl))}
    else if(prov){const q=PL[L[i].k];if(q){const u=PU[q[0]];s.setAttribute('fill',q[1]?`url(#h-${q[0]})`:u.c);s.classList.toggle('hl',hl!==null&&(hl==='hima'?!!q[1]:u.t===hl))}else{s.setAttribute('fill','#ddd');s.classList.remove('hl')}}
    else{s.removeAttribute('fill');s.classList.remove('hl')}
    s.classList.toggle('sel',sel===i)});
  if(rod){const r=$('rod');if(prov)r.setAttribute('fill','#d5d5d5');else if(hist){const c=T[rod.c[era]];r.setAttribute('fill',fillOf(c))}else r.setAttribute('fill','#8a8f86')}
  svg.classList.toggle('dim',(hist||prov)&&hl!==null);
  if(hist){$('yr').textContent=E[era];$('cap').textContent=(H.cap||{})[E[era]]||''}
  else if(prov){$('yr').textContent='Provinces, 2026 draft';$('cap').textContent=`A first draft of Kreney's ${PU.length} first-level units: the provinces of the Republic, the member kingdoms and the free city, the Sheltan's crown lands, the sworn High Hima and the Union's own lands. Thick lines are unit borders. Each unit is made of whole base lands, so the borders can be moved land by land.`}
  else if(MONTHLY.has(mode)){$('yr').textContent=MONL[mon];$('cap').textContent=`${INFO[mode][1]} ${MONL[mon]}, ${SEA(mon)} in Kreney. ${INFO[mode][2]}`}
  else{$('yr').textContent=INFO[mode][0];$('cap').textContent=INFO[mode][2]}
  // history-only panels
  const NN=hist?(H.notes||{})[E[era]]||[]:[];
  $('notes').innerHTML=NN.filter(n=>n.b!=='Technology').map(n=>`<li>${n.b?`<b>${esc(n.b)}</b>`:''}${esc(n.t)}</li>`).join('');
  const TT=hist?(H.tech||{})[E[era]]||[]:[],TN=NN.find(n=>n.b==='Technology'),lv=TT.find(r=>r[0]==='real_world_level');
  const TL={farming:'Farming',metal:'Metal',tools_and_weapons:'Tools and weapons',transport_and_ships:'Transport and ships',writing_and_records:'Writing and records',building:'Building'};
  $('tech').innerHTML=hist&&(TT.length||TN)?`<h3>Technology${lv?` <span>${esc(lv[1])}</span>`:''}</h3>${TN?`<p>${esc(TN.t.replace(/\s*Real-world level:[^.]*\.?\s*$/,''))}</p>`:''}<dl>${TT.filter(r=>r[0]!=='real_world_level').map(r=>`<dt>${esc(TL[r[0]]||r[0])}${r[2]&&era>0?' <i>new</i>':''}</dt><dd>${esc(r[1])}</dd>`).join('')}</dl>`:'';
  $('tabsec').hidden=!hist&&!prov;
  if(prov){$('th').textContent='Every unit in the 2026 draft';$('tab').tHead.rows[0].innerHTML='<th>Unit</th><th>Kind</th><th>Member of the Union</th><th class="num">People</th><th class="num">Area</th>';
    $('tab').tBodies[0].innerHTML=PU.map((u,i)=>({u,i})).sort((a,b)=>b.u.pop-a.u.pop).map(({u,i})=>`<tr data-u="${i}"><td><span class="sw" style="background:${u.c}"></span>${esc(u.n)}</td><td>${esc(u.t)}</td><td>${esc(u.m)}</td><td class="num">${u.pop.toFixed(1)} M</td><td class="num">${Math.round(u.a/1000)}k km²</td></tr>`).join('');
    $('foot').textContent=`Population is the draft estimate, about ${Math.round(PU.reduce((a,u)=>a+u.pop,0))} million in all. Striped lands are smaller hima reserves: pastures and wild land shared by custom, kept inside their province.`}
  else if(hist)$('tab').tHead.rows[0].innerHTML='<th>Region</th><th>Held by</th>';
  if(hist){$('th').textContent='Every region in '+E[era];
    $('tab').tBodies[0].innerHTML=RG.map((r,ri)=>{const h=holders(ri);if(!h.length)return '';return `<tr data-r="${ri}"><td><span class="sw" style="background:${P[T[h[0]].p[0]].c}"></span>${esc(r.name)}</td><td>${h.map(i=>esc(T[i].t)).join(' · ')}</td></tr>`}).join('');
    $('foot').textContent='Striped lands are shared or under protection: the stripe colour is the second power. Dotted lands are thinly settled: landfalls, herders\' ranges and first footholds. The far-south islands are drawn in the inset at about a third of their true distance.';
    const off=X.filter(x=>!x.pt).map(o=>T[o.c[era]].t!=='(empty)'?`${o.name}: ${T[o.c[era]].t}.`:'').filter(Boolean);
    if(rod&&T[rod.c[era]].t!=='(empty)')off.unshift(`Rodrigues: ${T[rod.c[era]].t}.`);$('off').textContent=off.join(' ')}
  else if(prov)$('off').textContent='';
  else $('off').textContent=mode==='relief'||mode==='koppen'||mode==='biome'?'':'The far-south islands have no climate grid yet, so they show only in the history mode.';
  legend();card();labels()}

function climograph(s){
  const w=300,h=150,pl=30,pr=30,pt=10,pb=22,bw=(w-pl-pr)/12;
  const pmax=Math.max(100,...s.p),tmin=Math.min(0,...s.t),tmax=Math.max(25,...s.t);
  const yp=v=>pt+(h-pt-pb)*(1-v/pmax),yt=v=>pt+(h-pt-pb)*(1-(v-tmin)/(tmax-tmin));
  let g=`<svg class="cg" viewBox="0 0 ${w} ${h}" role="img" aria-label="Monthly temperature and rainfall">`;
  s.p.forEach((v,i)=>{g+=`<rect x="${pl+i*bw+2}" y="${yp(v)}" width="${bw-4}" height="${h-pb-yp(v)}" fill="#3fa3b7" opacity="${i===mon&&MONTHLY.has(mode)?1:.65}"><title>${MONL[i]}: ${v} mm</title></rect>`;
    g+=`<text x="${pl+i*bw+bw/2}" y="${h-6}" text-anchor="middle">${MON[i][0]}</text>`});
  if(tmin<0)g+=`<line x1="${pl}" x2="${w-pr}" y1="${yt(0)}" y2="${yt(0)}" stroke="#999" stroke-dasharray="3 3"/>`;
  g+=`<polyline fill="none" stroke="#c0262b" stroke-width="2.5" points="${s.t.map((v,i)=>`${pl+i*bw+bw/2},${yt(v)}`).join(' ')}"/>`;
  s.t.forEach((v,i)=>g+=`<circle cx="${pl+i*bw+bw/2}" cy="${yt(v)}" r="2.5" fill="#c0262b"><title>${MONL[i]}: ${v}°C</title></circle>`);
  g+=`<text x="2" y="${yt(tmax)+4}">${Math.round(tmax)}°</text><text x="2" y="${yt(tmin)+4}">${Math.round(tmin)}°</text><text x="${w-2}" y="${yp(pmax)+4}" text-anchor="end">${pmax}</text><text x="${w-2}" y="${h-pb}" text-anchor="end">0 mm</text></svg>`;
  return g}

function card(){
  const i=sel??L.findIndex(l=>RG[l.r].name==='Cradle lands'),l=L[i],s=S[l.k];
  let h=`<h3>${esc(l.k)} <span class="rgn">${esc(RG[l.r].name)}</span></h3><p class="held">${esc(l.desc)}. About ${Math.round(l.a/100)*100} km².</p>`;
  if(mode==='provinces'){const q=PL[l.k];if(q){const u=PU[q[0]];
    h+=`<dl class="kv"><dt>Unit</dt><dd><b>${esc(u.n)}</b></dd><dt>Kind</dt><dd>${esc(PV.types[u.t]||u.t)}</dd><dt>Member of</dt><dd>${esc(u.m)}</dd><dt>Size</dt><dd>${u.lc} base land${u.lc>1?'s':''}, about ${u.a.toLocaleString('en')} km²</dd><dt>People</dt><dd>About ${u.pop.toFixed(1)} million (draft estimate)</dd>${q[1]?`<dt>Hima</dt><dd>This land is part of the ${esc(q[1])}</dd>`:u.h?`<dt>Hima</dt><dd>${esc(u.h)}</dd>`:''}</dl>`}
    else h+='<p class="held">Not in the province draft.</p>'}
  else if(mode==='history'){const c=cell(i,era);
    h+=`<p class="held"><b>${esc(c.t==='(empty)'?'No settled people':c.t)}</b> in ${esc(E[era])}</p>
    <div class="strip" style="--n:${E.length}">${C[i].map((x,j)=>`<i data-e="${j}" class="${j===era?'on':''}" title="${esc(E[j])}" style="background:${P[T[x].p[0]].c}"></i>`).join('')}</div>
    <div class="tl">${C[i].map((x,j)=>`<div class="${j===era?'on':''}"><em>${esc(E[j])}</em><span>${esc(T[x].t)}</span></div>`).join('')}</div>`}
  else if(s){
    const warm=Math.max(...s.t),cold=Math.min(...s.t),yr=s.p.reduce((a,b)=>a+b,0);
    h+=`<dl class="kv"><dt>Climate</dt><dd>${esc(s.kop||'')}${KN[s.kop]?' · '+esc(KN[s.kop]):''}</dd><dt>Vegetation</dt><dd>${esc(s.bio||'')}</dd><dt>Height</dt><dd>${s.emean} m on average, up to ${s.emax} m</dd><dt>Temperature</dt><dd>${warm.toFixed(1)}°C warmest month, ${cold.toFixed(1)}°C coldest</dd><dt>Rain</dt><dd>${yr} mm a year</dd><dt>Snow</dt><dd>${s.perm>0.05?`Snow all year on ${Math.round(s.perm*100)}% of it`:s.snow_months>=0.5?`About ${s.snow_months.toFixed(1)} months under snow`:(s.occ||[]).some(v=>v>0.2)?`Snow falls some winter days (${(s.occ||[]).filter(v=>v>0.2).length} months), but rarely stays`:'Snow is very rare'}</dd></dl>`;
    h+=climograph(s);
    h+=`<div class="snowrow" title="Share of the land under snow each month">${s.snow.map((v,j)=>{const o=(s.occ||[])[j]||0;return `<i title="${MONL[j]}: ${Math.round(v*100)}% under snow${o>0.02?`, snowfall on some days over ${Math.round(o*100)}%`:''}" style="background:${v>0.02?`rgba(120,170,220,${(0.15+0.85*v).toFixed(2)})`:o>0.02?`rgba(160,145,215,${(0.15+0.7*o).toFixed(2)})`:''}"></i>`}).join('')}</div><p class="note" style="margin:0">Bars: rain. Line: temperature. Row: blue months have lying snow, lilac months have passing snowfalls.</p>`}
  else h+='<p class="held">No climate grid for this land yet.</p>';
  $('card').innerHTML=h}

function step(d){if(mode==='history')era=Math.max(0,Math.min(E.length-1,era+d));else if(MONTHLY.has(mode))mon=(mon+d+12)%12;else return;writeHash();steps();draw()}
$('modes').addEventListener('click',e=>{const b=e.target.closest('button[data-m]');if(!b)return;mode=b.dataset.m;hl=null;writeHash();steps();draw()});
$('steps').addEventListener('click',e=>{const b=e.target.closest('button[data-s]');if(!b)return;if(mode==='history')era=+b.dataset.s;else mon=+b.dataset.s;writeHash();steps();draw()});
$('prev').onclick=()=>step(-1);$('next').onclick=()=>step(1);
addEventListener('keydown',e=>{if(e.target.closest('input,textarea'))return;if(e.key==='ArrowLeft')step(-1);if(e.key==='ArrowRight')step(1)});
svg.addEventListener('click',e=>{const s=e.target.closest('path.rg');if(s){sel=+s.dataset.i;draw()}});
$('chips').addEventListener('click',e=>{const b=e.target.closest('button[data-k]');if(b){hl=hl===b.dataset.k?null:b.dataset.k;draw()}});
$('card').addEventListener('click',e=>{const t=e.target.closest('[data-e]');if(t){era=+t.dataset.e;writeHash();steps();draw()}});
$('tab').addEventListener('click',e=>{const tu=e.target.closest('tr[data-u]');if(tu){const ui=+tu.dataset.u;sel=L.reduce((b,l,i)=>(PL[l.k]||[])[0]===ui&&(b<0||l.a>L[b].a)?i:b,-1);hl=null;draw();$('mapbox').scrollIntoView({block:'nearest'});return}
  const t=e.target.closest('tr[data-r]');if(t){const ri=+t.dataset.r;sel=L.reduce((b,l,i)=>l.r===ri&&(b<0||l.a>L[b].a)?i:b,-1);hl=null;draw();$('mapbox').scrollIntoView({block:'nearest'})}});
addEventListener('hashchange',()=>{readHash();steps();draw()});
new ResizeObserver(labels).observe(svg);
steps();draw();
})();
