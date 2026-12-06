const decisionState = {
  values: {},
  defaults: {},
  value(key) { return this.values[key] ?? this.defaults[key]; },
  read(params) {
    for (const key of Object.keys(this.defaults)) if (params.has(key)) this.values[key] = params.get(key);
  },
  write(params) {
    for (const [key, value] of Object.entries(this.values)) {
      if (value !== this.defaults[key]) params.set(key, value);
    }
  },
  reset() { this.values = {}; },
};

function decisionSelect(key, title, choices) {
  const value = decisionState.value(key);
  return `<label>${esc(title)}<select data-decision="${esc(key)}">${choices.map(([id, label]) =>
    `<option value="${esc(id)}"${String(value) === String(id) ? ' selected' : ''}>${esc(label)}</option>`).join('')}</select></label>`;
}

function bindDecisionControls() {
  const controls = document.querySelectorAll('[data-decision]');
  controls.forEach(control => control.onchange = () => {
    if (control.reportValidity && !control.reportValidity()) return;
    const key = control.dataset.decision;
    decisionState.values[key] = control.value;
    tableState = {};
    tablePage = 0;
    renderContent();
    syncURL();
    document.querySelector(`[data-decision="${key}"]`)?.focus({preventScroll: true});
  });
}

function simpleTable(headings, entries) {
  if (!entries.length) return '<p class="empty">No records in this selection. Change the period or clear the filters.</p>';
  return `<div class="table-scroll decision-table"><table><thead><tr>${headings.map(h =>
    `<th scope="col">${esc(h)}</th>`).join('')}</tr></thead><tbody>${entries.map(([label, ...cells]) =>
    `<tr><th scope="row">${esc(label)}</th>${cells.map(value => `<td>${esc(value ?? 'N/A')}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
}

function decisionBridge(entries, formatter, unit) {
  const bounds = entries.flatMap(([,value,start=0]) => [start,start+value]);
  const min = Math.min(0,...bounds), max = Math.max(1,...bounds), span = max-min;
  return `<div class="table-scroll decision-bridge"><table><thead><tr><th scope="col">Component</th>
    <th scope="col">${esc(unit)}</th><th scope="col">Magnitude</th></tr></thead><tbody>
    ${entries.map(([label, value, start = 0]) => `<tr><th scope="row">${esc(label)}</th>
    <td class="numeric">${esc(formatter(value))}</td><td aria-hidden="true"><span class="decision-bar ${value < 0 ? 'adverse' : ''}"
    style="--decision-width:${Math.abs(value) / span * 100}%;margin-inline-start:${(Math.min(start,start+value)-min) / span * 100}%"></span></td></tr>`).join('')}
    </tbody></table></div>`;
}

function waterfall(start, effects, end) {
  let running = start;
  return [['Starting value', start], ...effects.map(([label, delta]) => {
    const previous = running;
    running += delta;
    return [label, delta, previous];
  }), ['Ending value', end]];
}

const ratioText = value => value == null ? 'N/A' : `${fmt(value * 100, 2)}%`;
const moneyText = value => value == null ? 'N/A' : money(value);
const decimal = (key, title, digits = 1) => ({key, title, numeric: true, format: v => v == null ? 'N/A' : fmt(v,digits)});
const ratioColumn = (key, title) => ({key, title, numeric: true, format: ratioText});
const signed = (value, format) => `${value > 0 ? '+' : ''}${format(value)}`;
const difference = (a, b, format) => a == null || b == null ? 'N/A' : signed(b-a, format);

Object.assign(decisionState.defaults, {base:'2011-06', next:'2011-09', length:'3', priority:'segments'});
let retailDecisionData;
function loadDecisionData(payload) { retailDecisionData = payload; }

function retailGrowth(rows) {
  const months = [...new Set(orders.map(r => r.month))].sort();
  const options = months.map(m => [m, m]);
  const controls = `<div class="decision-controls">${decisionSelect('base','Baseline start',options)}
    ${decisionSelect('next','Comparison start',options)}${decisionSelect('length','Months per period',months.map((_,i) => [i+1,i+1]))}</div>`;
  const result = analysisCore.compare(rows, months, decisionState.value('base'), decisionState.value('next'), Number(decisionState.value('length')));
  if (!result) return controls + note('Choose comparable periods','The baseline must end before the comparison begins. Both periods must fit inside the twelve complete reporting months.','risk');
  const {base,next,left,right,markets,totals,growth} = result;
  if (!markets.length) return controls + note('No sales records','Select another country or choose periods with recorded sales or credits.');
  const effects = [['Invoice volume',totals.volume],['Average invoice value',totals.value],['Credit-note change',totals.credits],['New markets',totals.newMarket]];
  const largest = [...effects].sort((a,b) => Math.abs(b[1])-Math.abs(a[1]))[0];
  const ranked = [...markets].sort((a,b)=>Math.abs(b.change)-Math.abs(a.change));
  const leading = markets.length > 1 ? `<p><button class="text-button" type="button" data-bar="${esc(ranked[0].region)}" data-key="region">Inspect ${esc(ranked[0].region)} monthly evidence</button></p>` : '';
  return note('What changed', `Net sales moved by ${money(totals.change)} (${ratioText(growth)}). ${largest[0]} was the largest accounting component at ${money(largest[1])}.`) + controls
    + kpis([['Net sales',money(next.net),`Baseline ${money(base.net)} · ${signed(totals.change,money)}`],
      ['Sale invoices',fmt(next.invoices),`Baseline ${fmt(base.invoices)} · ${difference(base.invoices,next.invoices,fmt)}`],
      ['Average positive invoice',moneyText(next.aiv),`Baseline ${moneyText(base.aiv)} · ${difference(base.aiv,next.aiv,money)}`],
      ['Credit-to-sales ratio',ratioText(next.creditRate),`Baseline ${ratioText(base.creditRate)} · ${difference(base.creditRate,next.creditRate,v=>fmt(v*100,2)+' pp')}`]])
    + panel('Net-sales bridge',`${left[0]} to ${left.at(-1)} compared with ${right[0]} to ${right.at(-1)}. Country effects sum to the full change. Residual: ${money(totals.residual)}.`,
      decisionBridge(waterfall(base.net,effects,next.net),money,'GBP'))
    + panel('Monthly evidence','Use the country filter above to drill into a market.',
      leading + lineChart(group(rows.filter(r => left.includes(r.month) || right.includes(r.month)),'month').sort().map(([month,r]) => [month,analysisCore.aggregate(r).net])))
    + dataTable(ranked,[{key:'region',title:'Country'},mc('change','Net change'),ratioColumn('growth','Growth'),mc('volume','Invoice volume'),
      mc('value','Invoice value'),mc('credits','Credit change'),mc('newMarket','New market')],
      'Country contributions','Initially ranked by magnitude of change. A missing or nonpositive baseline has no growth percentage.')
    + panel('How the bridge works','A positive-sale invoice is counted once. Credit notes are reporting-period events, separate from original purchases.',
      `<a class="inline-link" href="${config.repo}/blob/main/sql/14_country_sales_bridge.sql">Read the source SQL</a>`);
}

function customerPriorities() {
  const customers = unpack(data.customers), {curve,top,topSales,total,inactive} = analysisCore.priorities(customers);
  const {eligible,repeat} = retailDecisionData.repeat90;
  const sortedMedian = (rows,key) => {
    const values = rows.map(r => r[key]).sort((a,b) => a-b), i = Math.floor(values.length/2);
    return values.length % 2 ? values[i] : (values[i-1]+values[i])/2;
  };
  const verification = retailDecisionData.concentration;
  const controls = `<div class="decision-controls">${decisionSelect('priority','Evidence to review', [['segments','Segment scorecard'],['inactive','High-value inactive customers']])}</div>`;
  const list = decisionState.value('priority') === 'inactive';
  const segmentRows = group(customers,'segment').map(([segment,r]) => ({segment,n:r.length,share:r.length/customers.length,
    sales:sum(r,'sales'),recency:sortedMedian(r,'recency_days'),frequency:sortedMedian(r,'frequency'),spend:sortedMedian(r,'sales'),
    action: segment === 'High value inactive' ? 'Review for a reactivation pilot' : segment === 'Champions' ? 'Review loyalty opportunities' :
      segment === 'One-time buyers' ? 'Investigate second-purchase barriers' : 'Monitor purchase patterns'}));
  return note('Start with high-value inactive customers', `${fmt(inactive.length)} customers meet the historic RFM rule. Consider a reactivation pilot with a holdout before claiming lift.`)
    + kpis([['Known customers',fmt(verification.customers),'Positive purchase history'],['90-day repeat buyers',fmt(repeat),`${fmt(eligible)} fully observed customers`],
      ['90-day repeat rate',pct(repeat,eligible),'Global eligible population'],['Top-decile sales share',pct(topSales,total),`${fmt(top)} customers · identified positive sales`]])
    + panel('Customer spend concentration','Cumulative share of identified positive sales, ordered by descending customer spend.',
      lineChart(curve.map(([n,rate]) => [fmt(n),rate*100]),v=>fmt(v,1)+'%','Customers','Cumulative identified sales share'))
    + controls + (list
      ? dataTable(inactive.map((r,i) => ({id:`RFM-${String(i+1).padStart(3,'0')}`, recency:r.recency_days,frequency:r.frequency,sales:r.sales})),
        [{key:'id',title:'Review reference'},nc('recency','Days since purchase'),nc('frequency','Invoices'),mc('sales','Historical positive sales')],
        'High-value inactive review','Review references are local to this ranked snapshot. The export omits source customer IDs.','sales')
      : dataTable(segmentRows,[{key:'segment',title:'Segment'},nc('n','Customers'),ratioColumn('share','Customer share'),mc('sales','Positive sales'),
        decimal('recency','Median recency'),decimal('frequency','Median invoices'),mc('spend','Median spend'),{key:'action',title:'Suggested action'}],
        'Segment scorecard','Historical global RFM snapshot. Suggested actions are hypotheses for investigation.','sales'))
    + panel('Cohort follow-up','The 90-day result uses first observed purchase and includes only complete follow-up windows.',
      simpleTable(['First observed month','Repeat buyers','Eligible customers','Repeat rate'],retailDecisionData.cohort90.map(r =>
        [r.month,fmt(r.repeat),fmt(r.eligible),pct(r.repeat,r.eligible)]))
      + '<a class="inline-link" href="?view=cohorts">Open monthly retention heatmap</a>');
}

function repeatIntelligence() {
  const model = retailDecisionData.repeatModel;
  if (!model) return note('Model evaluation pending','Run the repeat-purchase training script against the validated invoice database to generate evaluation evidence.');
  const {test} = model.splits;
  const [[tn,fp],[fn,tp]] = model.confusion;
  return note('Repeat purchase propensity',`${esc(model.model)} was selected using the validation window. The highest-scoring decile repeated at ${ratioText(model.topDecilePrecision)} versus ${ratioText(model.prevalence)} across the held-out population.`)
    + kpis([['Held-out customers',fmt(test.customers),`Cutoff ${test.cutoff} · through ${test.end} exclusive`],
      ['Average precision',ratioText(model.averagePrecision),`Prevalence ${ratioText(model.prevalence)} · rule AP ${ratioText(model.ruleAP)}`],
      ['ROC AUC',fmt(model.rocAUC,3),'Held-out ranking discrimination'],['Top-decile lift',fmt(model.topDecileLift,2)+'×','Versus held-out prevalence']])
    + panel('Lift by score decile','Decile 1 is the highest propensity. Compare observed repeat rate with mean predicted probability to check calibration.',
      lineChart(model.deciles.map(d=>[String(d.rank),d.lift]),v=>fmt(v,2)+'×','Score decile','Lift by score decile')
      + simpleTable(['Score decile','Customers','Mean score','Observed repeat','Lift'],model.deciles.map(d=>
        [String(d.rank),fmt(d.customers),ratioText(d.meanScore),ratioText(d.observed),fmt(d.lift,2)+'×'])))
    + panel('Validation and held-out evidence',`The validation threshold was ${ratioText(model.threshold)}. Test precision: ${ratioText(model.precision)}. Test recall: ${ratioText(model.recall)}. Brier score: ${fmt(model.brier,3)}.`,
      simpleTable(['Split','Purchase cutoff','End exclusive','Eligible','Repeat buyers'],Object.entries(model.splits).map(([name,s])=>
        [name,s.cutoff,s.end,fmt(s.customers),fmt(s.positives)]))
      + simpleTable(['Actual class','Predicted no repeat','Predicted repeat'],[['No repeat',fmt(tn),fmt(fp)],['Repeat',fmt(fn),fmt(tp)]])
      + simpleTable(['Threshold','Predicted repeat','Precision','Recall'],model.thresholdTradeoff.map(t=>
        [`${ratioText(t.threshold)}${t.threshold===model.threshold?' (validation choice)':''}`,fmt(t.predicted),ratioText(t.precision),ratioText(t.recall)]))
      + '<p class="explanation">Use a randomized holdout to measure whether an intervention changes purchase behaviour. This model estimates historical repeat propensity among known customers.</p>');
}

function decisionView(view,rows) {
  if (view === 'sales-rca') return retailGrowth(rows);
  if (view === 'priorities') return customerPriorities();
  if (view === 'repeat-model') return repeatIntelligence();
  return null;
}
