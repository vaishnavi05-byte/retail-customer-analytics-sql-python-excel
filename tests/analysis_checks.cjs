const assert = require('node:assert/strict');
const core = require('../web/analysis-core.js');
const snapshot = require('../web/data.json');
const evidence = require('../web/analysis-data.json');
const unpack = ({columns, rows}) => rows.map(r => Object.fromEntries(columns.map((c, i) => [c, r[i]])));
const orders = unpack(snapshot.orders), months = [...new Set(orders.map(r => r.month))].sort();
const uk = core.compare(orders.filter(r => r.region === 'United Kingdom'), months, '2011-06', '2011-09', 3);
assert.deepEqual(uk.totals, {volume: 91138852, value: 40329551, credits: -3504508,
  newMarket: 0, change: 127963895, residual: 0});
assert.equal((uk.growth * 100).toFixed(2), '74.20');
for (const region of new Set(orders.map(r => r.region))) {
  const r = core.compare(orders.filter(o => o.region === region), months, '2011-06', '2011-09', 3);
  assert.equal(r.totals.change, r.next.net - r.base.net);
  assert.equal(r.totals.residual, 0);
}
assert.equal(core.compare(orders, months, '2011-06', '2011-07', 3), null);
assert.equal(core.compare(orders, months, '2011-09', '2011-06', 3), null);
const absent = core.aggregate([]), observed = core.aggregate([{sales: 1000, credits: 100, invoices: 1}]);
assert.equal(absent.aiv, null);
assert.equal(core.bridge(absent, observed).growth, null);
assert.equal(core.bridge(absent, observed).newMarket, 1000);
assert.equal(core.bridge(observed, absent).residual, 0);
const p = core.priorities(unpack(snapshot.customers));
assert.equal(evidence.concentration.customers, 4293);
assert.equal(p.inactive.length, 108);
assert.equal(p.top, 430);
assert.equal(p.topSales, evidence.concentration.top_decile_sales_pence);
assert.equal((p.topSales / p.total * 100).toFixed(2), '60.51');
assert.deepEqual(evidence.repeat90, {eligible: 3321, repeat: 1496});
if (evidence.repeatModel) {
  const m = evidence.repeatModel;
  assert.equal(m.deciles.reduce((n, d) => n + d.customers, 0), m.splits.test.customers);
  assert.equal(m.confusion.flat().reduce((n, count) => n + count, 0), m.splits.test.customers);
  assert.equal(m.topDecileLift, m.topDecilePrecision / m.prevalence);
  const threshold = m.thresholdTradeoff.find(r => r.threshold === m.threshold);
  assert.equal(threshold.precision, m.precision);
  assert.equal(threshold.recall, m.recall);
  for (const [earlier, later] of [['train', 'validation'], ['validation', 'test']]) {
    assert.ok(m.splits[earlier].end <= m.splits[later].cutoff);
  }
}
console.log('Retail decision checks passed');
