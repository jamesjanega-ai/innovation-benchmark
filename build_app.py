"""Build the benchmark page from the finished CSV (never from working data).
Usage: python build_app.py <csv> <out_html> <params_json>"""
import sys, json, csv
csv_path, out, params = sys.argv[1], sys.argv[2], json.loads(sys.argv[3])
raw = open(csv_path, encoding='utf-8').read()
html = r'''<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Innovation Economics benchmark explorer</title>
<style>
.viz-root{color-scheme:light;--surface-1:#ffffff;--surface-2:#f5f5f4;--border:#dcdcdc;--grid:#ececec;--text-primary:#191919;--text-secondary:#666666;
--s1:#257de0;--s2:#f47230;--s3:#00b894;--peer:#9a9a9a;--warn:#b45309}
@media (prefers-color-scheme: dark){:root:where(:not([data-theme="light"])) .viz-root{color-scheme:dark;--surface-1:#191919;--surface-2:#232323;--border:#3a3a3a;--grid:#2a2a2a;--text-primary:#efefef;--text-secondary:#9c9c9c;--s1:#338ced;--s2:#e76624;--s3:#00a888;--peer:#7a7a7a;--warn:#f59e0b}}
:root[data-theme="dark"] .viz-root{color-scheme:dark;--surface-1:#191919;--surface-2:#232323;--border:#3a3a3a;--grid:#2a2a2a;--text-primary:#efefef;--text-secondary:#9c9c9c;--s1:#338ced;--s2:#e76624;--s3:#00a888;--peer:#7a7a7a;--warn:#f59e0b}
*{box-sizing:border-box}body{margin:0}
.viz-root{background:var(--surface-1);color:var(--text-primary);font:14px/1.45 system-ui,-apple-system,Segoe UI,sans-serif;padding:16px;min-height:100vh}
h1{font-size:20px;margin:0 0 4px}h2{font-size:16px;margin:0 0 8px}.sub{color:var(--text-secondary);font-size:12px}
.bar{display:flex;flex-wrap:wrap;gap:8px;align-items:end;padding:10px;background:var(--surface-2);border:1px solid var(--border);border-radius:8px;margin:12px 0}
.bar label,.bar .fld{display:flex;flex-direction:column;font-size:11px;color:var(--text-secondary)}
select,input,button{font:inherit;font-size:13px;color:var(--text-primary);background:var(--surface-1);border:1px solid var(--border);border-radius:6px;padding:4px 6px;max-width:180px}
button{cursor:pointer}.switch{display:flex;gap:0}.switch button{border-radius:0}.switch button:first-child{border-radius:6px 0 0 6px}.switch button:last-child{border-radius:0 6px 6px 0}
.switch button[aria-pressed="true"]{background:var(--text-primary);color:var(--surface-1)}
.grid{display:grid;grid-template-columns:minmax(0,2fr) minmax(0,1fr);gap:16px}
.card{border:1px solid var(--border);border-radius:8px;padding:12px;background:var(--surface-1);min-width:0}
.full{grid-column:1/-1}
svg{width:100%;height:auto;display:block;overflow:visible}svg text{fill:var(--text-secondary);font-size:11px}
.legend{font-size:12px;color:var(--text-secondary)}.legend svg{width:16px;height:16px;flex:none;display:inline-block}.legend>div{display:flex;gap:6px;align-items:center;margin:3px 0}#cov{display:block}#coverage{display:block}.chip{white-space:normal}
.note{font-size:12px;color:var(--text-secondary);margin-top:6px}
#tip{position:fixed;pointer-events:none;background:var(--surface-1);border:1px solid var(--border);border-radius:6px;padding:6px 8px;font-size:12px;display:none;z-index:20;max-width:360px;line-height:1.4;box-shadow:0 2px 8px rgba(0,0,0,.15)}
table{border-collapse:collapse;width:100%;font-size:12px}th,td{padding:4px 6px;border-bottom:1px solid var(--grid);text-align:left;white-space:nowrap}
th{cursor:pointer;position:sticky;top:0;background:var(--surface-2)}td.n,th.n{text-align:right;font-variant-numeric:tabular-nums}
.tablewrap{max-height:420px;overflow:auto}.h2wrap{max-height:760px;overflow:auto}
.ms{position:relative}.ms summary{list-style:none;cursor:pointer;font-size:13px;color:var(--text-primary);background:var(--surface-1);border:1px solid var(--border);border-radius:6px;padding:4px 22px 4px 6px;min-width:120px;max-width:200px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;position:relative}
.ms summary::-webkit-details-marker{display:none}.ms summary::after{content:"▾";position:absolute;right:6px}
.ms[open] summary{border-color:var(--s1)}
.msbox{position:absolute;top:100%;left:0;z-index:30;background:var(--surface-1);border:1px solid var(--border);border-radius:6px;padding:6px;min-width:240px;max-height:300px;overflow:auto;box-shadow:0 4px 12px rgba(0,0,0,.18)}
.msbox label{flex-direction:row;gap:6px;align-items:center;font-size:13px;color:var(--text-primary);padding:3px 2px;cursor:pointer;white-space:nowrap}
.msbox input{padding:0;margin:0;width:16px;height:16px}.mshint{font-size:11px;color:var(--text-secondary);padding:2px 2px 6px;white-space:nowrap}
.tk{color:var(--text-secondary);font-size:11px}.as{display:inline-block;margin-top:4px}
.quad{font-size:12px;font-weight:600;letter-spacing:.02em}.quadsub{font-size:10px}
#panel{display:none}#panel .kv{display:grid;grid-template-columns:repeat(auto-fill,minmax(160px,1fr));gap:4px 12px;font-size:12px}
.chip{display:inline-block;border:1px solid var(--border);border-radius:10px;padding:0 6px;font-size:11px;margin-right:4px}
footer{margin-top:20px;font-size:12px;color:var(--text-secondary);border-top:1px solid var(--border);padding-top:10px}
a{color:var(--s1)}
@media (max-width:820px){.bar{position:static}.grid{grid-template-columns:1fr}.viz-root{padding:8px}select,input{max-width:150px}}
</style></head>
<body><div class="viz-root" id="root">
<h1>Innovation Economics benchmark explorer</h1>
<div class="sub" id="subtitle"></div>
<div class="bar" role="group" aria-label="Filters">
<div class="fld">Company tier<span class="switch" id="tierbtns" title="Click: show one tier. Ctrl/Cmd/Shift+click: add or remove tiers."><button data-t="High Performer" aria-pressed="false">High</button><button data-t="Middle Performer" aria-pressed="false">Middle</button><button data-t="Low Performer" aria-pressed="false">Low</button></span><details class="ms" id="f_tier" style="display:none"><summary>All</summary><div class="msbox"></div></details></div>
<label>Peers<button id="peerbtn" aria-pressed="false" disabled title="Select a benchmarked company on the chart first">Show peers</button></label>
<div class="fld">Sector<details class="ms" id="f_sector"><summary>All</summary><div class="msbox"></div></details></div>
<div class="fld">Industry<details class="ms" id="f_industry"><summary>All</summary><div class="msbox"></div></details></div>
<label>&nbsp;<button id="f_clear">Clear filters</button></label>
<label>Role<select id="f_role"></select></label>
<label>Fiscal year<select id="f_year"></select></label>
<label>Ticker search<input id="f_q" placeholder="e.g. SLB" size="8"></label>
<label>Peer set<span class="switch"><button id="sw_ind" aria-pressed="true">Industry</button><button id="sw_pp" aria-pressed="false">Pure-play</button></span></label>
<label>Theme<button id="theme">Toggle light/dark</button></label>
<label>Load CSV<input type="file" id="loadcsv" accept=".csv"></label>
</div>
<div class="grid">
<div class="card"><h2>H1: margin index vs R&amp;D intensity index</h2>
<svg id="bubble" viewBox="0 0 640 470" role="img" aria-label="Bubble chart of margin index against R&D intensity index"></svg>
<div class="note">An index moves when the company moves or when its peers move.</div>
<div class="note" id="bubble_count"></div></div>
<div class="card legend" id="legend"><h2>How to read it</h2>
<div><svg width="16" height="16"><circle cx="8" cy="8" r="6" fill="var(--s1)"/></svg>Bubble: one company in the chosen year. Area = value metric (US$ m).</div>
<div><svg width="16" height="16"><circle cx="8" cy="8" r="3" fill="var(--text-secondary)"/></svg>Small dots: a selected company's earlier years.</div>
<div><svg width="16" height="16"><line x1="1" y1="8" x2="15" y2="8" stroke="var(--text-secondary)" stroke-width="2"/></svg>Line: the selected company's path, in date order.</div>
<div><svg width="16" height="16"><line x1="1" y1="8" x2="15" y2="8" stroke="var(--text-secondary)" stroke-dasharray="3 3"/></svg>Dashed lines: peer median (100).</div>
<div><svg width="16" height="16"><path d="M8 2 L14 8 L8 14" fill="none" stroke="var(--text-primary)" stroke-width="2"/></svg>Arrow at edge: value pinned (X &gt; 250 or Y &gt; 400); hover for the true value.</div>
<h2 style="margin-top:10px">Tier</h2>
<div><svg width="16" height="16"><circle cx="8" cy="8" r="6" fill="var(--s1)"/></svg>High Performer (circle)</div>
<div><svg width="16" height="16"><rect x="2" y="2" width="12" height="12" fill="var(--s2)"/></svg>Middle Performer (square)</div>
<div><svg width="16" height="16"><path d="M8 1 L15 14 L1 14 Z" fill="var(--s3)"/></svg>Low Performer (triangle)</div>
<div><svg width="16" height="16"><path d="M8 1 L15 8 L8 15 L1 8 Z" fill="var(--peer)"/></svg>Peer, no tier (diamond)</div>
<h2 style="margin-top:10px">Quadrants</h2>
<div><span><b>Innovation Leaders</b> (top right): margin and R&amp;D intensity both above the peer median.</span></div>
<div><span><b>Bold Builders</b> (top left): R&amp;D above the median, margin below it.</span></div>
<div><span><b>Efficient Compounders</b> (lower right): margin above the median, R&amp;D below it.</span></div>
<div><span><b>Turnaround Watch</b> (lower left): both below the median.</span></div>
<p class="note">Each index compares a company with its own industry's peers, so bubbles from different industries share one chart.</p>
<p class="note">Hover text is generated from the benchmark numbers and the 10-K read by fixed rules. It describes companies and gives no advice.</p>
<p class="note">Click any company to open its panel. Click empty space to clear. Companies with no R&amp;D sit in the strip below the chart, on the same X axis. Strip tickers are labelled when 60 or fewer companies are in the filter; hover any mark for its name.</p>
<div id="coverage"><h2>Coverage</h2><div id="cov"></div></div>
</div>
<div class="card"><h2>H2 yield: new revenue per dollar of growth investment</h2><div class="h2wrap"><svg id="h2" viewBox="0 0 640 300" role="img" aria-label="H2 yield by company"></svg></div>
<div class="note">Tick = peer median. Number = percentile among peers with a yield. Latest fiscal year only.</div></div>
<div class="card"><h2>Tier comparison (targets)</h2><svg id="tiers" viewBox="0 0 320 520" role="img" aria-label="Tier comparison"></svg></div>
<div class="card full" id="panel"></div>
<div class="card full"><h2>Data <span class="sub" id="tcount"></span></h2>
<button id="dl_f">Download filtered CSV</button> <button id="dl_a">Download full CSV</button>
<div class="tablewrap"><table id="tbl"></table></div></div>
</div>
<footer id="footer"></footer>
<div id="tip"></div>
</div>
<script id="csvdata" type="text/plain">__CSV64__</script>
<script>
const PARAMS = __PARAMS__;
let RAW = new TextDecoder().decode(Uint8Array.from(atob(document.getElementById('csvdata').textContent.trim()),c=>c.charCodeAt(0)));
function parseCSV(t){const rows=[];let r=[],f='',q=false;for(let i=0;i<t.length;i++){const c=t[i];if(q){if(c=='"'){if(t[i+1]=='"'){f+='"';i++}else q=false}else f+=c}else if(c=='"')q=true;else if(c==','){r.push(f);f=''}else if(c=='\n'){r.push(f);rows.push(r);r=[];f=''}else if(c!='\r')f+=c}
 if(f!==''||r.length){r.push(f);rows.push(r)}const h=rows.shift();return {cols:h,rows:rows.filter(x=>x.length==h.length).map(x=>Object.fromEntries(h.map((k,i)=>[k,x[i]])))}}
let D=parseCSV(RAW);
const num=v=>(v===''||v==null||isNaN(+v))?null:+v;
const $=id=>document.getElementById(id);
const S={set:'industry',sel:null,anchor:null,peers:false,sort:null,dir:1};
const TIERS=['High Performer','Middle Performer','Low Performer'];
const tierVar=t=>t=='High Performer'?'var(--s1)':t=='Middle Performer'?'var(--s2)':t=='Low Performer'?'var(--s3)':'var(--peer)';
function shape(t,x,y,r,attrs){const a=attrs||'';if(t=='High Performer')return `<circle cx="${x}" cy="${y}" r="${r}" ${a}/>`;
 if(t=='Middle Performer'){const s=r*1.6;return `<rect x="${x-s/2}" y="${y-s/2}" width="${s}" height="${s}" ${a}/>`}
 if(t=='Low Performer'){const s=r*1.25;return `<path d="M${x} ${y-s} L${x+s} ${y+s*0.8} L${x-s} ${y+s*0.8} Z" ${a}/>`}
 const s=r*1.2;return `<path d="M${x} ${y-s} L${x+s} ${y} L${x} ${y+s} L${x-s} ${y} Z" ${a}/>`}
function opts(id,vals,all){const el=$(id),cur=el.value;el.innerHTML=(all?`<option value="">${all}</option>`:'')+vals.map(v=>`<option>${v}</option>`).join('');if([...el.options].some(o=>o.value==cur))el.value=cur}
const PEER='Peer (no tier)';
function msVals(id){return [...$(id).querySelectorAll('input:checked')].map(i=>i.value)}
function msFill(id,vals){const keep=new Set(msVals(id));$(id).querySelector('.msbox').innerHTML='<div class="mshint">Tick boxes to combine. Click a name to show only that one.</div>'+vals.map(v=>`<label><input type="checkbox" value="${esc(v)}"${keep.has(v)?' checked':''}>${esc(v)}</label>`).join('');
 const after=()=>{if(id=='f_sector')fillIndustry();msSum(id);msSum('f_industry');render()};
 $(id).querySelectorAll('input').forEach(i=>i.onchange=after);
 if(id!='f_tier')$(id).querySelectorAll('label').forEach(l=>{l.addEventListener('click',e=>{const inp=l.querySelector('input');if(!inp)return;e.preventDefault();e.stopPropagation();
  const multi=e.ctrlKey||e.metaKey||e.shiftKey||e.target===inp,cur=msVals(id),v=inp.value;let next;
  if(e.target===inp)next=cur;else if(multi)next=cur.includes(v)?cur.filter(x=>x!=v):[...cur,v];else next=(cur.length==1&&cur[0]==v)?[]:[v];
  setTimeout(()=>{$(id).querySelectorAll('input').forEach(i=>i.checked=next.includes(i.value));after();$(id).open=true},0)});
  l.addEventListener('contextmenu',e=>{if(!e.ctrlKey)return;e.preventDefault();const inp=l.querySelector('input'),cur=msVals(id),v=inp.value,next=cur.includes(v)?cur.filter(x=>x!=v):[...cur,v];$(id).querySelectorAll('input').forEach(i=>i.checked=next.includes(i.value));after();$(id).open=true})});msSum(id)}
function msSum(id){const v=msVals(id),n=$(id).querySelectorAll('input').length;$(id).querySelector('summary').textContent=!v.length?`All (${n})`:v.length<=2?v.join(', '):`${v.length} of ${n} selected`}
function fillIndustry(){const sec=msVals('f_sector');const inds=[...new Map(D.rows.filter(r=>!sec.length||sec.includes(r.sector)).map(r=>[r.industry,+r.industry_id])).entries()].sort((a,b)=>a[1]-b[1]).map(e=>e[0]);msFill('f_industry',inds)}
function initFilters(){const u=k=>[...new Set(D.rows.map(r=>r[k]).filter(v=>v!==''))].sort();
 msFill('f_tier',['High Performer','Middle Performer','Low Performer']);msFill('f_sector',u('sector'));fillIndustry();opts('f_role',u('role'),'All');
 const ys=u('fiscal_year').sort().reverse();const el=$('f_year'),cur=el.value;el.innerHTML='<option value="latest">Latest per company</option>'+ys.map(y=>`<option>${y}</option>`).join('');if(cur)el.value=cur;}
function peerOK(r){const a=S.anchor;if(!a||!S.peers||r.industry_id!=a.industry_id)return false;return S.set=='pp'?a.target_peers.split(',').includes(r.ticker):true}
function base(){const sec=msVals('f_sector'),ind=msVals('f_industry'),tier=msVals('f_tier'),role=$('f_role').value;const q=$('f_q').value.trim().toUpperCase();
 return D.rows.filter(r=>{if(sec.length&&!sec.includes(r.sector))return false;if(ind.length&&!ind.includes(r.industry))return false;
  if(q&&!(r.ticker.toUpperCase().includes(q)||r.company.toUpperCase().includes(q)))return false;if(role&&r.role!=role)return false;
  if(r.role=='peer')return role=='peer'?true:peerOK(r);
  return !tier.length||tier.includes(r.performance_tier)})}
function yearRows(rs){const y=$('f_year').value;if(y!=='latest')return rs.filter(r=>r.fiscal_year==y);const m={};for(const r of rs){const k=r.ticker+'|'+r.industry_id;if(!m[k]||r.fiscal_year>m[k].fiscal_year)m[k]=r}return Object.values(m)}
const XK=()=>S.set=='industry'?'x_index':'pp_x_index',YK=()=>S.set=='industry'?'y_index':'pp_y_index';
function tip(e,h){const t=$('tip');t.innerHTML=h;t.style.display='block';const w=t.offsetWidth;t.style.left=Math.min(e.clientX+12,innerWidth-w-8)+'px';const th=t.offsetHeight;t.style.top=Math.max(4,Math.min(e.clientY+12,innerHeight-th-8))+'px'}
function hideTip(){$('tip').style.display='none'}
function bindTips(svg){svg.querySelectorAll('[data-tip]').forEach(el=>{el.addEventListener('mousemove',e=>tip(e,el.dataset.tip));el.addEventListener('mouseleave',hideTip);el.addEventListener('click',ev=>{ev.stopPropagation();select(el.dataset.k)})})}
function select(k){S.sel=k;const r=D.rows.find(q=>q.ticker+'|'+q.industry_id==k);if(r&&r.role=='target')S.anchor=r;render()}
function esc(s){return String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]))}
function latestRow(r){return D.rows.filter(q=>q.ticker==r.ticker&&q.industry_id==r.industry_id).sort((a,b)=>b.fiscal_year-a.fiscal_year)[0]||r}
function band(v){return v>=115?'well above':v>=103?'above':v>97?'in line with':v>85?'below':'well below'}
function quadName(x,y){if(x==null)return null;if(y==null)return x>=100?'the high-margin side of the no-R&D group':'the low-margin side of the no-R&D group';return x>=100&&y>=100?'Innovation Leaders':x<100&&y>=100?'Bold Builders':x>=100?'Efficient Compounders':'Turnaround Watch'}
function assess(r){const x=num(r[XK()]),y=num(r[YK()]),l=latestRow(r),m=num(r.margin_pct);
 let h1=`H1: its margin of ${m!=null?m.toFixed(1)+'%':'n/a'} runs ${band(x)} the peer median`+(y!=null?`, and its R&D intensity of ${num(r.rnd_pct).toFixed(2)}% of revenue runs ${band(y)} it.`:', and it reports no R&D line.');
 let h2;const hp=num(l.h2_pctile),hy=num(l.h2_yield);
 if(hy!=null)h2=`H2: each dollar of growth investment returned $${hy.toFixed(2)} of new revenue over four years (percentile ${Math.round(hp)})`;
 else if(l.h2_status&&l.h2_status!='computed')h2=`H2: no yield is scored (${l.h2_status})`;else h2='H2: no yield is scored for its latest year';
 if(l.h2_named){const ini=l.h2_initiative.replace(/^split: A = /,'').split(' | B = ')[0].split(' (')[0];h2+=`; its lead bet, ${ini}, passes ${l.h2_tests_passed} of 5 disclosure tests`}
 const h3=l.h2_portfolio?` H3 is not scored yet; the filing also names ${l.h2_portfolio.split('; ').slice(0,2).join(' and ')}.`:' H3 is not scored yet.';
 const peers=D.rows.filter(q=>q.industry_id==r.industry_id&&q.fiscal_year==r.fiscal_year&&num(q.x_index)!=null);const rank=1+peers.filter(q=>num(q.x_index)>num(r.x_index)).length;
 const qn=quadName(x,y);let rel=qn?`Against peers it sits in ${qn}`:'It has no index against peers';
 if(num(r.x_index)!=null&&S.set=='industry')rel+=`, ranking ${rank} of ${peers.length} on margin in ${r.industry}`+(r.peer_basis&&r.peer_basis!='industry'?` (scored against the wider ${r.peer_basis.replace('_',' ')})`:'');
 return {h1,h2:h2+'.'+h3,rel:rel+'.'}}
function card(r,extra){const x=num(r[XK()]),y=num(r[YK()]),a=assess(r);
 return `<b>${esc(r.ticker)}</b> · ${esc(r.company)} · FY${r.fiscal_year}${r.description?'<br><span class="as">'+esc(r.description)+'</span>':''}<br><span class="tk">Y (R&amp;D index)</span> <b>${y!=null?y:'none'}</b> &nbsp; <span class="tk">X (margin index)</span> <b>${x!=null?x:'none'}</b> &nbsp; <span class="tk">Z (value metric)</span> <b>${r.z_usd_m!==''?'$'+Math.round(num(r.z_usd_m)).toLocaleString('en-US')+'m':'none'}</b>${extra||''}<br><span class="as">${esc(a.h1)} ${esc(a.h2)}</span><br><span class="as"><i>${esc(a.rel)}</i></span>`}
function drawBubble(rows,all){const W=640,H=470,L=50,R=20,T=14,B=110,PH=H-T-B;const X0=0,X1=250,Y0=0,Y1=400;
 const xs=v=>L+(Math.min(Math.max(v,X0),X1)-X0)/(X1-X0)*(W-L-R),ys=v=>T+PH-(Math.min(Math.max(v,Y0),Y1)-Y0)/(Y1-Y0)*PH;
 let s='';for(let v=0;v<=250;v+=50)s+=`<line x1="${xs(v)}" x2="${xs(v)}" y1="${T}" y2="${T+PH}" stroke="var(--grid)"/><text x="${xs(v)}" y="${T+PH+14}" text-anchor="middle">${v}</text>`;
 for(let v=0;v<=400;v+=100)s+=`<line x1="${L}" x2="${W-R}" y1="${ys(v)}" y2="${ys(v)}" stroke="var(--grid)"/><text x="${L-6}" y="${ys(v)+4}" text-anchor="end">${v}</text>`;
 s+=`<rect x="${xs(100)}" y="${T}" width="${W-R-xs(100)}" height="${ys(100)-T}" fill="var(--s3)" fill-opacity="0.10"/><rect x="${L}" y="${T}" width="${xs(100)-L}" height="${ys(100)-T}" fill="var(--s1)" fill-opacity="0.06"/><rect x="${xs(100)}" y="${ys(100)}" width="${W-R-xs(100)}" height="${T+PH-ys(100)}" fill="var(--s1)" fill-opacity="0.06"/>`;
 const Q=[[W-R-6,T+28,'end','Innovation Leaders','Premium margins, heavy R&D'],[L+6,T+28,'start','Bold Builders','Investing ahead of the payoff'],[W-R-6,T+PH-18,'end','Efficient Compounders','Premium margins, lean R&D'],[L+6,T+PH-18,'start','Turnaround Watch','Below peers on both']];
 for(const [qx,qy,an,t1,t2] of Q)s+=`<text class="quad" x="${qx}" y="${qy}" text-anchor="${an}" style="fill:var(--text-primary);font-size:12px;font-weight:600;opacity:.75">${t1}</text><text class="quadsub" x="${qx}" y="${qy+12}" text-anchor="${an}" style="font-size:10px">${t2}</text>`;
 s+=`<line x1="${xs(100)}" x2="${xs(100)}" y1="${T}" y2="${T+PH}" stroke="var(--text-secondary)" stroke-dasharray="4 4"/><text x="${xs(100)+4}" y="${T+PH-4}">peer median</text>`;
 s+=`<line x1="${L}" x2="${W-R}" y1="${ys(100)}" y2="${ys(100)}" stroke="var(--text-secondary)" stroke-dasharray="4 4"/><text x="${(xs(100)+W-R)/2}" y="${ys(100)-4}" text-anchor="middle">peer median</text>`;
 s+=`<text x="${(L+W-R)/2}" y="${T+PH+30}" text-anchor="middle">Margin index, X (peer median = 100)</text><text transform="translate(12 ${T+PH/2}) rotate(-90)" text-anchor="middle">R&amp;D intensity index, Y</text>`;
 const xk=XK(),yk=YK();const zmax=Math.max(1,...rows.map(r=>num(r.z_usd_m)||0));const rad=z=>4+Math.sqrt(Math.max(z,0)/zmax)*22;
 let plotted=0,strip=0,none=0;const SY=T+PH+62;s+=`<text x="${L}" y="${SY-16}">No R&amp;D reported (Y missing): same X axis</text><line x1="${L}" x2="${W-R}" y1="${SY}" y2="${SY}" stroke="var(--grid)"/>`;
 // trail
 if(S.sel){const tr=all.filter(r=>r.ticker+'|'+r.industry_id==S.sel&&num(r[xk])!=null&&num(r[yk])!=null).sort((a,b)=>a.fiscal_year-b.fiscal_year);
  if(tr.length){s+=`<polyline fill="none" stroke="var(--text-secondary)" stroke-width="2" points="${tr.map(r=>xs(num(r[xk]))+','+ys(num(r[yk]))).join(' ')}"/>`;
  tr.forEach((r,i)=>{s+=`<circle class="trail" cx="${xs(num(r[xk]))}" cy="${ys(num(r[yk]))}" r="3" fill="var(--text-secondary)" data-k="${r.ticker}|${r.industry_id}" data-tip="${esc(r.ticker+' FY'+r.fiscal_year+': X '+r[xk]+', Y '+r[yk])}"/>`;
   if(i==0||i==tr.length-1)s+=`<text class="trail-label" x="${xs(num(r[xk]))+6}" y="${ys(num(r[yk]))-6}" style="fill:var(--text-primary)">${r.fiscal_year}</text>`})}}
 const sorted=[...rows].sort((a,b)=>(num(b.z_usd_m)||0)-(num(a.z_usd_m)||0));
 for(const r of sorted){const x=num(r[xk]),y=num(r[yk]),k=r.ticker+'|'+r.industry_id,t=r.role=='target'?r.performance_tier:'';
  if(x==null){none++;continue}
  const pinX=x>250,pinY=y!=null&&y>400;const ttl=esc(card(r,pinX||pinY?'<br><b>Pinned to the chart edge; true values shown</b>':''));
  const cy=y==null?SY:ys(y),cx=xs(x),rr=y==null?6:rad(num(r.z_usd_m)||0);
  const op=S.sel&&S.sel!==k?0.35:0.85;
  s+=shape(t,cx,cy,rr,`class="mark ${y==null?'stripmark':'bubblemark'}" fill="${tierVar(t)}" fill-opacity="${op}" stroke="var(--surface-1)" stroke-width="2" data-k="${k}" data-tip="${ttl}"`);
  if(pinX)s+=`<path d="M${cx+rr+2} ${cy-5} L${cx+rr+8} ${cy} L${cx+rr+2} ${cy+5}" fill="none" stroke="var(--text-primary)" stroke-width="2"/>`;
  if(pinY)s+=`<path d="M${cx-5} ${cy-rr-2} L${cx} ${cy-rr-8} L${cx+5} ${cy-rr-2}" fill="none" stroke="var(--text-primary)" stroke-width="2"/>`;
  if(y!=null){plotted++;if(rr>12||S.sel==k)s+=`<text x="${cx}" y="${cy+4}" text-anchor="middle" style="fill:var(--text-primary);pointer-events:none">${r.ticker}</text>`}else{strip++;if(rows.length<=60||S.sel==k)s+=`<text x="${cx}" y="${SY+16+(strip%3)*11}" text-anchor="middle" style="font-size:9px">${r.ticker}</text>`}}
 $('bubble').innerHTML=s;bindTips($('bubble'));
 $('bubble_count').textContent=`${rows.length} rows: ${plotted} plotted, ${strip} in the no-R&D strip, ${none} with no ${S.set=='industry'?'margin index':'pure-play index'} (not drawn).`;
 $('bubble').dataset.plotted=plotted;$('bubble').dataset.strip=strip;$('bubble').dataset.none=none;}
function drawH2(rows){const lat=rows.filter(r=>r.h2_status!=='');const W=640,L=60,R=60,rowH=22;const H=Math.max(60,lat.length*rowH+30);$('h2').setAttribute('viewBox',`0 0 ${W} ${H}`);
 const vals=lat.map(r=>num(r.h2_yield)).filter(v=>v!=null).concat(lat.map(r=>num(r.peer_h2_yield)).filter(v=>v!=null));const mx=Math.max(1,...vals),mn=Math.min(0,...vals);
 const xs=v=>L+(v-mn)/(mx-mn)*(W-L-R);let s=`<line x1="${xs(0)}" x2="${xs(0)}" y1="4" y2="${H-20}" stroke="var(--text-secondary)"/>`;
 lat.sort((a,b)=>(num(b.h2_yield)??-1e9)-(num(a.h2_yield)??-1e9)).forEach((r,i)=>{const y=10+i*rowH,v=num(r.h2_yield),k=r.ticker+'|'+r.industry_id;
  s+=`<text x="${L-6}" y="${y+12}" text-anchor="end" style="fill:var(--text-primary)">${r.ticker}</text>`;
  if(v==null){s+=`<text x="${xs(0)+6}" y="${y+12}" class="h2reason" style="fill:var(--warn)">${esc(r.h2_status)}</text>`;return}
  const x0=xs(Math.min(0,v)),x1=xs(Math.max(0,v));const t=r.role=='target'?r.performance_tier:'';
  s+=`<rect class="h2bar" x="${x0}" y="${y+2}" width="${Math.max(1,x1-x0)}" height="14" rx="3" fill="${tierVar(t)}" data-k="${k}" data-tip="${esc(r.ticker+': H2 yield '+v+' (peer median '+r.peer_h2_yield+', n='+r.h2_peer_n+')')}"/>`;
  const pm=num(r.peer_h2_yield);if(pm!=null)s+=`<line x1="${xs(pm)}" x2="${xs(pm)}" y1="${y}" y2="${y+18}" stroke="var(--text-primary)" stroke-width="2"/>`;
  s+=`<text x="${Math.min(x1+6,W-R+4)}" y="${y+12}">${r.h2_pctile!==''?'p'+Math.round(num(r.h2_pctile)):''}</text>`});
 s+=`<text x="${xs(0)}" y="${H-6}" text-anchor="middle">0</text><text x="${W-R}" y="${H-6}" text-anchor="end">${mx.toFixed(1)}</text>`;
 $('h2').innerHTML=lat.length?s:'<text x="10" y="20">No H2 rows in this filter.</text>';bindTips($('h2'))}
function drawTiers(rows){const tg=rows.filter(r=>r.role=='target');const ms=[['x_index','Margin index X',[0,250]],['y_index','R&D index Y',[0,400]],['yield_pctile','Innovation yield percentile',[0,100]],['h2_pctile','H2 yield percentile',[0,100]]];
 let s='',y0=10;const L=70,W=310;for(const [k,lab,[a,b]] of ms){s+=`<text x="0" y="${y0+8}" style="fill:var(--text-primary);font-weight:600">${lab}</text>`;
  TIERS.forEach((t,i)=>{const y=y0+24+i*22;const vs=tg.filter(r=>r.performance_tier==t).map(r=>[num(r[k]),r]).filter(v=>v[0]!=null);
   s+=`<text x="0" y="${y+4}">${t.split(' ')[0]} (n=${vs.length})</text><line x1="${L}" x2="${W}" y1="${y}" y2="${y}" stroke="var(--grid)"/>`;
   const xs=v=>L+(Math.min(Math.max(v,a),b)-a)/(b-a)*(W-L);
   vs.forEach(([v,r])=>{s+=shape(t,xs(v),y,4,`fill="${tierVar(t)}" stroke="var(--surface-1)" stroke-width="1" data-k="${r.ticker}|${r.industry_id}" data-tip="${esc(r.ticker+': '+v)}"`)});
   if(vs.length){const sv=vs.map(v=>v[0]).sort((p,q)=>p-q),m=sv.length%2?sv[(sv.length-1)/2]:(sv[sv.length/2-1]+sv[sv.length/2])/2;s+=`<line x1="${xs(m)}" x2="${xs(m)}" y1="${y-8}" y2="${y+8}" stroke="var(--text-primary)" stroke-width="2"/>`}});
  s+=`<text x="${L}" y="${y0+24+3*22-4}">${a}</text><text x="${W}" y="${y0+24+3*22-4}" text-anchor="end">${b}</text>`;y0+=24+3*22+20}
 s+=`<text x="0" y="${y0}">Tick = tier median. Yields use the latest fiscal year.</text>`;$('tiers').setAttribute('viewBox','0 0 320 '+(y0+14));$('tiers').innerHTML=s;bindTips($('tiers'))}
function drawCoverage(rows){const co={};const ms={X:0,Y:0,'Innovation yield':0,'H2 yield':0,'H2 read':0};const seen=new Set();
 for(const r of D.rows.filter(r=>rows.some(q=>q.ticker==r.ticker&&q.industry_id==r.industry_id))){const k=r.ticker+'|'+r.industry_id;if(!seen.has(k)){seen.add(k);co[r.filer_status]=(co[r.filer_status]||0)+1}}
 const anyR=(k,f)=>new Set(D.rows.filter(r=>seen.has(r.ticker+'|'+r.industry_id)&&r[f]!=='').map(r=>r.ticker+'|'+r.industry_id)).size;
 ms.X=anyR('X','x_index');ms.Y=anyR('Y','y_index');ms['Innovation yield']=anyR('','yield_raw');ms['H2 yield']=anyR('','h2_yield');ms['H2 read']=anyR('','h2_named');
 $('cov').innerHTML=`<div class="note">${seen.size} companies in filter. Missing values are counted here, never drawn as zero.</div>`+Object.entries(co).map(([k,v])=>`<span class="chip">${k}: ${v}</span>`).join('')+'<div style="margin-top:6px">'+Object.entries(ms).map(([k,v])=>`<span class="chip">${k}: ${v}/${seen.size}</span>`).join('')+'</div>'}
const TCOLS=['ticker','company','industry','role','performance_tier','fiscal_year','revenue','value_metric','margin_pct','x_index','y_index','pp_x_index','pp_y_index','yield_pctile','h2_yield','h2_pctile','h2_status','x_conf','gaps'];
function drawTable(rows){let rs=[...rows];if(S.sort){const k=S.sort;rs.sort((a,b)=>{const x=num(a[k]),y=num(b[k]);if(x!=null&&y!=null)return (x-y)*S.dir;return String(a[k]).localeCompare(String(b[k]))*S.dir})}
 const isN=k=>!['ticker','company','industry','role','performance_tier','h2_status','x_conf','gaps'].includes(k);
 $('tbl').innerHTML='<thead><tr>'+TCOLS.map(k=>`<th class="${isN(k)?'n':''}" data-k="${k}">${k}${S.sort==k?(S.dir>0?' ▲':' ▼'):''}</th>`).join('')+'</tr></thead><tbody>'+rs.map(r=>`<tr data-k="${r.ticker}|${r.industry_id}">`+TCOLS.map(k=>`<td class="${isN(k)?'n':''}">${esc(r[k])}</td>`).join('')+'</tr>').join('')+'</tbody>';
 $('tbl').querySelectorAll('th').forEach(th=>th.onclick=()=>{S.dir=S.sort==th.dataset.k?-S.dir:1;S.sort=th.dataset.k;render()});
 $('tbl').querySelectorAll('tbody tr').forEach(tr=>tr.onclick=()=>select(tr.dataset.k));$('tcount').textContent=`${rows.length} rows`;$('tbl').dataset.count=rows.length}
function drawPanel(){const p=$('panel');if(!S.sel){p.style.display='none';return}const rs=D.rows.filter(r=>r.ticker+'|'+r.industry_id==S.sel).sort((a,b)=>a.fiscal_year-b.fiscal_year);if(!rs.length){p.style.display='none';return}
 const l=rs[rs.length-1];const li=['revenue','cost_of_revenue','value_metric','rnd','capex','dna','acquisitions','margin_pct','x_index','pp_x_index','rnd_pct','y_index','pp_y_index'];
 let h=`<h2>${esc(l.ticker)}: ${esc(l.company)} <span class="sub">${esc(l.industry)} · ${esc(l.role)}${l.performance_tier?' · '+esc(l.performance_tier):''} · ${esc(l.filer_status)}</span> <button id="closep">Close</button></h2>`;
 if(l.description)h+=`<p id="descr">${esc(l.description)} <span class="note">(source: ${esc(l.description_source)})</span></p>`;
 if(l.resolve_note)h+=`<div class="note">${esc(l.resolve_note)}</div>`;
 {const a=assess(l);h+=`<p id="assessment">${esc(a.h1)} ${esc(a.h2)} <i>${esc(a.rel)}</i></p>`}
 h+='<div class="tablewrap"><table><thead><tr><th>Line (US$ m / %)</th>'+rs.map(r=>`<th class="n">FY${r.fiscal_year}</th>`).join('')+'</tr></thead><tbody>'+li.map(k=>`<tr><td>${k}</td>`+rs.map(r=>`<td class="n">${esc(r[k])}</td>`).join('')+'</tr>').join('')+'</tbody></table></div>';
 h+='<div class="kv" style="margin-top:8px">'+['peer_basis','peer_n','y_method','yield_raw','peer_yield_raw','yield_spread','yield_pctile','h2_intensity_pct','peer_h2_intensity_pct','h2_yield','peer_h2_yield','h2_spread','h2_pctile','h2_status','h2_gaps','x_conf','y_conf','z_conf','yield_conf','h2_conf','h2_read_conf','source_steps','gaps'].map(k=>`<div><b>${k}</b>: ${esc(l[k]||'(empty)')}</div>`).join('')+'</div>';
 if(l.h2_named){h+=`<h2 style="margin-top:10px">H2 read: ${esc(l.h2_initiative)}</h2><div>`+['named','resourced','staged','sustained','prioritized'].map(k=>`<span class="chip">${k}: ${esc(l['h2_'+k])}</span>`).join('')+`</div><div class="note">Passed ${l.h2_tests_passed}, determined ${l.h2_tests_determined}, readers agreed on ${l.h2_read_agreement}/5. Distance: ${esc(l.h2_distance)}. Cross-check: ${esc(l.h2_cross_check)}.</div><div class="note">Focus: ${esc(l.h2_focus)}</div><div class="note">Portfolio: ${esc(l.h2_portfolio)}</div><div class="note">${esc(l.h2_evidence).split(' || ').join('<br>')}</div>`}
 if(l.filing_url)h+=`<p><a href="${esc(l.filing_url)}" target="_blank" rel="noopener">Open the FY${l.fiscal_year} ${esc(l.form)} on SEC EDGAR</a></p>`;
 p.innerHTML=h;p.style.display='block';$('closep').onclick=()=>{S.sel=null;S.anchor=null;S.peers=false;render()}}
function toCSV(cols,rows){const q=v=>/[",\n]/.test(v)?'"'+v.replace(/"/g,'""')+'"':v;return cols.join(',')+'\n'+rows.map(r=>cols.map(c=>q(r[c]??'')).join(',')).join('\n')+'\n'}
function dl(name,text){const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([text],{type:'text/csv'}));a.download=name;document.body.appendChild(a);a.click();a.remove()}
function syncBtns(){const tv=msVals('f_tier');document.querySelectorAll('#tierbtns button').forEach(b=>b.setAttribute('aria-pressed',tv.includes(b.dataset.t)?'true':'false'));
 const pb=$('peerbtn');pb.disabled=!S.anchor;pb.title=S.anchor?'Show or hide the peers of '+S.anchor.ticker:'Select a benchmarked company on the chart first';pb.setAttribute('aria-pressed',S.peers&&S.anchor?'true':'false');pb.textContent=S.peers&&S.anchor?'Hide peers':'Show peers'}
function render(){syncBtns();const all=base();const rows=yearRows(all);drawBubble(rows,all);drawH2(yearRows(all.filter(r=>r.h2_status!=='')));drawTiers(rows.map(r=>{const lat=all.filter(q=>q.ticker==r.ticker&&q.industry_id==r.industry_id&&q.h2_status!=='')[0];return lat?Object.assign({},r,{yield_pctile:lat.yield_pctile,h2_pctile:lat.h2_pctile}):r}));drawCoverage(rows);drawTable(rows);drawPanel();
 const yrs=[...new Set(D.rows.map(r=>r.fiscal_year))].sort();$('subtitle').textContent=`${new Set(D.rows.map(r=>r.ticker)).size} companies · fiscal years ${yrs[0]}–${yrs[yrs.length-1]} · run ${D.rows[0]?D.rows[0].run_date:''}`;
 $('footer').innerHTML=`Run date ${esc(D.rows[0]?D.rows[0].run_date:'')} · YEARS window FY${yrs[0]}–FY${yrs[yrs.length-1]} · Parameters: ${esc(Object.entries(PARAMS).map(([k,v])=>k+'='+v).join(', '))}<br>Source: SEC EDGAR annual reports<br>Not investment advice`}
['f_role','f_year'].forEach(id=>$(id).onchange=render);
document.querySelectorAll('#tierbtns button').forEach(b=>b.onclick=e=>{const t=b.dataset.t,cur=msVals('f_tier'),multi=e.ctrlKey||e.metaKey||e.shiftKey;let next;
 if(multi)next=cur.includes(t)?cur.filter(x=>x!=t):[...cur,t];else next=(cur.length==1&&cur[0]==t)?[]:[t];
 $('f_tier').querySelectorAll('input').forEach(i=>i.checked=next.includes(i.value));msSum('f_tier');render()});
document.querySelectorAll('#tierbtns button').forEach(b=>b.addEventListener('contextmenu',e=>{if(!e.ctrlKey)return;e.preventDefault();const t=b.dataset.t,cur=msVals('f_tier'),next=cur.includes(t)?cur.filter(x=>x!=t):[...cur,t];$('f_tier').querySelectorAll('input').forEach(i=>i.checked=next.includes(i.value));msSum('f_tier');render()}));
$('peerbtn').onclick=()=>{if(!S.anchor)return;S.peers=!S.peers;render()};
$('f_clear').onclick=()=>{S.sel=null;S.anchor=null;S.peers=false;document.querySelectorAll('.ms input').forEach(i=>i.checked=false);fillIndustry();['f_tier','f_sector'].forEach(msSum);$('f_role').value='';$('f_q').value='';render()};
document.addEventListener('click',e=>{document.querySelectorAll('.ms[open]').forEach(d=>{if(!d.contains(e.target))d.open=false})});$('f_q').oninput=render;
$('sw_ind').onclick=()=>{S.set='industry';$('sw_ind').setAttribute('aria-pressed','true');$('sw_pp').setAttribute('aria-pressed','false');render()};
$('sw_pp').onclick=()=>{S.set='pp';$('sw_pp').setAttribute('aria-pressed','true');$('sw_ind').setAttribute('aria-pressed','false');render()};
$('theme').onclick=()=>{const d=document.documentElement,cur=d.dataset.theme||(matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light');d.dataset.theme=cur=='dark'?'light':'dark'};
$('dl_a').onclick=()=>dl('innovation_benchmark.csv',RAW);$('dl_f').onclick=()=>dl('innovation_benchmark_filtered.csv',toCSV(D.cols,base()));
$('loadcsv').onchange=e=>{const f=e.target.files[0];if(!f)return;f.text().then(t=>{const n=parseCSV(t);if(n.cols.join()!==D.cols.join()){$('subtitle').textContent='Load CSV refused: columns differ from the benchmark CSV.';return}RAW=t;D=n;S.sel=null;initFilters();render()})};
document.getElementById('bubble').addEventListener('click',()=>{S.sel=null;render()});
initFilters();render();
// In a frame (Squarespace Code Block): tell the host page the height, so the frame fits.
(function(){if(window.parent===window)return;document.querySelectorAll('.viz-root').forEach(e=>e.style.minHeight='0');let last=0;const send=()=>{const h=document.documentElement.scrollHeight;if(Math.abs(h-last)>4){last=h;window.parent.postMessage({innoHeight:h},'*')}};
 new ResizeObserver(send).observe(document.body);addEventListener('load',send);setInterval(send,1500)})();
</script></body></html>'''
import base64
html = html.replace('__CSV64__', base64.b64encode(raw.encode('utf-8')).decode()).replace('__PARAMS__', json.dumps(params))
open(out, 'w', encoding='utf-8').write(html)
print('wrote', out, len(html))
