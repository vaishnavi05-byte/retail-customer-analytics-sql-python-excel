// A standalone rank explorer. The year and countries are fixed by the analyst snapshot.
const concentration = (() => {
  const MAX = 1000, NEXT = 50;
  const parsed = new URLSearchParams(location.search);
  const validRank = value => /^\d{1,4}$/.test(value) && Number(value) >= 1 && Number(value) <= MAX;
  let rank = validRank(parsed.get('n')) ? Number(parsed.get('n')) : 100;
  let baseline = validRank(parsed.get('pin')) ? Number(parsed.get('pin')) : null;
  let snapshot, timer, resize;
  const currency = new Intl.NumberFormat('en-GB', {style:'currency',currency:'GBP'});
  const cash = n => currency.format(n/100);
  const share = n => pct(snapshot.cumulativePence[n],snapshot.netPence);
  const word = n => n === 1 ? 'SKU' : 'SKUs';
  const signedNumber = (delta, text) => (delta < 0 ? '−' : delta > 0 ? '+' : '') + text;
  const pinIcon = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m14 3 7 7-3 1-4 4-1 4-8-8 4-1 4-4 1-3ZM9 15l-6 6"/></svg>';
  const clearIcon = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m6 6 12 12M18 6 6 18"/></svg>';

  function write(params) {
    params.set('n', rank);
    if (baseline) params.set('pin',baseline);
  }

  function dispose() {
    clearTimeout(timer);
    resize?.disconnect();
  }

  async function mount() {
    const host = $('#product-concentration');
    $('#scope').textContent = `All countries · ${config.period}`;
    $('#status').textContent = 'Historical snapshot';
    try {
      if (!snapshot) {
        const response = await fetch('concentration.json');
        if (!response.ok) throw new Error();
        const payload = await response.json();
        if (payload.netPence !== analysisCore.aggregate(orders).net ||
            payload.cumulativePence?.length !== MAX + NEXT + 1 ||
            payload.cumulativePence[0] !== 0 || !payload.cumulativePence.every(Number.isSafeInteger) ||
            !Number.isSafeInteger(payload.skuCount) || payload.skuCount < MAX + NEXT) throw new Error();
        snapshot = payload;
      }
    } catch {
      if (!host.isConnected) return;
      host.innerHTML = '<p class="empty" role="alert">Product totals are unavailable. Check the snapshot and try again.</p><button type="button" class="button">Retry</button>';
      host.querySelector('button').onclick = mount;
      return;
    }
    if (!host.isConnected) return;
    $('#status').textContent = `${fmt(snapshot.skuCount)} stock codes · Historical snapshot`;
    host.innerHTML = markup();
    bind();
    update(rank);
    const params = new URLSearchParams(location.search);
    if (params.get('view') === 'concentration' && (params.get('n') !== String(rank)
        || params.has('pin') && params.get('pin') !== String(baseline))) syncURL();
  }

  function markup() {
    const {netPence, cumulativePence:curve} = snapshot;
    const targets = [25,50,75,80].map(percent => {
      const index = curve.findIndex(value => value * 100 >= percent * netPence);
      return index > 0 && index <= MAX ? `<button type="button" data-rank="${index}">
        <strong>${percent}%</strong><span>${fmt(index)} SKUs ${icon('arrow')}</span></button>` : '';
    });
    return `<section class="rank-instrument" aria-label="Explore the share of net sales by product rank">
      <div class="rank-controls">
        <div class="rank-stepper">
          <label for="sku-count">Top</label>
          <div class="rank-input">
            <button type="button" id="sku-less" aria-label="One fewer SKU"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12h14"/></svg></button>
            <input id="sku-count" type="number" min="1" max="${MAX}" step="1" inputmode="numeric" aria-label="Number of top SKUs" required>
            <button type="button" id="sku-more" aria-label="One more SKU"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12h14M12 5v14"/></svg></button>
          </div>
          <span id="sku-word">SKUs</span>
        </div>
        <div class="rank-presets" role="group" aria-label="Choose a product count">
          ${[10,50,100,250,500,1000].map(n => `<button type="button" data-rank="${n}" aria-label="Top ${fmt(n)} SKUs">${fmt(n)}</button>`).join('')}
        </div>
      </div>
      <div class="rank-chart">
        <div class="rank-chart-title">
          <h2 id="curve-title">Cumulative net sales</h2>
          <span>Drag to explore</span>
        </div>
        <div class="rank-plot">
          <svg id="sku-curve" role="img" aria-labelledby="curve-title" aria-describedby="sku-summary"></svg>
          <input type="range" id="sku-slider" min="1" max="${MAX}" step="1" aria-label="Top SKUs by net sales" aria-describedby="sku-summary">
        </div>
        <p class="rank-axis">Products ranked by net sales</p>
      </div>
      <div class="rank-reading">
        <div id="sku-summary" role="status" aria-atomic="true">
          <h2><span id="sku-share"></span> of net sales</h2>
          <p id="sku-amount"></p>
        </div>
        <div class="rank-comparison">
          <h3 id="sku-comparison"></h3>
          <p id="sku-difference"></p>
          <p id="sku-change"></p>
          <button id="pin-rank" type="button" class="button"></button>
        </div>
      </div>
    </section>
    <section class="rank-milestones" aria-label="Jump to a sales milestone">
      <div><h2>Sales milestones</h2><p>Fewest SKUs needed to reach each share.</p></div>
      ${targets.join('')}
    </section>
    <details class="rank-method">
      <summary>How this is calculated</summary>
      <p>Net sales equal positive merchandise sales less credit notes. The denominator includes all ${fmt(snapshot.skuCount)} stock codes, even those with zero or negative net sales. Overview filters do not apply.</p>
      <p>Each point sums the leading products in descending order of net sales. Stock code breaks ties. The next 50 are the ranks immediately after the selection. Changes use unrounded amounts in pence.</p>
      <pre tabindex="0"><code>SELECT SUM(net) AS leading, (SELECT SUM(net) FROM products) AS total
FROM (SELECT net FROM products ORDER BY net DESC, sku LIMIT :n) AS leaders</code></pre>
      <p id="rank-binding"></p>
    </details>
    <div id="rank-table"></div>`;
  }

  function update(value, keepInput = false) {
    rank = Math.min(MAX, Math.max(1, value));
    const {skuCount,netPence,cumulativePence:curve} = snapshot;
    if (!keepInput) $('#sku-count').value = rank;
    $('#sku-word').textContent = word(rank);
    $('#sku-slider').value = rank;
    $('#sku-slider').setAttribute('aria-valuetext', `${fmt(rank)} ${word(rank)}, ${share(rank)} of net sales`);
    $('#sku-less').disabled = rank === 1;
    $('#sku-more').disabled = rank === MAX;
    document.querySelectorAll('[data-rank]').forEach(button => {
      button.setAttribute('aria-pressed', Number(button.dataset.rank) === rank);
    });
    $('#sku-share').textContent = share(rank);
    const subject = rank === 1 ? 'The top SKU' : `The top ${fmt(rank)} SKUs`;
    $('#sku-amount').innerHTML = `${subject} (${pct(rank,skuCount)} of the catalogue) generated <strong>${cash(curve[rank])}</strong> of ${cash(netPence)}.`;
    const delta = baseline ? curve[rank] - curve[baseline] : curve[rank+NEXT] - curve[rank];
    const points = signedNumber(delta,fmt(Math.abs(delta)/netPence*100,2));
    $('#sku-comparison').textContent = baseline ? `Compared with the top ${fmt(baseline)}` : 'The next 50 SKUs';
    $('#sku-difference').textContent = `${points} percentage points`;
    $('#sku-change').textContent = baseline
      ? `${signedNumber(delta,cash(Math.abs(delta)))} in net sales · Baseline ${share(baseline)}`
      : `Ranks ${fmt(rank+1)}–${fmt(rank+NEXT)} added ${cash(delta)}, bringing the share to ${share(rank+NEXT)}.`;
    $('#pin-rank').innerHTML = baseline ? `${clearIcon} Clear baseline` : `${pinIcon} Pin top ${fmt(rank)} as baseline`;
    $('#rank-binding').textContent = `Current parameter n = ${rank}`;
    reflectSelection();
  }

  function bind() {
    const count = $('#sku-count'), slider = $('#sku-slider');
    const choose = (value,keepInput = false) => {
      update(value,keepInput);
      clearTimeout(timer);
      if (keepInput) timer = setTimeout(syncURL,150);
      else syncURL();
    };
    count.oninput = () => {
      if (count.validity.valid) choose(count.valueAsNumber, true);
    };
    count.onchange = () => choose(Math.round(count.valueAsNumber) || (count.value === '' ? rank : 1));
    count.onkeydown = event => {
      if (event.key === 'Enter') count.blur();
    };
    $('#sku-less').onclick = () => choose(rank - 1);
    $('#sku-more').onclick = () => choose(rank + 1);
    slider.oninput = () => {
      update(slider.valueAsNumber);
      clearTimeout(timer);
      timer = setTimeout(syncURL,150);
    };
    slider.onchange = () => { clearTimeout(timer); syncURL(); };
    $('#pin-rank').onclick = () => {
      baseline = baseline ? null : rank;
      choose(rank);
    };
    document.querySelectorAll('[data-rank]').forEach(button => {
      button.onclick = () => choose(Number(button.dataset.rank));
    });
    const rows = snapshot.cumulativePence.slice(1,MAX+1).map((amount,i) => ({
      rank:i+1, total:amount, share:amount/snapshot.netPence,
      extra:snapshot.cumulativePence[i+NEXT+1]-amount
    }));
    $('#rank-table').innerHTML = dataTable(rows,
      [nc('rank','Top SKUs'),mc('total','Cumulative sales'),ratioColumn('share','Net sales share'),mc('extra','Next 50 SKUs')],
      'Product rank evidence', 'All 1,000 cutoffs · Search, sort or export the ranked totals in GBP.');
    const scroll = $('#rank-table .table-scroll');
    scroll.tabIndex = 0;
    scroll.setAttribute('role','region');
    scroll.setAttribute('aria-label','Product rank evidence');
    bindTable();
    const svg = $('#sku-curve');
    let drag = false;
    const dragTo = event => {
      const x = event.clientX - svg.getBoundingClientRect().left;
      update(Math.round((x - inset) / plotWidth * MAX));
    };
    svg.onpointerdown = event => {
      if (event.button !== 0 || !event.isPrimary) return;
      svg.setPointerCapture(event.pointerId);
      drag = true;
      dragTo(event);
    };
    svg.onpointermove = event => {
      if (drag && event.isPrimary) dragTo(event);
    };
    svg.onlostpointercapture = () => {
      drag = false;
      syncURL();
    };
    resize = new ResizeObserver(draw);
    resize.observe(svg);
    draw();
  }

  // The static path contains every rank at its actual cumulative share.
  // Move only the marker and the clip boundary while a selection is being dragged.
  const inset = 44, top = 16, end = 20;
  let plotWidth, plotHeight;
  const x = n => inset + n / MAX * plotWidth;
  const y = fraction => top + (1-fraction) * plotHeight;
  const pointY = n => y(snapshot.cumulativePence[n] / snapshot.netPence);

  function draw() {
    const svg = $('#sku-curve');
    if (!svg || !svg.clientWidth) return;
    plotWidth = svg.clientWidth - inset - end;
    plotHeight = svg.clientHeight - top - 42;
    const path = snapshot.cumulativePence.slice(0,MAX+1).map((pence,n) =>
      `${x(n).toFixed(2)},${y(pence/snapshot.netPence).toFixed(2)}`).join(' ');
    const xTicks = plotWidth < 350 ? [0,250,500,750,1000] : [0,200,400,600,800,1000];
    svg.innerHTML = `<defs>
      <path id="sales-trace" d="M${path}"/>
      <path id="sales-area" d="M${path} V${y(0)} H${inset}Z"/>
      <clipPath id="rank-cut"><rect x="0" y="0" height="100%"/></clipPath>
      <pattern id="rank-hatch" width="6" height="6" patternUnits="userSpaceOnUse">
        <path d="M-1 1l2-2M0 6l6-6M5 7l2-2" stroke="#60ecda" stroke-width="1"/>
      </pattern>
    </defs>
    <g class="rank-guides">
      ${[0,20,40,60,80,100].map(p=>`<line x1="${inset}" x2="${x(MAX)}" y1="${y(p/100)}" y2="${y(p/100)}"/>
        <text x="${inset-9}" y="${y(p/100)+4}" text-anchor="end">${p}%</text>`).join('')}
      ${xTicks.map(n=>`<line x1="${x(n)}" x2="${x(n)}" y1="${top}" y2="${y(0)}"/>
        <text x="${x(n)}" y="${y(0)+32}" text-anchor="middle">${fmt(n)}</text>`).join('')}
    </g>
    <use href="#sales-area" fill="#5ca6ff" fill-opacity=".12"/>
    <use href="#sales-trace" stroke="#8ec2ff" stroke-width="2.5"/>
    <g clip-path="url(#rank-cut)">
      <use href="#sales-area" fill="#48edd1" fill-opacity=".12"/>
      <use href="#sales-area" fill="url(#rank-hatch)" fill-opacity=".32"/>
      <use href="#sales-trace" stroke="currentColor" stroke-width="3"/>
    </g>
    <g id="rank-pin" stroke="#ffcd84"><path stroke-dasharray="4 4"/><rect width="9" height="9" fill="#ffcd84"/></g>
    <g id="rank-cursor">
      <path stroke="currentColor" stroke-dasharray="4 4"/>
      <path id="rank-leader" stroke="currentColor"/>
      <circle r="11" fill="#102941" stroke="currentColor" stroke-width="1.5"/>
      <circle r="5" fill="currentColor"/>
      <g id="rank-label"><rect width="114" height="30" rx="5" fill="currentColor"/>
        <text x="57" y="20" text-anchor="middle"></text>
      </g>
    </g>`;
    const slider = $('#sku-slider');
    slider.style.left = `${x(1)-9}px`;
    slider.style.width = `${x(MAX)-x(1)+18}px`;
    reflectSelection();
  }

  function reflectSelection() {
    if (!$('#rank-cursor')) return;
    const px = x(rank), py = pointY(rank);
    $('#rank-cut rect').setAttribute('width',px);
    const pin = $('#rank-pin');
    pin.style.display = baseline ? '' : 'none';
    if (baseline) {
      const bx = x(baseline), by = pointY(baseline);
      pin.querySelector('path').setAttribute('d',`M${bx} ${y(0)}V${by}H${x(0)}`);
      pin.querySelector('rect').setAttribute('transform',`translate(${bx} ${by}) rotate(45) translate(-4.5 -4.5)`);
    }
    $('#rank-cursor').setAttribute('transform',`translate(${px} ${py})`);
    $('#rank-cursor path').setAttribute('d',`M${x(0)-px} 0 H0 V${y(0)-py}`);
    const left = Math.max(x(0),Math.min(px-57,x(MAX)-114));
    // Reserve the full width of the callout above the steepest part of the curve.
    const edgeRank = Math.min(MAX, Math.ceil((left+114-inset)/plotWidth*MAX));
    const labelY = Math.min(py-49, pointY(edgeRank)-40);
    const below = Math.ceil(pointY(Math.max(0,Math.floor((left-inset)/plotWidth*MAX)))) + 17;
    const anchor = labelY > 3 ? labelY : below;
    $('#rank-label').setAttribute('transform',`translate(${left-px} ${anchor-py})`);
    $('#rank-leader').setAttribute('d',labelY < py-52 && labelY > 3 ? `M0 -11V${labelY+30-py}` : '');
    $('#rank-label text').textContent = `${fmt(rank)} · ${share(rank)}`;
    $('#sku-slider').style.setProperty('--portion', `${(rank-1)/(MAX-1)*100}%`);
  }

  return {mount, dispose, write};
})();
