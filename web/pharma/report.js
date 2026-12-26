(() => {
'use strict';
const $ = id => document.getElementById(id);
const $$ = selector => [...$('procurement').querySelectorAll(selector)];
const data = window.PHARMA_DATA;
if (!data?.rounds) {
  $('error').textContent = 'Price records could not load. Keep data.js beside index.html and reload the report.';
  return;
}
const {sources, audit, products, rounds} = data;
const dates = Object.keys(rounds).sort();
const open = dates.pop();
const names = ['Cost impact', 'Rx volume', 'Price jump'];
const colors = ['#69efc4', '#abbfff', '#ffc286'];
const patterns = ['', '8 4', '2 5'];
const integer = n => n.toLocaleString('en-US');
const cash = (n, digits=2) => n.toLocaleString('en-US', {style:'currency',currency:'USD',minimumFractionDigits:digits,maximumFractionDigits:digits});
const percent = n => n == null ? 'N/A' : n.toFixed(2)+'%';
const dayText = day => new Date(day+'T00:00:00Z').toLocaleDateString('en-US',{month:'short',day:'numeric',timeZone:'UTC'});
const shift = (day, days) => new Date(Date.parse(day) + days*86400000).toISOString().slice(0,10);
const esc = value => String(value).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const unitPrice = ticks => cash(ticks/sources.ticksPerDollar, 5);
const unitTotal = sources.fillsPerRound * sources.unitsPerFill;
const events = {};
for (const [day, records] of Object.entries(rounds)) {
  events[day] = records.map(([ndc,base,price,later,...ranks]) => {
    const [name,form,rx] = products[ndc];
    const units = rx / audit.historical_scripts * unitTotal;
    const elevated = later != null && later * 100 >= (100 + sources.alertPercent) * base;
    const state = day === open ? 'Open' : later == null ? 'Unavailable' : elevated ? 'Elevated' : 'Below threshold';
    const impact = (price-base) * units / sources.ticksPerDollar;
    const amount = later == null ? null : elevated ? (later-base)*units/sources.ticksPerDollar : 0;
    return {day,ndc,name,form,rx,base,price,later,ranks,state,elevated,amount,impact,units,rise:(price/base-1)*100};
  });
}
const completed = dates.flatMap(day => events[day]);
const state = {day:null, limit:10, metric:'coverage', policy:0, mode:'completed', page:0};
const pageSize = 10;
let scored, visible, geometry;
const active = () => state.day ? events[state.day] : completed;
const showPeriod = () => state.day ? dayText(state.day)+', 2025' : 'All 12 rounds';
const selected = (e, i=state.policy) => e.ranks[i] <= state.limit;

// Accumulate one bucket per rank. Moving the cursor reads three prefix sums.
function simulate(records) {
  const pool = records.reduce((a,e) => a+(e.amount || 0), 0);
  return names.map((_,i) => {
    const bins = Array.from({length:31}, () => ({count:0, hits:0, priced:0, amount:0}));
    for (const event of records) {
      if (event.ranks[i]>30) continue;
      const bin = bins[event.ranks[i]];
      bin.count++;
      bin.hits += Number(event.elevated);
      bin.priced += Number(event.later != null);
      bin.amount += event.amount || 0;
    }
    for (let k=1;k<=30;k++) {
      const b=bins[k];
      for (const key of ['count','hits','priced','amount']) b[key] += bins[k-1][key];
      b.pool=pool;
      b.coverage = pool ? b.amount/pool*100 : null;
      b.hit = b.priced ? b.hits/b.priced*100 : null;
    }
    return bins;
  });
}

function lineSymbol(i) {
  return `<svg viewBox="0 0 22 14" aria-hidden="true"><path d="M1 7H21" fill="none" stroke="${colors[i]}" stroke-width="3" stroke-linecap="round" stroke-dasharray="${patterns[i]}"/></svg>`;
}
function drawChart() {
  const chart=$('curve'), width=chart.clientWidth, height=chart.clientHeight;
  if (!width || !height) return;
  const minX=width<460?36:46, maxX=width-17, bottom=height-28, top=19;
  const maxValue=Math.max(...scored.flatMap(bins => bins.slice(1).map(b=>b[state.metric])));
  const ceiling=state.metric==='hit' || maxValue>80 ? 100 : Math.max(10,Math.ceil(maxValue/10)*10);
  const x=k=>minX+(k-1)*(maxX-minX)/29;
  const y=value=>bottom-(bottom-top)*value/ceiling;
  geometry={x,y,width,minX,maxX,bottom,top};
  let ink='';
  const steps = ceiling % 50 === 0 ? 5 : ceiling % 40 === 0 ? 4 : ceiling % 30 === 0 ? 3 : 5;
  for (let step=0;step<=steps;step++){
    const label=ceiling*step/steps;
    ink+=`<path d="M${minX} ${y(label)}H${maxX}" stroke="${step?'#304f63':'#597081'}"/>
          <text x="${minX-9}" y="${y(label)+4}" text-anchor="end">${label}%</text>`;
  }
  for (const k of [1,5,10,15,20,25,30]){
    ink+=`<text data-axis="${k}" x="${x(k)}" y="${bottom+20}" text-anchor="middle">${k}</text>`;
  }
  scored.forEach((bins,i) => {
    const points = bins.slice(1).map((b,j)=>`${x(j+1)},${y(b[state.metric])}`).join(' ');
    if (i===0 && state.metric==='coverage'){
      ink+=`<defs><pattern id="area-hatch" width="7" height="7" patternUnits="userSpaceOnUse"><path d="M0 7 7 0" stroke="#69efc4" opacity=".19"/></pattern></defs>
      <polygon points="${minX},${bottom} ${points} ${maxX},${bottom}" fill="url(#area-hatch)"/>`;
    }
    ink+=`<polyline points="${points}" fill="none" stroke="${colors[i]}" stroke-width="${i===0?3.5:2.75}" stroke-linejoin="round" stroke-linecap="round" stroke-dasharray="${patterns[i]}"/>`;
  });
  $('plot').setAttribute('viewBox',`0 0 ${width} ${height}`);
  $('plot').innerHTML=ink+'<g id="cursor"></g>';
  drawCursor();
}
function drawCursor(){
  if(!geometry) return;
  const {x,y,top,bottom}=geometry;
  const k=state.limit, pos=x(k);
  $$('[data-axis]').forEach(t=>t.style.visibility=Math.abs(x(Number(t.dataset.axis))-pos)<26?'hidden':'visible');
  let txt=`<line x1="${pos}" y1="${top-5}" x2="${pos}" y2="${bottom+2}" stroke="#d3f1fb" stroke-dasharray="4 4"/>
           <rect x="${pos-16}" y="${bottom+3}" width="32" height="23" rx="5" fill="var(--accent)"/>
           <text x="${pos}" y="${bottom+20}" text-anchor="middle" class="marker">${k}</text>`;
  const nearby=[];
  scored.forEach((bins,i)=>{
    const v=y(bins[k][state.metric]);
    const same=nearby.filter(val=>Math.abs(val-v)<2).length;
    nearby.push(v);
    txt+=`<circle class="point" cx="${pos}" cy="${v}" r="${7-same*2}" fill="${colors[i]}"/>`;
  });
  $('cursor').innerHTML=txt;
}
function renderScores() {
  const {limit,metric}=state;
  const values=scored.map(bins=>bins[limit]);
  const [cost,volume,jump]=values;
  $('scope').textContent=showPeriod();
  $('checks').textContent=`${cost.count} review${cost.count===1?'':'s'} per rule`;
  $('scores').innerHTML=values.map((r,i)=>{
    const info=metric==='coverage' ? `${cash(r.amount)} of ${cash(r.pool)} covered` : `${r.hits} of ${r.priced} still elevated`;
    return `<button class="score" data-score="${i}" style="--tone:${colors[i]}" aria-label="Show calculation for ${names[i]}, ${percent(r[metric])}, ${info}">
            ${lineSymbol(i)}<strong>${names[i]}</strong><b>${percent(r[metric])}</b><small>${info}</small>
            <svg class="arrow" viewBox="0 0 16 16" aria-hidden="true"><path d="m5 3 5 5-5 5"/></svg></button>`;
  }).join('');
  $('description').textContent=metric==='coverage'
    ? 'Share of modeled extra cost covered 28 days later.'
    : 'Share of reviewed alerts still at least 5% above baseline four weeks later.';
  const numbers=values.map(r=>r[metric]);
  let message;
  const lead=numbers.indexOf(Math.max(...numbers));
  if (numbers.every(v=>v===numbers[0])) {
    message=active().length===1 ? 'One alert qualified. Every rule selected the same product.' : 'All three rules tied at this review limit.';
  } else if (metric==='coverage' && lead===0 && jump.amount>0 && cost.amount/jump.amount>1.1) {
    message=`Cost impact covered <b>${(cost.amount/jump.amount).toFixed(1)}×</b> as much extra cost as price jumps with the same workload.`;
  } else {
    const leaders=names.filter((_,i)=>numbers[i]===numbers[lead]);
    message=`<b>${leaders.join(' and ')}</b> ${leaders.length>1?'tie for':'has'} the highest ${metric==='hit'?'hit rate':'cost coverage'} at ${limit} slot${limit===1?'':'s'} per round.`;
    if(metric==='hit') message+=' This counts alerts regardless of dollar impact.';
  }
  $('verdict').innerHTML=message;
  $('curve').setAttribute('aria-valuenow',limit);
  $('slot-label').textContent=limit===1?'slot per round':'slots per round';
  $('curve').setAttribute('aria-valuetext',`${limit} ${$('slot-label').textContent}. ${names.map((n,i)=>n+' '+percent(numbers[i])).join(', ')}`);
  $('limit').value=limit;
  $('increase').disabled=limit===30;
  $('decrease').disabled=limit===1;
  $$('[data-limit]').forEach(b=>b.setAttribute('aria-pressed',Number(b.dataset.limit)===limit));
  $$('[data-metric]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.metric===metric));
}

function selectDay(day) {
  state.day=day;
  state.mode='completed';
  scored=simulate(active());
  $('all').setAttribute('aria-pressed',!day);
  $$('[data-day]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.day===day));
  $('round-context').textContent=day
    ? `${dayText(day)}, 2025 · ${integer(active().length)} qualifying alert${active().length===1?'':'s'}. The chart and table use this round.`
    : `${integer(completed.length)} alerts in 12 completed rounds. Choose a date to replay it.`;
  drawChart();
  renderScores();
  refreshList();
}
function buildDates() {
  const peak=Math.max(...dates.map(day=>events[day].length));
  $('dates').innerHTML=dates.map(day=>{
    const n=events[day].length;
    return `<button data-day="${day}" aria-label="${dayText(day)}, ${n} alerts" aria-pressed="false">
      <span>${integer(n)}</span><i style="height:${n/peak*49}px"></i>${dayText(day)}</button>`;
  }).join('');
  $$('[data-day]').forEach(button=>button.onclick=()=>selectDay(state.day===button.dataset.day?null:button.dataset.day));
  $('all').onclick=()=>selectDay(null);
}

function setLimit(value) {
  const limit=Math.max(1,Math.min(30,Math.round(Number(value)||state.limit)));
  $('limit').value=limit;
  if(limit===state.limit) return;
  state.limit=limit;
  drawCursor();
  renderScores();
  refreshList();
}
function bindChart() {
  const curve=$('curve');
  function pick(event) {
    const {minX,maxX}=geometry;
    const position=event.clientX-curve.getBoundingClientRect().left;
    setLimit(1+29*(position-minX)/(maxX-minX));
  }
  curve.onpointerdown=event=>{
    if(!event.isPrimary || event.button!==0) return;
    curve.setPointerCapture(event.pointerId);
    pick(event);
  };
  curve.onpointermove=event=>{if(curve.hasPointerCapture(event.pointerId)) pick(event);};
  curve.onkeydown=e=>{
    const key={ArrowLeft:-1,ArrowRight:1,ArrowDown:-1,ArrowUp:1,Home:-30,End:30,PageDown:-5,PageUp:5}[e.key];
    if (key) {e.preventDefault();setLimit(state.limit+key);}
  };
  $('decrease').onclick=()=>setLimit(state.limit-1);
  $('increase').onclick=()=>setLimit(state.limit+1);
  $('limit').onchange=e=>setLimit(e.target.value);
  $('limit').onkeydown=e=>{if(e.key==='Enter')setLimit(e.target.value);};
  $$('[data-limit]').forEach(button=>button.onclick=()=>setLimit(button.dataset.limit));
  $$('[data-metric]').forEach(button=>button.onclick=()=>{
    state.metric=button.dataset.metric;
    drawChart();
    renderScores();
  });
  new ResizeObserver(drawChart).observe(curve);
}

function showList(page) {
  const start=page*pageSize;
  state.page=page;
  const rows=visible.slice(start,start+pageSize);
  $('body').innerHTML=rows.map((e,i)=>`<tr data-row="${i+start}">
    <td>#${e.ranks[state.policy]}</td>
    <td><button aria-label="Price trace for ${esc(e.name)}, ${dayText(e.day)}">${esc(e.name)}</button><small>NDC ${e.ndc}</small></td>
    <td>${dayText(e.day)}</td><td>+${percent(e.rise)}</td><td>${cash(e.impact)}</td><td>${e.state}</td>
    <td><svg class="more" viewBox="0 0 18 18" aria-hidden="true"><path d="m6 3 6 6-6 6"/></svg></td>
  </tr>`).join('')||'<tr class="empty"><td colspan="7">No matching products. <button id="clear">Search all alerts in this period</button></td></tr>';
  $('count').textContent=rows.length ? `${integer(start+1)}–${integer(start+rows.length)} of ${integer(visible.length)} alerts` : '0 alerts';
  $('previous').disabled=page===0;
  $('next').disabled=start+pageSize>=visible.length;
  $('export').disabled=!visible.length;
}
function refreshList(){
  const isOpen=state.mode==='open';
  const basis=isOpen ? events[open] : active();
  const query=$('search').value.trim().toLowerCase();
  const all=$('subset').value==='all';
  const list=basis.filter(e=>all || selected(e));
  visible=list.filter(e=>!query || e.name.toLowerCase().includes(query) || e.ndc.includes(query));
  visible.sort((a,b)=>b.day.localeCompare(a.day) || a.ranks[state.policy]-b.ranks[state.policy]);
  const label=all ? 'all alerts' : `${state.limit} slot${state.limit===1?'':'s'} per round`;
  $('evidence-title').textContent=isOpen?'December 31 shortlist':'Ranked alerts';
  $('evidence-summary').textContent=isOpen
    ? `${label} · ${cash(list.reduce((s,e)=>s+e.impact,0))} total modeled impact. No follow-up in 2025.`
    : `${showPeriod()} · ${label}. Open a product to trace its price and ranks.`;
  $$('[data-mode]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.mode===state.mode));
  showList(0);
}
function download() {
  const columns=['date','ndc','product','prior_usd','unit_price_usd','rise_pct','impact_usd','outcome','follow_up_usd','cost_rank','volume_rank','jump_rank','ranking_rule','review_limit','selected'];
  const rows=visible.map(e=>[e.day,e.ndc,e.name,(e.base/100000).toFixed(5),(e.price/100000).toFixed(5),e.rise.toFixed(3),e.impact.toFixed(6),e.state,
    e.amount==null?'':e.amount.toFixed(6),...e.ranks,names[state.policy],state.limit,selected(e)]);
  const csv=[columns,...rows].map(row=>row.map(cell=>'"'+String(cell).replaceAll('"','""')+'"').join(',')).join('\r\n');
  const url=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8'}));
  const a=document.createElement('a');
  a.href=url;
  a.download='quote-review-'+(state.mode==='open'?open:state.day||'2025')+'.csv';
  a.click();
  setTimeout(()=>URL.revokeObjectURL(url),2000);
}

const facts = rows=>'<dl>'+rows.map(([key,val])=>`<div><dt>${key}</dt><dd>${val}</dd></div>`).join('')+'</dl>';
function dialog(title,content) {
  $('detail-title').textContent=title;
  $('detail-content').innerHTML=content;
  $('detail').showModal();
  $('detail').scrollTop=0;
}
function explain(i) {
  const row=scored[i][state.limit];
  const days=state.day?[state.day]:dates;
  const breakdown=days.map(day=>{
    const eventsForDay=events[day];
    const chosen=eventsForDay.filter(e=>selected(e,i));
    const total=items=>cash(items.reduce((sum,e)=>sum+(e.amount||0),0));
    return [dayText(day),state.metric==='coverage'
      ? `${total(chosen)} of ${total(eventsForDay)}`
      : `${chosen.filter(e=>e.elevated).length} of ${chosen.filter(e=>e.later!=null).length} elevated`];
  });
  dialog(names[i]+' calculation',`<p>${showPeriod()} · Up to ${state.limit} ${$('slot-label').textContent} · ${row.count} reviewed</p>
    <h3>${percent(row.coverage)} cost coverage</h3>
    <p>${cash(row.amount)} in modeled extra cost for selected alerts divided by ${cash(row.pool)} across all priced alerts. Only prices at least 5% above the original baseline at follow-up contribute.</p>
    <h3>${percent(row.hit)} hit rate</h3>
    <p>${row.hits} selected alerts remained elevated out of ${row.priced} with follow-up prices. The calculations use unrounded totals, so displayed amounts may differ by a cent.</p>
    <h3>${state.metric==='coverage'?'Selected cost and total cost':'Elevated and priced selections'} by date</h3>
    ${facts(breakdown)}
    <button id="inspect" class="btn inspect">Inspect selected alerts</button>`);
  $('inspect').onclick=()=>{
    $('detail').close();
    state.policy=i;
    $('policy').value=String(i);
    chooseMode('completed');
    $('evidence').focus({preventScroll:true});
    $('evidence').scrollIntoView();
  };
}
function trace(e) {
  const unitRank=data.rankChanges.find(row=>e.day===open && row.ndc===e.ndc);
  const underMix=unitRank ? `<p>With quantities weighted by reported units, this product moves from cost rank <strong>#${unitRank.impact_rank}</strong> to <strong>#${unitRank.unit_mix_rank}</strong>.</p>` : '';
  const follow=e.later==null ? (e.day===open ? 'The next observation falls outside 2025.' : 'The tracked NDC was missing at follow-up.') :
    `At ${unitPrice(e.later)}, the follow-up price was ${e.elevated?'at least':'less than'} 5% above the original baseline. This contributes ${cash(e.amount)} to the modeled cost pool.`;
  dialog(e.name,`<p>NDC ${e.ndc} · ${e.form} · ${dayText(e.day)}, 2025</p>
    <h3>Price per unit</h3>
    ${facts([[dayText(shift(e.day,-28))+' · Baseline',unitPrice(e.base)],[dayText(e.day)+' · Review',unitPrice(e.price)+' (+'+percent(e.rise)+')'],
      [dayText(shift(e.day,28))+' · Follow-up',e.later==null?e.state:unitPrice(e.later)]])}
    <h3>${cash(e.impact)} modeled impact on the review date</h3>
    <p>${integer(e.rx)} of ${integer(audit.historical_scripts)} prescriptions × ${integer(unitTotal)} units = ${e.units.toFixed(3)} modeled units. Multiply by the ${unitPrice(e.price-e.base)} increase per unit. Calculations use unrounded values.</p>
    <p>${follow}</p>
    <h3>Ranking among ${integer(events[e.day].length)} alerts</h3>
    ${facts(names.map((name,i)=>[name,`#${e.ranks[i]} · ${selected(e,i)?'Selected':'Outside limit'}`]))}
    <p>Each rule allows ${state.limit} ${$('slot-label').textContent}. Cost impact ranks modeled dollars, Rx volume ranks prescriptions, and price jump ranks percentage change.</p>${underMix}`);
}
function method(){
  dialog('Method & data',`<p>Replay a pharmacy buyer’s choice of which price increases to investigate. This historical scenario uses public aggregates and cannot establish negotiated savings.</p>
    <h3>How the comparison works</h3>
    <p>Every 28 days, flag price increases of at least 5% on the same 11-digit package code. Pick up to the chosen number of alerts under each rule. A lower NDC breaks ties. July had only one qualifying alert.</p>
    <p>Cost impact ranks the unit price increase multiplied by expected units. Rx volume ranks disclosed prescriptions. Price jump ranks percentage increases. Each round models 10,000 fills × 30 units, allocated by prescription share.</p>
    <p><strong>Cost coverage</strong> divides the selected modeled extra cost at follow-up by the total across qualifying alerts at follow-up. Only prices still at least 5% above the original baseline count. Totals pool dollars across dates.</p>
    <p><strong>Hit rate</strong> divides selected alerts still elevated by selected alerts with a known follow-up price. One alert lacks a follow-up price in the completed rounds. The 129 alerts on December 31 remain open.</p>
    <h3>What if volumes differ?</h3>
    <p>Redistributing the same 300,000 units per round using reported unit shares changes the cost pool. With ten slots, eight products remain on the December 31 shortlist. Check purchase orders, contracts and supplier eligibility before requesting quotes.</p>
    ${facts(data.unitMix.map(row=>[row.ranking,percent(Number(row.coverage_pct))]))}
    <h3>Source records</h3>
    ${facts([['2024 utilization rows',integer(audit.sdud_rows)],['Disclosed national rows',integer(audit.disclosed_rows)],['2025 price rows',integer(audit.nadac_rows)],['Fixed January descriptions',integer(audit.products)],['Missing package observations',integer(audit.absent_anchor_dates)]])}
    <p>Use only national utilization rows, exclude suppressed values and track the most prescribed package per January description. The revised utilization release postdates the replay. Follow-up compares the same package without filling gaps.</p>
    <p><a href="${sources['NADAC 2025']}" target="_blank" rel="noreferrer">CMS NADAC 2025</a> · <a href="${sources['SDUD 2024']}" target="_blank" rel="noreferrer">CMS SDUD 2024</a></p>`);
}

function chooseMode(mode) {
  state.mode=mode;
  $('search').value='';
  $('subset').value='selected';
  refreshList();
}
$('method').onclick=method;
$('scores').onclick=e=>{
  const button=e.target.closest('[data-score]');
  if(button) explain(Number(button.dataset.score));
};
$('latest').onclick=()=>{
  state.policy=0;
  $('policy').value='0';
  chooseMode('open');
  $('evidence').focus({preventScroll:true});
  $('evidence').scrollIntoView();
};
$$('[data-mode]').forEach(button=>button.onclick=()=>chooseMode(button.dataset.mode));
$('search').oninput=refreshList;
$('policy').onchange=e=>{state.policy=Number(e.target.value);refreshList();};
$('subset').onchange=refreshList;
$('body').onclick=e=>{
  const row=e.target.closest('[data-row]');
  if(row) trace(visible[Number(row.dataset.row)]);
  if(e.target.closest('#clear')){
    $('search').value='';$('subset').value='all';refreshList();$('search').focus();
  }
};
$('previous').onclick=()=>showList(state.page-1);
$('next').onclick=()=>showList(state.page+1);
$('export').onclick=download;
$('error').hidden=true;
$('report').hidden=false;
buildDates();
selectDay(null);
bindChart();
})();
