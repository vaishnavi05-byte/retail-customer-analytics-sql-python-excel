const monthLabel = period => new Date(period + '-01T00:00:00Z')
  .toLocaleDateString('en-GB', {month:'short', year:'numeric', timeZone:'UTC'});
const pounds = value => `${value < 0 ? '−' : ''}£${short(Math.abs(value) / 100)}`;

// Fit the plot to its container without shrinking type or distorting data points.
const chartResize = new ResizeObserver(changes => {
  for (const {target, contentRect} of changes) {
    const width = Math.floor(contentRect.width);
    if (!width || !target.isConnected || target.dataset.width === String(width)) continue;
    target.dataset.width = width;
    drawTrend(target, width);
  }
});

function lineChart(entries, formatter = compactMoney, label = 'Month', description = 'Monthly net sales', interactive = false) {
  if (!entries.length) return '<p class="empty">No observations. Change the selection to see data.</p>';
  const exact = value => value === null ? 'No record' : formatter === compactMoney ? money(value) : formatter(value);
  const labels = entries.map(([key]) => label === 'Month' ? monthLabel(key) : key);
  const model = entries.map(([, value], index) => [labels[index], value, exact(value)]);
  const unit = formatter === compactMoney ? 'GBP' : formatter(1).slice(-1);
  return `<div class="chart-wrap" data-points="${esc(JSON.stringify(model))}" data-unit="${esc(unit)}"
    data-interactive="${interactive}" role="group" aria-label="${esc(description)}"></div>
    <details class="chart-data"><summary>View chart data</summary>
      <div class="table-scroll"><table><thead><tr><th scope="col">${esc(label)}</th><th scope="col" class="numeric">Value</th></tr></thead>
      <tbody>${model.map(([key,, value])=>`<tr><td>${esc(key)}</td><td class="numeric">${esc(value)}</td></tr>`).join('')}</tbody></table></div>
    </details>`;
}

function drawTrend(target, width) {
  const entries = JSON.parse(target.dataset.points), unit = target.dataset.unit;
  const interactive = target.dataset.interactive === 'true';
  const values = entries.map(([, value]) => value).filter(v => v != null);
  const max = Math.max(...values, 0), min = Math.min(...values, 0);
  const raw = (max - min || 1) / 4;
  const magnitude = Math.pow(10, Math.floor(Math.log10(raw)));
  const step = [1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10].find(s => s * magnitude >= raw) * magnitude;
  const floor = Math.floor(min / step), ceiling = Math.ceil(max / step) || (min === 0 ? 1 : 0);
  const ticks = Array.from({length:ceiling - floor + 1}, (_, i) => (i + floor) * step);
  const tickLabel = value => unit === 'GBP' ? pounds(value) : short(value) + unit;
  const h = width < 450 ? 178 : 220, top = 11, bottom = h-32;
  const left = Math.max(...ticks.map(v => tickLabel(v).length)) * 7 + 14;
  const interval = (width - left - 19) / Math.max(1, entries.length - 1);
  const x = i => entries.length === 1 ? width/2 : left + i * interval;
  const y = v => top + (ceiling - v / step) / (ceiling - floor) * (bottom - top);
  const labels = entries.map(([label], i) => {
    const span = Math.ceil((unit === 'GBP' ? 43 : 44) / interval);
    if (i !== entries.length - 1 && (i % span !== 0 || i + span > entries.length - 1)) return '';
    const text = unit === 'GBP' ? label.split(' ')[0] : label;
    return `<text x="${x(i)}" y="${h-6}" text-anchor="middle">${esc(text)}</text>`;
  });
  // Gaps represent missing country-month observations. Never draw a line across them.
  const runs = [];
  entries.forEach(([, value], i) => {
    if (value == null) return;
    if (entries[i - 1]?.[1] == null) runs.push([]);
    runs.at(-1).push([x(i), y(value)]);
  });
  const peakIndex = entries.findIndex(([, v]) => v === Math.max(...values));
  const selected = interactive && selection.month ? entries.findIndex(([name]) => monthLabel(selection.month) === name) : -1;
  const highlight = selected >= 0 ? selected : peakIndex;
  const caption = index => index < 0 ? 'No records' : `${entries[index][0]} · ${entries[index][2]}`;
  target.innerHTML = `<div class="chart-caption">${esc(caption(highlight))}</div>
    <svg class="line-chart" viewBox="0 0 ${width} ${h}" aria-hidden="true">
      ${ticks.map(v=>`<line x1="${left}" y1="${y(v)}" x2="${width-18}" y2="${y(v)}"/>
        <text x="${left-10}" y="${y(v)+4}" text-anchor="end">${esc(tickLabel(v))}</text>`).join('')}
      ${runs.map(run => `<path class="trend-area" d="M${run.join(' L')} L${run.at(-1)[0]},${y(0)} H${run[0][0]} Z"/>
        <path class="trend-line" d="M${run.join(' L')}"/>`).join('')}
      ${entries.map(([, v], i) => v == null ? '' : `<circle cx="${x(i)}" cy="${y(v)}" r="4" data-index="${i}" />`).join('')}
      ${labels.join('')}
    </svg><div class="chart-targets" style="height:${h}px">
      ${entries.map(([, value], i) => value == null ? '' : `<${interactive ? 'button type="button" aria-pressed="' + (i === selected) + '"' : 'span'}
        data-index="${i}" aria-label="${esc(caption(i))}" style="left:${x(i)}px;width:${Math.min(38, interval)}px"></${interactive ? 'button' : 'span'}>`).join('')}
    </div>`;
  const show = index => {
    target.querySelector('.chart-caption').textContent = caption(index);
    target.querySelectorAll('circle').forEach(c=>c.classList.toggle('highlight', Number(c.dataset.index) === index));
  };
  target.querySelectorAll('.chart-targets > *').forEach(item => {
    const index = Number(item.dataset.index);
    item.onpointerenter = item.onfocus = () => show(index);
    item.onblur = () => show(highlight);
    if (!interactive) return;
    item.onclick = () => {
      selection.month = index === selected ? '' : reportingMonths()[index];
      tablePage = 0;
      setFilters();
      renderContent();
      syncURL();
      $('.chart-wrap').dataset.restoreFocus = index;
    };
  });
  if (target.dataset.restoreFocus) {
    target.querySelector(`.chart-targets [data-index="${target.dataset.restoreFocus}"]`)?.focus({preventScroll:true});
    delete target.dataset.restoreFocus;
  }
  target.onpointerleave = () => show(highlight);
  show(highlight);
}

