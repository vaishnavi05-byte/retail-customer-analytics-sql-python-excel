const $ = (s) => document.querySelector(s);
const esc = (v) => String(v ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const fmt = (n, digits = 0) => new Intl.NumberFormat('en-GB', {maximumFractionDigits:digits, minimumFractionDigits:digits}).format(n || 0);
const short = (n) => new Intl.NumberFormat('en-GB', {notation:'compact',maximumFractionDigits:2}).format(n || 0);
const pct = (n,d) => d ? `${fmt(n / d * 100,2)}%` : '—';
const sum = (rows,key) => rows.reduce((n,r) => n + (Number(r[key]) || 0),0);
const unpack = (data) => data.rows.map(row => Object.fromEntries(data.columns.map((k,i) => [k,row[i]])));
let config, data, orders = [], current = 'overview', selection = {}, tableState = {}, tableRows = [], tableColumns = [], tablePage = 0;
const money = n => `${config.unit} ${fmt(n / 100,2)}`;
const compactMoney = n => `${config.unit} ${short(n / 100)}`;
const icons = {overview:'<rect x="3" y="3" width="7" height="7"/><rect x="14" y="3" width="7" height="7"/><rect x="3" y="14" width="7" height="7"/><rect x="14" y="14" width="7" height="7"/>',leakage:'<path d="M3 4h18M5 4v9l7 7 7-7V4M8 9h8"/>',delivery:'<path d="M3 5h11v12H3zM14 9h4l3 4v4h-7M7 17v1M17 17v1"/><circle cx="7" cy="18" r="2"/><circle cx="17" cy="18" r="2"/>',customers:'<circle cx="9" cy="8" r="3"/><path d="M3 21v-3a6 6 0 0 1 12 0v3M16 5a3 3 0 0 1 0 6M21 21v-3a6 6 0 0 0-3-5"/>',cohorts:'<path d="M3 3h18v18H3zM3 9h18M3 15h18M9 3v18M15 3v18"/>',scenario:'<path d="M4 7h16M4 17h16"/><circle cx="9" cy="7" r="3"/><circle cx="15" cy="17" r="3"/>',states:'<path d="m3 6 6-3 6 3 6-3v15l-6 3-6-3-6 3zM9 3v15M15 6v15"/>',orders:'<path d="M4 3h16v18H4zM8 7h8M8 12h8M8 17h5"/>',method:'<path d="M3 4h7l2 2 2-2h7v16h-7l-2 2-2-2H3zM12 6v16"/>'};
const icon = name => `<svg viewBox="0 0 24 24" aria-hidden="true">${icons[name] || icons.overview}</svg>`;
function group(rows,key) { const m = new Map(); rows.forEach(r => {if(!m.has(r[key])) m.set(r[key],[]); m.get(r[key]).push(r)}); return [...m]; }
function selectField(key,label,values) {return `<label>${label}<select data-filter="${key}" aria-label="${label}"><option value="">All ${({Category:'categories',Country:'countries'}[label] || label.toLowerCase()+'s')}</option>${values.map(v=>`<option value="${esc(v)}" ${selection[key]===v?'selected':''}>${esc(v)}</option>`).join('')}</select></label>`}
function setFilters() {
  const active = config.kind !== 'retail' || ['overview','sales-rca'].includes(current);
  $('#filters').hidden = !active;
  if(!active) {$('#scope').textContent='Global customer view · December 2010 – November 2011'; return;}
  const fields = ['sales-rca','delivery-rca'].includes(current) ? [['region',config.kind === 'retail' ? 'Country' : 'State']] : config.kind === 'margin' ? [['month','Month'],['category','Category'],['channel','Channel'],['region','Region']] : config.kind === 'olist' ? [['year','Year'],['month','Month'],['region','State']] : [['month','Month'],['region','Country']];
  $('#filter-fields').innerHTML = fields.map(([k,label])=>selectField(k,label,[...new Set(orders.map(r=>r[k]))].sort())).join('');
  $('#filter-fields').querySelectorAll('select').forEach(el => el.addEventListener('change',()=>{selection[el.dataset.filter]=el.value;tablePage=0;renderContent();syncURL();}));
}
function filtered() {
  const scope = ['sales-rca','delivery-rca'].includes(current) ? {region:selection.region} : selection;
  return orders.filter(r=>Object.entries(scope).every(([k,v])=>!v || r[k]===v));
}
function syncURL() {const p = new URLSearchParams({view:current}); Object.entries(selection).filter(([,v])=>v).forEach(([k,v])=>p.set(k,v)); decisionState.write(p,current); history.replaceState(null,'',`${location.pathname}?${p}`)}
function navigate(view, updateURL=true) {
  current = config.views.some(v=>v.id===view) ? view : 'overview'; tablePage=0; tableState={};
  document.querySelectorAll('[data-view]').forEach(el=>{el.classList.toggle('active',el.dataset.view===current);el.setAttribute('aria-current',el.dataset.view===current?'page':'false')});
  const item = config.views.find(v=>v.id===current); $('#page-title').textContent=item.title; $('#page-subtitle').textContent=item.description;
  setFilters();renderContent();window.scrollTo({top:0});if(updateURL)syncURL();
}
function panel(title,sub,body,extra='') { return `<section class="panel ${extra}"><div class="panel-heading"><h2>${title}</h2><p>${sub}</p></div>${body}</section>`; }
function kpis(items) {return `<dl class="kpis">${items.map(([label,value,note,type])=>`<div class="${type || ''}"><dt>${label}</dt><dd>${value}</dd><span>${note}</span></div>`).join('')}</dl>`;}
function note(title,text,type='') {return `<aside class="insight ${type}"><strong>${title}</strong><p>${text}</p></aside>`;}
function lineChart(entries,formatter=compactMoney,xLabel='Month',description='Monthly trend') {
  if(!entries.length)return '<p class="empty">No data in this selection. Reset filters to start again.</p>';
  const W=760,H=260,L=72,R=24,T=24,B=46, values=entries.map(e=>e[1]), max=Math.max(...values,1), min=Math.min(...values,0), range=max-min || 1;
  const x=i=>L+i*(W-L-R)/Math.max(entries.length-1,1),y=v=>T+(max-v)/range*(H-T-B);
  const ticks=Array.from({length:4},(_,i)=>min+range*i/3);
  const labels=entries.map((e,i)=>i===0||i===entries.length-1||i%Math.max(1,Math.ceil(entries.length/5))===0 ? `<text x="${x(i)}" y="${H-14}" text-anchor="middle">${esc(e[0])}</text>`:'').join('');
  return `<div class="chart-wrap"><svg class="line-chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(description)}. Expand View chart data below for exact values.">${ticks.map(v=>`<line x1="${L}" y1="${y(v)}" x2="${W-R}" y2="${y(v)}"/><text x="${L-12}" y="${y(v)+4}" text-anchor="end">${esc(formatter(v))}</text>`).join('')}<path class="trend-line" d="${entries.map((e,i)=>`${i?'L':'M'}${x(i)},${y(e[1])}`).join(' ')}"/>${entries.map((e,i)=>`<circle cx="${x(i)}" cy="${y(e[1])}" r="4"><title>${esc(e[0])}: ${esc(formatter(e[1]))}</title></circle>`).join('')}${labels}</svg></div><details class="chart-data"><summary>View chart data</summary><table><thead><tr><th scope="col">${esc(xLabel)}</th><th scope="col">Value</th></tr></thead><tbody>${entries.map(([m,v])=>`<tr><td>${esc(m)}</td><td class="numeric">${esc(formatter===compactMoney?money(v):formatter(v))}</td></tr>`).join('')}</tbody></table></details>`;
}
function bars(entries,formatter=compactMoney,filterKey='',limit=8) {
  const sorted=entries.sort((a,b)=>b[1]-a[1]).slice(0,limit), max=Math.max(...sorted.map(e=>Math.abs(e[1])),1);
  if(!sorted.length)return '<p class="empty">No records match this selection. Reset filters to start again.</p>';
  return `<div class="bars">${sorted.map(([label,value,secondary])=>`<${filterKey?'button':'div'} ${filterKey?`type="button" data-bar="${esc(label)}" data-key="${filterKey}"`:''} class="bar-row"><span class="bar-label">${esc(label)}</span><span class="bar-track"><span class="bar-fill" style="width:${Math.max(Math.abs(value)/max*100,.4)}%"></span></span><span class="bar-value">${esc(formatter(value))}${secondary?`<small>${esc(secondary)}</small>`:''}</span></${filterKey?'button':'div'}>`).join('')}</div>`;
}
function dataTable(rows, columns, title, subtitle, defaultSort='') {
  tableRows=rows;tableColumns=columns;
  if(defaultSort&&!tableState.sort){tableState.sort=defaultSort;tableState.desc=true;}
  return panel(title,subtitle,`<div class="table-tools"><label class="search-label">Search table<input id="table-search" type="search" placeholder="Search these results" value="${esc(tableState.search || '')}"></label><button class="button secondary" id="download-csv" type="button">Export filtered CSV</button></div><div class="table-scroll"><table id="evidence-table"><thead><tr>${columns.map(c=>`<th scope="col" aria-sort="${tableState.sort===c.key?(tableState.desc?'descending':'ascending'):'none'}"><button data-sort="${c.key}">${esc(c.title)}<span aria-hidden="true">${tableState.sort===c.key?(tableState.desc?' ▾':' ▴'):' ↕'}</span></button></th>`).join('')}</tr></thead><tbody id="table-body"></tbody></table></div><div class="pagination"><span id="table-count" aria-live="polite"></span><div><button id="previous-page" class="button secondary" type="button">Previous</button><button id="next-page" class="button secondary" type="button">Next</button></div></div><div id="row-detail"></div>`,'full');
}
function getTableRows() {
  let rows=tableRows.filter(r=>!tableState.search || Object.values(r).join(' ').toLowerCase().includes(tableState.search.toLowerCase()));
  if(tableState.sort) rows.sort((a,b)=>{const av=a[tableState.sort],bv=b[tableState.sort];if(av==null||bv==null)return (av==null)-(bv==null);return (typeof av==='number'?av-bv:String(av).localeCompare(String(bv)))*(tableState.desc?-1:1)});
  return rows;
}
function paintTable() {
  if(!$('#table-body'))return;
  const rows=getTableRows(),start=tablePage*10;
  $('#table-body').innerHTML=rows.slice(start,start+10).map(r=>`<tr>${tableColumns.map(c=>`<td class="${c.numeric?'numeric':''}">${c.detail?`<button class="text-button" data-detail="${esc(r[c.key])}">${esc(r[c.key])}</button>`:esc(c.format?c.format(r[c.key]):r[c.key])}</td>`).join('')}</tr>`).join('') || `<tr><td colspan="${tableColumns.length}" class="empty">No matching records. Change your search or reset filters.</td></tr>`;
  $('#table-count').textContent = rows.length ? `${fmt(start+1)}–${fmt(Math.min(start+10,rows.length))} of ${fmt(rows.length)} records` : '0 records';
  $('#previous-page').disabled=tablePage===0;$('#next-page').disabled=start+10>=rows.length;
  $('#evidence-table').querySelectorAll('th').forEach(th=>{const k=th.querySelector('button').dataset.sort;th.setAttribute('aria-sort',tableState.sort===k?(tableState.desc?'descending':'ascending'):'none');th.querySelector('span').textContent=tableState.sort===k?(tableState.desc?' ▾':' ▴'):' ↕'});
  document.querySelectorAll('[data-detail]').forEach(b=>b.onclick=()=>{const r=tableRows.find(r=>String(r.id)===b.dataset.detail);$('#row-detail').innerHTML=`<div class="detail"><h3>${config.kind==='retail'?'Customer':'Order'} ${esc(r.id)}</h3><dl>${Object.entries(r).map(([k,v])=>`<div><dt>${esc(({scenario_base:'Return cost base',mature:'Return observation mature',eligible:'Delivery eligible',sales:'Positive / net sales',delivery_seconds:'Delivery duration'}[k] || k.replaceAll('_',' ')))}</dt><dd>${esc(['sales','contribution','exposure','credits','scenario_base'].includes(k)?money(v):['eligible','mature','late','returned'].includes(k)?(v?'Yes':'No'):k==='delivery_seconds'?fmt(v/86400,2)+' days':v)}</dd></div>`).join('')}</dl><button class="button secondary" id="close-detail">Close details</button></div>`;$('#close-detail').onclick=()=>$('#row-detail').replaceChildren();$('#row-detail').scrollIntoView({behavior:'smooth',block:'nearest'});});
}
function bindTable() {
  if(!$('#table-search'))return;
  $('#table-search').oninput=e=>{tableState.search=e.target.value;tablePage=0;paintTable()};
  document.querySelectorAll('[data-sort]').forEach(b=>b.onclick=()=>{tableState.desc=tableState.sort===b.dataset.sort?!tableState.desc:false;tableState.sort=b.dataset.sort;tablePage=0;paintTable()});
  $('#previous-page').onclick=()=>{tablePage--;paintTable()};$('#next-page').onclick=()=>{tablePage++;paintTable()};
  $('#download-csv').onclick=()=>{
    const cell=v=>`"${String(v ?? '').replace(/^[=+@-]/,'\t$&').replaceAll('"','""')}"`;
    const csv=[tableColumns.map(c=>cell(c.title)).join(','),...getTableRows().map(r=>tableColumns.map(c=>cell(c.format?c.format(r[c.key]):r[c.key])).join(','))].join('\r\n');
    const url=URL.createObjectURL(new Blob(['\ufeff'+csv],{type:'text/csv;charset=utf-8;'})),a=document.createElement('a');a.href=url;a.download=`${config.kind}-${current}-selection.csv`;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
  };
  paintTable();
}
const mc=(key,title)=>({key,title,format:money,numeric:true}), nc=(key,title)=>({key,title,format:fmt,numeric:true});
function margin(rows) {
  const sales=sum(rows,'sales'),contribution=sum(rows,'contribution'),exposure=sum(rows,'exposure');
  let body=kpis([['Net sales',compactMoney(sales),'After discounts and refunds'],['Contribution',compactMoney(contribution),'Before marketing and fixed overhead'],['Negative exposure',compactMoney(exposure),'Absolute loss on negative orders','risk'],['Orders',fmt(rows.length),`${fmt(rows.filter(r=>r.contribution<0).length)} have negative contribution`]]);
  if(current==='overview') {
    body+=`<div class="two-column">${panel('Sales over time','Monthly net sales · INR',lineChart(group(rows,'month').sort().map(([m,r])=>[m,sum(r,'sales')])))}${panel('Where value leaks','Negative contribution by region · select a region',bars(group(rows,'region').map(([g,r])=>[g,sum(r,'exposure')]),compactMoney,'region'))}</div>`;
    body+=note('A diagnostic starting point',`${pct(exposure,sales)} of net sales is matched by negative-order exposure in this selection. Review cost components and return reasons before choosing an intervention.`);
    body+=dataTable(group(rows,'channel').map(([channel,r])=>({channel,orders:r.length,sales:sum(r,'sales'),contribution:sum(r,'contribution'),exposure:sum(r,'exposure')})),[{key:'channel',title:'Channel'},nc('orders','Orders'),mc('sales','Net sales'),mc('contribution','Contribution'),mc('exposure','Negative exposure')],'Channel economics','All amounts in INR · contribution excludes marketing','sales');
  } else if(current==='leakage') {
    body+=`<div class="two-column">${panel('Category exposure','Absolute negative contribution · select a category',bars(group(rows,'category').map(([g,r])=>[g,sum(r,'exposure')]),compactMoney,'category'))}${panel('Channel exposure','Absolute negative contribution · select a channel',bars(group(rows,'channel').map(([g,r])=>[g,sum(r,'exposure')]),compactMoney,'channel'))}</div>`;
    body+=dataTable(group(rows,'category').flatMap(([category,rr])=>group(rr,'region').map(([region,r])=>({category,region,orders:r.length,negative:r.filter(x=>x.contribution<0).length,exposure:sum(r,'exposure'),contribution:sum(r,'contribution')}))),[{key:'category',title:'Category'},{key:'region',title:'Region'},nc('orders','Orders'),nc('negative','Negative orders'),mc('exposure','Exposure'),mc('contribution','Contribution')],'Prioritize the investigation','Sort by exposure to see which category–region pairs merit review','exposure');
  } else if(current==='scenario') {
    const eligible=rows.filter(r=>r.mature),cost=sum(eligible,'scenario_base');
    body+=panel('Test a return-prevention scenario','Hypothetical sensitivity only. Association does not establish intervention impact.',`<div class="scenario-layout"><div><label class="range-label">Assumed preventable return cost <output id="prevention-label">15%</output><input id="prevention" type="range" min="0" max="50" step="1" value="15"></label><label class="range-label">Intervention cost per mature order (INR)<output id="cost-label">10</output><input id="intervention-cost" type="range" min="0" max="150" step="1" value="10"></label><p>Applies to ${fmt(eligible.length)} mature orders in the current selection. Return cost base: ${money(cost)}.</p></div><div class="scenario-result" aria-live="polite"><span>Hypothetical net benefit</span><strong id="scenario-net"></strong><p id="scenario-break-even"></p><p id="scenario-equation"></p></div></div>`);
    body+=note('How to use this','Move the assumptions to see when a proposed pilot breaks even. The model holds order volume and other costs constant; validate feasibility with a randomized holdout.');
    queueMicrotask(()=>{const recalc=()=>{const rate=Number($('#prevention').value)/100,c=Number($('#intervention-cost').value);$('#prevention-label').textContent=fmt(rate*100)+'%';$('#cost-label').textContent=fmt(c);$('#scenario-net').textContent=money(cost*rate-eligible.length*c*100);$('#scenario-break-even').textContent=`Break-even cost per mature order: ${money(eligible.length?cost*rate/eligible.length:0)}`;$('#scenario-equation').textContent=`${money(cost*rate)} gross benefit less ${money(eligible.length*c*100)} intervention cost.`};$('#prevention').oninput=recalc;$('#intervention-cost').oninput=recalc;recalc()});
  } else if(current==='orders') {
    body+=dataTable(rows,[{key:'id',title:'Order',detail:true},{key:'date',title:'Date'},{key:'category',title:'Category'},{key:'region',title:'Region'},{key:'channel',title:'Channel'},mc('sales','Net sales'),mc('contribution','Contribution')],'Order evidence','Select an order ID to inspect its recorded fields. Export includes all filtered rows.','sales');
  }
  return body;
}
function olist(rows) {
  const sales=sum(rows,'sales'),eligible=sum(rows,'eligible'),late=sum(rows,'late');
  let body=kpis([['Merchandise sales',compactMoney(sales),'Source value · freight excluded'],['Delivered orders',fmt(rows.length),'Delivered order population'],['Average order value',money(rows.length?sales/rows.length:0),'Merchandise value per order'],['Late delivery rate',pct(late,eligible),`${fmt(late)} late / ${fmt(eligible)} eligible`,'risk']]);
  const monthly=group(rows,'month').sort().map(([m,r])=>({month:m,sales:sum(r,'sales'),orders:r.length,late:sum(r,'late'),eligible:sum(r,'eligible')}));
  if(current==='overview') {
    body+=`<div class="two-column">${panel('Historical demand','Monthly merchandise sales · incomplete boundary months retained',lineChart(monthly.map(r=>[r.month,r.sales])))}${panel('Sales by destination','Top states by merchandise sales · select a state',bars(group(rows,'region').map(([g,r])=>[g,sum(r,'sales')]),compactMoney,'region'))}</div>`;
    body+=note('Separate reach from service quality',`${fmt(rows.length-eligible)} delivered orders lack an actual delivery timestamp in this selection. They remain in sales and are excluded from the late-rate denominator.`);
    body+=dataTable(monthly,[{key:'month',title:'Month'},mc('sales','Merchandise sales'),nc('orders','Delivered orders'),nc('eligible','Delivery eligible'),nc('late','Late orders')],'Monthly evidence','Totals recompute for the selected state and period.','month');
  } else if(current==='delivery') {
    body+=`<div class="two-column">${panel('Late delivery over time','Share of eligible orders delivered after the estimated date',lineChart(monthly.map(r=>[r.month,r.eligible?r.late/r.eligible*100:0]),v=>fmt(v,1)+'%'))}${panel('States with late deliveries','Late-order counts · select a state',bars(group(rows,'region').map(([g,r])=>[g,sum(r,'late')]),fmt,'region'))}</div>`;
    body+=dataTable(group(rows,'region').map(([region,r])=>({region,orders:r.length,eligible:sum(r,'eligible'),late:sum(r,'late'),rate:sum(r,'eligible')?sum(r,'late')/sum(r,'eligible'):null,days:sum(r,'eligible')?sum(r,'delivery_seconds')/sum(r,'eligible')/86400:null})),[{key:'region',title:'State'},nc('orders','Orders'),nc('eligible','Eligible'),nc('late','Late'),{key:'rate',title:'Late rate',format:v=>v===null?'—':fmt(v*100,2)+'%',numeric:true},{key:'days',title:'Mean delivery days',format:v=>v===null?'—':fmt(v,1),numeric:true}],'Delivery scorecard','Rates are weighted from eligible order counts; missing timestamps are excluded.','late');
  } else if(current==='states') {
    body+=dataTable(group(rows,'region').map(([region,r])=>({region,sales:sum(r,'sales'),orders:r.length,items:sum(r,'items'),aov:sum(r,'sales')/r.length,share:sales?sum(r,'sales')/sales:0})),[{key:'region',title:'State'},mc('sales','Merchandise sales'),nc('orders','Delivered orders'),nc('items','Items'),mc('aov','Average order value'),{key:'share',title:'Sales share',format:v=>fmt(v*100,2)+'%',numeric:true}],'State sales scorecard','Share is relative to the current selection. Values exclude freight.','sales');
  } else if(current==='orders') {
    body+=dataTable(rows,[{key:'id',title:'Order',detail:true},{key:'date',title:'Purchase date'},{key:'region',title:'State'},nc('items','Items'),mc('sales','Merchandise value'),{key:'delivery_status',title:'Delivery'}],'Order explorer','Select an order for eligibility and duration. A missing delivery timestamp is not an on-time delivery.','sales');
  }
  return body;
}
function retail(rows) {
  if(current==='overview') {
    const sales=sum(rows,'sales'),credits=sum(rows,'credits'),net=sales-credits;
    return kpis([['Net merchandise sales',compactMoney(net),'Positive sales less credit notes'],['Positive sales',compactMoney(sales),'Valid merchandise sales'],['Credit-note value',compactMoney(credits),'Credit events in the reporting window','risk'],['Credit-value ratio',pct(credits,sales),'Credit value / positive sales']])+`<div class="two-column">${panel('Net sales over time','Twelve complete months · GBP',lineChart(group(rows,'month').sort().map(([m,r])=>[m,sum(r,'sales')-sum(r,'credits')])))}${panel('Country contribution','Top countries by net sales · select a country',bars(group(rows,'region').map(([g,r])=>[g,sum(r,'sales')-sum(r,'credits')]),compactMoney,'region'))}</div>`+note('Read credit notes as events','Credits can relate to purchases before the reporting window. The credit-value ratio measures financial value; it is not a probability of a physical return.')+dataTable(group(rows,'month').sort().map(([month,r])=>({month,sales:sum(r,'sales'),credits:sum(r,'credits'),net:sum(r,'sales')-sum(r,'credits'),invoices:sum(r,'invoices')})),[{key:'month',title:'Month'},mc('sales','Positive sales'),mc('credits','Credit value'),mc('net','Net sales'),nc('invoices','Sale invoices')],'Monthly evidence','Country and month filters affect this view. Customer and cohort views use the global population.','month');
  }
  const customers=unpack(data.customers);
  if(current==='customers') {
    const segments=group(customers,'segment').map(([s,r])=>[s,r.length]);
    return kpis([['Known customers',fmt(customers.length),'Customers with positive purchase invoices'],['Repeat customers',fmt(customers.filter(r=>r.frequency>1).length),'More than one purchase invoice'],['Customer sales',compactMoney(sum(customers,'sales')),'Known-customer positive sales'],['RFM snapshot','01 Dec 2011','Recency measured from this date']])+`<div class="two-column">${panel('Customer segments','RFM segments · historical descriptive groups',bars(segments,fmt))}${panel('Explore the customer base','Search an ID or segment in the table below.',`<p class="explanation">Recency, frequency and monetary value are ranked in SQL. Scores describe past behavior and support a proposed investigation; they do not predict future purchases.</p><a class="inline-link" href="${config.repo}/blob/main/sql/04_customer_rfm.sql" target="_blank" rel="noopener">Read the RFM query</a>`)}</div>`+dataTable(customers,[{key:'id',title:'Customer ID',detail:true},{key:'segment',title:'Segment'},nc('recency_days','Recency days'),nc('frequency','Invoices'),mc('sales','Positive sales'),{key:'last_purchase',title:'Last purchase'}],'Customer explorer','Search by customer ID or segment. Select an ID to inspect the RFM scores.','sales');
  }
  if(current==='cohorts') {
    const cohorts=unpack(data.cohorts),groups=group(cohorts,'cohort_month');
    const heat=`<div class="table-scroll"><table class="heatmap"><caption>Share of each first observed purchase cohort active in each month after its first purchase</caption><thead><tr><th scope="col">First purchase</th><th scope="col">Customers</th>${Array.from({length:12},(_,i)=>`<th scope="col">M${i}</th>`).join('')}</tr></thead><tbody>${groups.map(([m,r])=>`<tr><th scope="row">${esc(m)}</th><td>${fmt(r[0].cohort_size)}</td>${Array.from({length:12},(_,i)=>{const cell=r.find(x=>x.month_age===i);return cell?`<td style="--retention:${cell.retention}"><span>${fmt(cell.retention*100,0)}%</span></td>`:'<td class="unobserved">—</td>'}).join('')}</tr>`).join('')}</tbody></table></div>`;
    return note('Retention, with observation windows intact','M0 is the first observed purchase month. A dash means the cohort has not reached that month inside the reporting window. Later activity is observed purchase activity, not cumulative retention.')+panel('Monthly cohort retention','Global known customers · December 2010–November 2011',heat)+dataTable(cohorts,[{key:'cohort_month',title:'Cohort'},{key:'activity_month',title:'Activity month'},nc('month_age','Month age'),nc('cohort_size','Cohort size'),nc('active_customers','Active customers'),{key:'retention',title:'Retention',format:v=>fmt(v*100,2)+'%',numeric:true}],'Cohort evidence','Each record preserves the cohort denominator. Export the full matrix for further analysis.','cohort_month');
  }
  return '';
}
function methodology() {
  return `<div class="reading">${panel('Where the numbers come from',config.source,`<p>${config.methodology}</p><h3>What you can do here</h3><p>Change filters, select a chart bar, sort and search tables, inspect records, and export the current results. Use the URL to share the current view and dashboard filters.</p><h3>Snapshot and scope</h3><p>${config.scope}</p><p>This browser edition uses a checked-in historical data snapshot. It does not connect to a production database or refresh live. The native report has additional pages and authoring features.</p><div class="resource-links"><a class="button" href="${config.download}" target="_blank" rel="noopener">Download ${config.native}</a><a class="button secondary" href="${config.repo}/tree/${config.branch}/sql" target="_blank" rel="noopener">Explore SQL</a><a class="button secondary" href="${config.repo}" target="_blank" rel="noopener">Project documentation</a></div><h3>Metric definitions</h3><dl class="definitions">${config.definitions.map(([a,b])=>`<div><dt>${esc(a)}</dt><dd>${esc(b)}</dd></div>`).join('')}</dl>`)}</div>`;
}
function renderContent() {
  tableRows=[];const rows=filtered();
  $('#scope').textContent=Object.values(selection).filter(Boolean).join(' · ') || config.period;
  if(['sales-rca','delivery-rca'].includes(current)) $('#scope').textContent=selection.region || config.period;
  if(current==='method') $('#scope').textContent='Metric definitions and source documentation';
  $('#content').innerHTML=current==='method'?methodology():decisionView(current,rows) ?? (config.kind==='margin'?margin(rows):config.kind==='olist'?olist(rows):retail(rows));
  if(config.kind==='retail'&&['customers','cohorts','priorities','repeat-model'].includes(current))$('#scope').textContent='Global customer view · December 2010 – November 2011';
  document.querySelectorAll('[data-bar]').forEach(b=>b.onclick=()=>{selection[b.dataset.key]=b.dataset.bar;tablePage=0;setFilters();renderContent();syncURL()});
  bindTable();
  bindDecisionControls();
  $('#status').textContent=`${config.kind==='retail'&&!['overview','sales-rca'].includes(current)?'Global population':fmt(rows.length)+' '+config.rowLabel} · historical snapshot`;
}
async function start() {
  const res=await fetch('config.json');if(!res.ok)throw Error('Project configuration is unavailable.');config=await res.json();
  document.title=`${config.title} | Vaishnavi’s Analytics Portfolio`;
  document.documentElement.style.setProperty('--accent',config.accent);document.documentElement.style.setProperty('--accent-dark',config.accentDark);
  $('#brand-name').textContent=config.title;$('#brand-subtitle').textContent=config.tagline;$('#source-type').textContent=config.sourceLabel;
  $('#navigation').innerHTML=config.views.map(v=>`<button type="button" data-view="${v.id}">${icon(v.id)}<span>${v.title}</span></button>`).join('');
  $('#navigation').querySelectorAll('button').forEach(b=>b.onclick=()=>navigate(b.dataset.view));
  $('#project-links').innerHTML=config.otherProjects.map(p=>`<a href="${p.url}">${esc(p.name)}${icon('overview')}</a>`).join('');
  $('#source-link').href=config.repo;$('#native-link').href=config.download;$('#native-link').textContent=`Download ${config.native}`;
  $('#reset').onclick=()=>{selection={};decisionState.reset(current);tableState={};tablePage=0;setFilters();renderContent();syncURL()};
  $('#share-view').onclick=async()=>{try{await navigator.clipboard.writeText(location.href);$('#share-view').textContent='Link copied';setTimeout(()=>$('#share-view').textContent='Copy view link',1800)}catch{$('#share-view').textContent='Copy this page’s address';}};
  const response=await fetch('data.json');if(!response.ok)throw Error('Dashboard data is unavailable.');data=await response.json();orders=unpack(data.orders);
  if (config.kind !== 'olist') {
    const extra = await fetch('analysis-data.json');
    if (!extra.ok) throw Error('Decision analysis data is unavailable.');
    loadDecisionData(await extra.json());
  }
  const params=new URLSearchParams(location.search);
  decisionState.read(params);
  for(const key of ['month','year','region','category','channel'])if(params.get(key))selection[key]=params.get(key);
  navigate(params.get('view')||'overview',false);$('#loading').hidden=true;$('#app').hidden=false;
}
start().catch(error=>{$('#loading').innerHTML=`<h1>The dashboard could not load</h1><p>${esc(error.message)} Check your connection and reload this page.</p><button class="button" onclick="location.reload()">Reload dashboard</button>`;console.error(error)});
