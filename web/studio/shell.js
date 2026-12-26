(() => {
  'use strict';
  if(document.querySelector('portfolio-navigation') || location.protocol!=='https:') return;
  const host = document.createElement('portfolio-navigation');
  host.dataset.project=document.currentScript.dataset.project;
  const css=document.createElement('link');
  css.rel='stylesheet';
  css.href='/studio/host.css';
  document.head.append(css);
  document.body.prepend(host);
  const project = host.dataset.project;
  const shadow = host.attachShadow({mode:'open'});
  const $ = q => shadow.querySelector(q);
  const names = {retail:'Retail',pharma:'Procurement',hospital:'Readmissions',delivery:'Delivery'};
  const urls = {delivery:'?view=priority',retail:'?view=concentration&n=100'};
  const home='https://retail-customer-studio.vercel.app';
  const destinations={
    retail:home+'/', hospital:home+'/hospital/', pharma:home+'/pharma/',
    delivery:'https://olist-operations-studio.vercel.app/'
  };
  const path=k=>destinations[k]+(urls[k]||'');
  const icons = {
    brand:'M3 17V9m6 11V4m6 11V7m6 4V4M3 20l6-4 6 2 6-4',
    retail:'M4 7h16l1 14H3L4 7Zm5 3V6a3 3 0 0 1 6 0v4',
    pharma:'M6 3h12v4H6zM7 7v2l-2 3v8q0 1 1 1h12q1 0 1-1v-8l-2-3V7M9 15h6m-3-3v6',
    hospital:'M2 13h5l3-9 4 16 3-10 2 3h3', delivery:'M2 5h12v12H8m-4 0H2V5m12 4h4l4 5v3h-2m-4 0h-2M8 18a2 2 0 1 1-4 0 2 2 0 1 1 4 0m12 0a2 2 0 1 1-4 0 2 2 0 1 1 4 0',
    ask:'M3 6q0-2 2-2h14q2 0 2 2v10q0 2-2 2H9l-5 3v-3q-1 0-1-2ZM8 13v-2m4 2V8m4 5V9',
    close:'M6 6l12 12M6 18 18 6', down:'M6 9l6 6 6-6', send:'M12 20V4m-7 7 7-7 7 7',
    next:'M5 19 19 5M7 5h12v12', save:'M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4',
    back:'M4 12h16M11 5l-7 7 7 7',copy:'M8 8h12v13H8zM4 16V3h12',
  };
  const svg = id => `<svg aria-hidden="true" viewBox="0 0 24 24"><path d="${icons[id]}"/></svg>`;
  const esc = s => String(s ?? '—').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
  const items = Object.entries(names);
  shadow.innerHTML = `<link rel="stylesheet" href="/studio/panel.css">
    <nav aria-label="Project switcher">
      <div class="identity" aria-label="Vaishnavi Bopche">${svg('brand')}<span>Vaishnavi Bopche</span></div>
      <div class="tabs">${items.map(([k,v])=>`<a href="${path(k)}" ${project===k?'aria-current="page"':''}>${svg(k)}${v}</a>`).join('')}</div>
      <div class="choice"><select aria-label="Choose a project">${items.map(([k,v])=>`<option value="${k}" ${k===project?'selected':''}>${v}</option>`).join('')}</select>${svg('down')}</div>
      <button type="button" class="ask" aria-haspopup="dialog" aria-keyshortcuts="Control+k Meta+k">${svg('ask')}Ask analyst<kbd>Ctrl K</kbd></button>
    </nav>
    <dialog aria-labelledby="panelTitle">
      <div class="panel-head"><div><h2 id="panelTitle">${svg('ask')}${names[project]} analyst</h2><p id="scope"></p></div>
        <button class="icon" aria-label="Close analyst">${svg('close')}</button></div>
      <main tabindex="-1"><section id="answer" aria-live="polite"></section><div id="prompts"></div></main>
      <form>
        <div id="error" role="alert"></div>
        <div class="fields">
          <textarea maxlength="400" rows="2" aria-label="Ask a question" required placeholder="Ask about the data. Omit personal details."></textarea>
          <button class="go" aria-label="Run analysis">${svg('send')}</button>
        </div>
        <div class="caption"><span id="engine"></span><button type="button" id="reset">All questions</button></div>
      </form>
    </dialog>`;
  const dlg=$('dialog'), input=$('textarea'), main=$('main'), form=$('form');
  const history=[];
  const headings={
    retail:'What brings shoppers back?',
    pharma:'Which price alerts deserve a closer look?',
    delivery:'Where are deliveries falling behind?',
    hospital:'How many returns does each review rule cover?'
  };
  const hints={
    retail:'Compare repeat purchases, product concentration and sales trends. Inspect the SQL behind every result.',
    pharma:'Compare ranking rules and change the number of reviews per round. Cost exposure is modelled.',
    delivery:'Compare states, months and delivery stages. Try a question about Rio de Janeiro or São Paulo.',
    hospital:'Explore historical readmission rates and patient counts. These comparisons describe the study population.'
  };
  let info, pending=false;
  function suggestions(list) {
    const block=$('#prompts');
    block.innerHTML=`<div class="prompts">${list.map(q=>`<button>${esc(q)}${svg('next')}</button>`).join('')}</div>`;
    block.querySelectorAll('button').forEach((el,i)=>el.onclick=()=>{if(!pending){input.value=list[i];form.requestSubmit();}});
  }
  function relevantQuestions() {
    const params=new URLSearchParams(location.search), view=params.get('view');
    let q;
    if(project==='retail'){
      const n=Number(params.get('n'));
      if(view==='concentration') q=`What share of net sales came from the top ${Number.isInteger(n)&&n>=1&&n<=1000?n:100} SKUs?`;
      if(view==='priorities') q='Where should we focus customer retention efforts?';
      if(view==='cohorts') q='Compare repeat purchase rates by cohort';
      if(view==='customers') q='Show the RFM segments';
      if(view==='sales-rca') q='Show monthly sales trends';
    }
    if(project==='pharma'){
      const slots=Number(document.querySelector('#limit')?.value);
      if(Number.isInteger(slots)&&slots>0&&slots<=30) q=`Compare cost impact, Rx volume and price jump at ${slots} slots.`;
    }
    if(project==='delivery'&&view==='priority'){
      const code=params.get('region');
      q=code&&/^[A-Z]{2}$/.test(code)?`Compare ${code} against the national late rate`:'Which states should we investigate first?';
    }
    if(project==='hospital') q='What changes if we review 1+ instead of 3+ prior stays?';
    return [...new Set([q,...info.examples].filter(Boolean))];
  }
  function start() {
    $('#answer').innerHTML=`<h3 class="intro">${headings[project]}</h3><p class="explain">${hints[project]}</p>`;
    suggestions(relevantQuestions());
    main.scrollTop=0;
  }
  async function api(question){
    const opts=question?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({question})}:{};
    const res=await fetch('/api/analyst?project='+project,{...opts,signal:AbortSignal.timeout(30000)});
    if (res.status===422) throw new RangeError((await res.json()).detail);
    if (!res.ok) throw new Error();
    return res.json();
  }
  function table(rows){
    if(!rows?.length) return '';
    const cols=[...new Set(rows.flatMap(row=>Object.keys(row)))];
    return `<div class="scroller" tabindex="0" role="region" aria-label="Calculation rows"><table>
      <thead><tr>${cols.map(k=>`<th scope="col">${esc(k.replaceAll('_',' '))}</th>`).join('')}</tr></thead>
      <tbody>${rows.map(row=>`<tr>${cols.map(k=>`<td>${esc(row[k])}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
  }
  function visual(findings) {
    if(project==='retail'){
      const parts=findings.filter(f=>['products','repeat'].includes(f.id)).map(f=>{
        const row=f.rows[0], product=f.id==='products';
        const p=100*(product?row.leading/row.total:row.repeat_count/row.eligible);
        if(!Number.isFinite(p)||p<0||p>100)return '';
        const label=product?`Top ${f.params.n} · net sales`:'90-day repeat rate';
        return `<div class="datum"><span>${esc(label)}</span><div class="track"><i style="width:${p}%"></i></div><span>${p.toFixed(2)}%</span></div>`;
      });
      if(parts.length)return `<figure><figcaption>Share of total · 0 to 100%</figcaption>${parts.join('')}</figure>`;
    }
    const specs=[
      ['Rule','Coverage'],['Review date','Alerts'],['Ranking','Coverage'],['Minimum stays','Coverage'],
      ['Prior stays','Return rate'],['Prior stays','Age-adjusted'],['Diagnosis','Return rate'],
      ['Destination','Return rate'],['Medication','Return rate'],['Period','Late rate'],['State','Late rate'],
      ['Month','Late rate'],['month','net'],['segment','customers'],['first_purchase_month','Repeat rate']
    ];
    for (const {rows} of findings) {
      if(!rows || rows.length<2) continue;
      const pair=specs.find(([k,v])=>k in rows[0] && (v in rows[0] || v==='Repeat rate'));
      if(!pair) continue;
      const [label,col]=pair;
      const data=rows.slice(0,12).map(row=>{
        const value=col==='Repeat rate'?(100*row.repeat_customers/row.eligible_customers).toFixed(2)+'%':row[col];
        const n=Number(String(value).replace(/[,%]/g,''));
        const formatted=col==='net'?'£'+(n/100).toLocaleString('en-GB',{maximumFractionDigits:0}):typeof value==='number'?value.toLocaleString('en-GB'):value;
        const name=label==='Rule'&&rows.length>3?row[label]+' · '+row.Slots:row[label];
        return [name,formatted,n];
      });
      const max=Math.max(...data.map(d=>d[2]));
      if(!(max>0) || data.some(d=>!Number.isFinite(d[2])||d[2]<0)) continue;
      const title=col==='net'?'Net sales':col==='customers'?'Customers by segment':col;
      return `<figure><figcaption>${esc(title)}${rows.length>12?' · First 12 of '+rows.length:''}</figcaption>${data.map(([s,v,n])=>`<div class="datum"><span>${esc(s)}</span><div class="track"><i style="width:${n/max*100}%"></i></div><span>${esc(v)}</span></div>`).join('')}</figure>`;
    }
    return '';
  }
  function evidence(f) {
    return `<details><summary>${esc(f.title)}</summary><p>${esc(f.answer)}</p>
      <p class="note">${esc(f.note)}</p>${f.sql?`<pre>${esc(f.sql)}${Object.keys(f.params||{}).length?'\n'+esc(JSON.stringify(f.params)):''}</pre>`:''}
      ${table(f.rows)}</details>`;
  }
  function save(r){
    const html=`<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
      <title>${esc(r.question)}</title>
      <style>body{font:16px/1.5 system-ui;color:#14263b;max-width:940px;margin:4vw auto;padding:16px}summary{font-size:19px;font-weight:bold;margin-top:2em}h1{line-height:1.2;font-size:26px}table{font-size:13px;border-collapse:collapse}pre{white-space:pre-wrap}th,td{padding:7px;text-align:left;border-bottom:1px solid #bdccdb}th,pre{background:#eef4f9}pre{padding:14px}.scroller{overflow:auto}.note,small{color:#425b75}@media print{body{margin:0}table{font-size:10px}th,td{padding:4px}.scroller{overflow:visible}}</style>
      <body><small>Vaishnavi Bopche · ${esc(info.source)} · ${esc(info.scope)}</small><h1>${esc(r.question)}</h1>
      <p>${esc(r.summary)}</p>${r.findings.map(evidence).join('').replaceAll('<details>','<details open>')}
      <p><small>${esc(r.engine)} · Full project data, independent of dashboard filters</small></p></body></html>`;
    const url=URL.createObjectURL(new Blob([html],{type:'text/html;charset=utf-8'}));
    const a=document.createElement('a');a.href=url;a.download=project+'-analysis.html';a.click();
    setTimeout(()=>URL.revokeObjectURL(url),10000);
  }
  function display(r){
    $('#answer').innerHTML=`<p class="muted">${esc(info.source)}</p><h3>${esc(r.question)}</h3>
      <p class="lead">${esc(r.summary)}</p>${visual(r.findings)}
      <div class="tools">${history.length>1?`<button id="previous">${svg('back')}Back</button>`:''}
        <button id="copy">${svg('copy')}Copy</button><button id="save">${svg('save')}Save report</button>
        ${project==='retail'&&r.goal==='brief'?`<a href="/api/analyst?project=retail&amp;report=1" target="_blank" rel="noopener">Executive brief ${svg('next')}</a>`:''}</div>
      <h3 class="section">${project==='retail'?'SQL and evidence':'How this was calculated'}</h3>
      ${r.findings.map(evidence).join('')}<h3 class="section">Explore further</h3>`;
    $('#save').onclick=()=>save(r);
    $('#copy').onclick=async e=>{
      const btn=e.currentTarget;
      try{await navigator.clipboard.writeText(r.summary+'\n'+info.source+' · '+info.scope);btn.textContent='Copied';}
      catch{btn.textContent='Select summary to copy';}
    };
    if($('#previous')) $('#previous').onclick=()=>{if(!pending){history.pop();display(history.at(-1));}};
    suggestions(r.followups?.length?r.followups:info.examples.slice(0,3));
    main.scrollTop=0;
    main.focus({preventScroll:true});
  }
  async function open(){
    if(dlg.open) return;
    dlg.showModal();
    if(matchMedia('(min-width:750px)').matches)input.focus();
    else main.focus();
    if(info && !history.length && !pending) start();
    if(info || pending)return;
    pending=true;
    $('.go').disabled=true;
    $('#engine').textContent='Connecting to the analyst…';
    try{
      info=await api();
      $('#scope').textContent=info.scope;
      $('#engine').textContent=info.engine+' · Filters don’t apply';
      $('#error').textContent='';
      start();
    }catch{
      $('#engine').textContent='Offline';
      $('#error').textContent='The analyst is unavailable. Reopen this panel to try again.';
    }finally{pending=false;$('.go').disabled=!info;}
  }
  form.onsubmit=async e=>{
    e.preventDefault();
    if(!info||pending||!input.value.trim())return;
    pending=true;$('.go').disabled=true;input.readOnly=true;$('#reset').disabled=true;
    $('#error').textContent='';$('#engine').textContent='Checking the source data…';
    try{
      const r=await api(input.value.trim());
      history.push(r);if(history.length>12)history.shift();
      input.value='';display(r);
    }catch(error){
      $('#error').textContent=error instanceof RangeError?error.message:'Analysis unavailable. Check your connection and try again.';
    }finally{
      pending=false;$('.go').disabled=false;input.readOnly=false;$('#reset').disabled=false;
      $('#engine').textContent=info.engine+' · Filters don’t apply';
    }
  };
  input.onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();form.requestSubmit();}};
  $('#reset').onclick=()=>{if(info){history.length=0;input.value='';$('#error').textContent='';start();input.focus();}};
  $('select').onchange=e=>location.assign(path(e.target.value));
  $('.ask').onclick=open;
  $('.icon').onclick=()=>dlg.close();
  dlg.addEventListener('click',e=>{if(e.target===dlg && e.clientX<dlg.getBoundingClientRect().left)dlg.close();});
  document.addEventListener('keydown',e=>{
    if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'){e.preventDefault();dlg.open?input.focus():open();}
  });
})();
