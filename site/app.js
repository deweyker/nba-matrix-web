'use strict';
const stats={
 pts:['Points','PTS',10,15,20,25,30,35,40],reb:['Rebonds','REB',3,5,7,10,12,15],
 ast:['Passes décisives','PAS',3,5,7,10,12],fg3m:['Paniers à 3 points','3PT',1,2,3,4,5],
 stl:['Interceptions','INT',1,2,3],blk:['Contres','CTR',1,2,3],
 dd2:['Double-double','DD',1],td3:['Triple-double','TD',1]
};
const $=id=>document.getElementById(id),keys=Object.keys(stats);
const esc=x=>String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;');
const norm=x=>x.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'');
const fmt=x=>x==null?'—':x.toLocaleString('fr-FR',{maximumFractionDigits:2});
const avg=a=>a.reduce((s,x)=>s+x,0)/a.length;
const pct=(v,t)=>v.length?Math.round(v.filter(x=>x>=t).length*100/v.length)+' %':'—';
function summary(v,t){
 const n=v.length;
 if(!n)return {values:Array(9).fill(null),streak:'—'};
 const a=v.slice().sort((x,y)=>x-y),m=avg(a),h=Math.floor(n/2);
 const i=v.findIndex(x=>x<t),run=i<0?n:i;
 const delta=h?avg(v.slice(0,h))-avg(v.slice(-h)):null;
 const sd=n>1?Math.sqrt(avg(v.map(x=>(x-m)**2))):null;
 return {values:[m,v.filter(x=>x>=t).length/n,run,(a[Math.floor((n-1)/2)]+a[h])/2,a.reduce((s,x)=>s+x,0),a[0],a[n-1],delta,sd],
 streak:(i<0?'≥ ':'')+run};
}
let data,people,rows,limit=30,n=10,key='pts',cut=20;
const time=x=>new Date(x).toLocaleString('fr-FR',{timeZone:'Europe/Paris',dateStyle:'short',timeStyle:'short'});
const date=x=>x.split('-').reverse().join('/');
function options(el,items,all){
 const prev=el.value;
 el.replaceChildren();
 if(all)el.add(new Option(all,''));
 for(const [id,name] of items)el.add(new Option(name,id));
 if(items.some(([id])=>id===prev))el.value=prev;
}
function init(d){
 data=d;
 const {meta:m,teams,names,current,games}=d;
 const map=new Map();
 function person(id,team){
  if(!map.has(id))map.set(id,{id,name:names[id]||'NBA #'+id,team:current[id]||team,games:[]});
  return map.get(id);
 }
 for(const [id,t] of Object.entries(current))person(id,t);
 for(const g of games)for(const r of g.rows)person(r.player_id,r.team_id).games.push({g,r});
 people=[...map.values()].sort((a,b)=>a.name.localeCompare(b.name));
 const latest=games[0];
 function freshness(){
 const old=Date.now()-Date.parse(m.fetched)>12*3600000;
 $('status').textContent=m.demo?'DÉMO · DONNÉES FICTIVES':old?'Actualisation en retard':'Contrôles réussis';
 if(old||m.demo)$('status').style.cssText='color:#ffc18a;background:#382319';
 }
 freshness();setInterval(freshness,60000);
 $('subtitle').textContent=Object.keys(current).length+' joueurs en effectif · '+Object.keys(teams).length+' équipes · '+games.length+' matchs intégrés';
 $('dates').textContent=`Collecte ${time(m.fetched)} · Génération ${time(m.generated)} · Dernier match ${date(latest.game_date)} (${teams[latest.away_team_id][0]} – ${teams[latest.home_team_id][0]}) · Effectifs du ${date(m.day)}`;
 $('source').textContent=`Calendrier ${m.calendar} · Effectifs ${m.roster} · Feuilles ${Object.entries(m.sources).map(([k,v])=>k+' '+v).join(' / ')} · ${m.missingNames} noms manquants`;
 options($('stat'),keys.map(k=>[k,stats[k][0]]));
 for(const id of ['team','conf','search','pool'])$(id).oninput=filter;
 for(const id of ['sort','player','full'])$(id).onchange=rank;
 $('stat').onchange=()=>{key=$('stat').value;cut=stats[key][key==='pts'?4:2];cuts();rank()};
 for(const [id,size] of [['five',5],['ten',10]])$(id).onclick=()=>{
 n=size;$('five').classList.toggle('active',n===5);$('ten').classList.toggle('active',n===10);rank()};
 $('close').onclick=()=>$('detail').close();
 $('more').onclick=()=>{limit+=30;render()};
 cuts();filter();
}
function cuts(){
 const box=$('cuts');box.innerHTML='<small>Seuil inclus</small>';
 const choices=stats[key].slice(2);
 for(const v of choices){
 const b=document.createElement('button');b.textContent=v+'+';b.className=cut===v?'active':'';
 b.onclick=()=>{cut=v;cuts();rank()};box.append(b);
 }
 if(choices.length>1){
 box.insertAdjacentHTML('beforeend','<small>ou</small><input type="number" id="custom" min="0" max="999" required placeholder="Autre" aria-label="Seuil personnalisé"><button id="apply">Appliquer</button>');
 if(!choices.includes(cut))$('custom').value=cut;
 $('apply').onclick=()=>{if($('custom').reportValidity()){cut=Number($('custom').value);cuts();rank()}};
 $('custom').onkeydown=e=>{if(e.key==='Enter')$('apply').click()};
 }
}
let group=[];
function filter(){
 const c=$('conf').value,q=norm($('search').value.trim());
 const clubs=Object.entries(data.teams).filter(([,v])=>!c||v[2]===c).map(([id,v])=>[id,v[1]]).sort((a,b)=>a[1].localeCompare(b[1]));
 options($('team'),clubs,'Toutes les équipes');
 group=people.filter(p=>(!c||data.teams[p.team][2]===c)&&(!$('team').value||p.team===$('team').value)&&($('pool').selectedIndex||data.current[p.id])&&norm(p.name+' '+p.id).includes(q));
 $('player').value='';options($('player'),group.map(p=>[p.id,p.name+' · '+data.teams[p.team][0]]),'Tous les joueurs');rank();
}
function rank(){
 const sort=$('sort').selectedIndex;
 rows=group.filter(p=>(!$('player').value||p.id===$('player').value)&&(!$('full').selectedIndex||p.games.length>=n)).map(p=>{
 const v=p.games.slice(0,n).map(x=>x.r[key]);return {p,v,...summary(v,cut)};
 }).sort((a,b)=>{
 const x=a.values[sort],y=b.values[sort];
 return (x==null)-(y==null)||(sort===8?x-y:y-x)||b.v.length-a.v.length;
 });
 limit=30;render();
}
function render(){
 $('title').textContent=stats[key][0]+' · '+rows.length+' joueur'+(rows.length===1?'':'s');
 $('legend').innerHTML=`M1 → M${n} · <span style="color:#71f4c8">≥ ${cut}</span> / <span style="color:#ffaf88">&lt; ${cut}</span> · Fréquences historiques`;
 const sort=$('sort').selectedIndex,ix=[1,2].includes(sort)?0:sort;
 $('list').innerHTML=rows.slice(0,limit).map(({p,v,values,streak},i)=>`<button class="row"><span class="rank">${i+1}</span><span class="who"><b>${esc(p.name)}</b><small>${data.teams[p.team][0]} · ${v.length}/${n} matchs</small></span><span class="strip">${Array.from({length:n},(_,j)=>`<span class="cell ${j>=v.length?'':v[j]>=cut?'hit':'miss'}">${v[j]??'–'}</span>`).join('')}</span><span><small>${ix===8?'Écart-type':$('sort').options[ix].text}</small><b>${fmt(values[ix])}</b></span><span><small>${cut}+ atteints</small><b>${pct(v,cut)}</b></span><span><small>Série</small><b>${streak}</b></span></button>`).join('')||'<p>Aucun joueur pour ces filtres.</p>';
 [...$('list').children].forEach((el,i)=>{if(rows[i])el.onclick=()=>show(rows[i])});
 $('more').hidden=rows.length<=limit;
}
function chart(v){
 const a=v.slice().reverse(),max=Math.max(...a,cut,1),y=x=>155-122*x/max;
 const x=i=>a.length===1?305:31+i*548/(a.length-1);
 return `<svg viewBox="0 0 610 190" role="img" aria-label="Évolution du plus ancien au plus récent"><line x1="10" x2="600" y1="${y(cut)}" y2="${y(cut)}" stroke="#f8a566" stroke-dasharray="6 5"/><polyline fill="none" stroke="#69b7ff" stroke-width="3" points="${a.map((z,i)=>x(i)+','+y(z)).join(' ')}"/>${a.map((z,i)=>`<circle cx="${x(i)}" cy="${y(z)}" r="6" fill="${z>=cut?'#54e4b7':'#ff9958'}"/><g text-anchor="middle" fill="#eee" font-size="18"><text x="${x(i)}" y="${y(z)-12}">${z}</text><text x="${x(i)}" y="184">M${a.length-i}</text></g>`).join('')}</svg>`;
}
function show({p,v,values:s,streak}){
 $('name').textContent=p.name+' · '+data.teams[p.team][0];
 const thresholds=[...new Set([...stats[key].slice(2),cut])].sort((a,b)=>a-b);
 $('body').innerHTML=`<small>ID NBA ${p.id} · ${stats[key][0]} · ${v.length} apparition(s) sur ${n}</small>`+(v.length?`
 <div class="kpis">${[['Total',s[4]],['Moyenne',s[0]],['Médiane',s[3]],['Min / Max',s[5]+' / '+s[6]],['Écart-type',s[8]],['Tendance',(s[7]>0?'+':'')+fmt(s[7])],['Série '+cut+'+',streak]].map(([l,z])=>`<div><small>${l}</small><b>${fmt(z)}</b></div>`).join('')}</div>
 ${chart(v)}<small>Du plus ancien au plus récent · Pointillés à ${cut} · Tendance en unités par match</small>
 <h3>Fréquences historiques</h3><div class="flex">${thresholds.map(t=>`<button class="${t===cut?'active':''}" data-cut="${t}">${t}+ · ${v.filter(x=>x>=t).length}/${v.length} · ${pct(v,t)}</button>`).join('')}</div>
 <h3>Feuilles de match</h3>${p.games.slice(0,n).map(({g,r},i)=>{
 const h=r.team_id===g.home_team_id,opp=data.teams[h?g.away_team_id:g.home_team_id][0],sec=Math.round(r.min*60);
 return `<div class="game"><span>M${i+1} · ${data.teams[r.team_id][0]} ${h?'c.':'@'} ${opp}<small>${date(g.game_date)} · ${h?g.scores.join('–'):g.scores.slice().reverse().join('–')} · ${Math.floor(sec/60)}:${String(sec%60).padStart(2,'0')} · ${g.source}</small></span>${keys.map(k=>`<span class="${k===key?r[k]>=cut?'hit':'miss':''}"><small>${stats[k][1]}</small>${r[k]}</span>`).join('')}</div>`;
 }).join('')}`:'<p>Aucune apparition enregistrée.</p>');
 document.querySelectorAll('[data-cut]').forEach(b=>b.onclick=()=>{cut=Number(b.dataset.cut);cuts();rank();show(rows.find(x=>x.p.id===p.id))});
 if(!$('detail').open){$('detail').showModal();$('detail').scrollTop=0}
}
if(typeof module!=='undefined')module.exports=summary;
else (window.fixture?Promise.resolve(window.fixture):fetch('./data.json',{cache:'no-store'}).then(r=>r.json())).then(init).catch(e=>{console.error(e);$('status').textContent='Données indisponibles · vérifier la collecte'});