function reportingMonths() {
  return [...new Set(orders.map(r => r.month))].sort();
}

function retailOverview(rows) {
  const {sales, credits, net, invoices} = analysisCore.aggregate(rows);
  const market = selection.region ? orders.filter(r => r.region === selection.region) : orders;
  const months = new Map(group(market, 'month'));
  const trend = reportingMonths().map(m => [m, months.has(m) ? analysisCore.aggregate(months.get(m)).net : null]);
  const countries = group(rows,'region').map(([g, r]) => {
    const value = analysisCore.aggregate(r).net;
    return [g, value, net > 0 ? pct(value, net) : ''];
  });
  const monthly = group(rows, 'month').map(([month, items]) => ({month, ...analysisCore.aggregate(items)}));
  const total = value => rows.length ? pounds(value) : '—';
  const strip = kpis([
    ['Net merchandise sales', total(net), rows.length ? money(net) : 'No records'],
    ['Positive sales', total(sales), `${fmt(invoices)} sale invoices`],
    ['Credit-note value', total(credits), rows.length ? money(credits) : 'No records', 'risk'],
    ['Credit-value ratio', pct(credits,sales), 'Credits ÷ positive sales']
  ]);
  const overview = panel('Net sales over time','Full year · Select a month to filter this view.',
    lineChart(trend,compactMoney,'Month','Monthly net sales',true));
  const ranking = panel('Country contribution', selection.region ? 'Select the country again to clear the filter.' : 'Top 8 by net sales · Select a country to filter.',
    bars(countries,pounds,'region'));
  return strip + `<div class="two-column">${overview}${ranking}</div>`
    + note('About credit notes','Credits may relate to earlier purchases. The ratio measures credit value relative to positive sales. It cannot estimate how often items were returned.')
    + dataTable(monthly,[{key:'month',title:'Month'},mc('sales','Positive sales'),mc('credits','Credit value'),
      mc('net','Net sales'),nc('invoices','Sale invoices')],'Monthly evidence',
      'Country and month filters affect this view. Customer and cohort views use the global population.','month');
}
