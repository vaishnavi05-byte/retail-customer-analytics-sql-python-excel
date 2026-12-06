const analysisCore = (() => {
  function aggregate(rows) {
    const totals = rows.reduce((a, r) => ({
      sales: a.sales + r.sales, credits: a.credits + r.credits, invoices: a.invoices + r.invoices,
    }), {sales: 0, credits: 0, invoices: 0});
    return {...totals, net: totals.sales - totals.credits,
      aiv: totals.invoices ? totals.sales / totals.invoices : null,
      creditRate: totals.sales ? totals.credits / totals.sales : null};
  }

  function bridge(base, next) {
    // Round one derived component to pence and assign the remainder to value.
    // Source cash values and the reconciliation identity stay exact.
    const volume = base.invoices ? Math.round((next.invoices - base.invoices) * base.aiv) : 0;
    const newMarket = base.invoices ? 0 : next.sales;
    const value = next.sales - base.sales - volume - newMarket;
    const credits = base.credits - next.credits;
    const change = next.net - base.net;
    return {volume, value, credits, newMarket, change,
      growth: base.net > 0 ? change / base.net : null,
      residual: change - volume - value - credits - newMarket};
  }

  function compare(rows, months, start, end, length) {
    const first = months.indexOf(start), second = months.indexOf(end);
    if (!Number.isInteger(length) || length < 1 || first < 0 || second < 0 ||
        first + length > second || second + length > months.length) return null;
    const left = months.slice(first, first + length), right = months.slice(second, second + length);
    const baseRows = rows.filter(r => left.includes(r.month)), nextRows = rows.filter(r => right.includes(r.month));
    const base = aggregate(baseRows), next = aggregate(nextRows);
    const regions = [...new Set([...baseRows, ...nextRows].map(r => r.region))].sort();
    const markets = regions.map(region => ({region,
      ...bridge(aggregate(baseRows.filter(r => r.region === region)), aggregate(nextRows.filter(r => r.region === region)))}));
    const totals = Object.fromEntries(['volume', 'value', 'credits', 'newMarket', 'change', 'residual']
      .map(key => [key, markets.reduce((n, r) => n + r[key], 0)]));
    return {base, next, left, right, markets, totals, growth: bridge(base, next).growth};
  }

  function priorities(customers) {
    const ranked = [...customers].sort((a, b) => b.sales - a.sales || String(a.id).localeCompare(String(b.id)));
    const total = ranked.reduce((n, r) => n + r.sales, 0), top = Math.ceil(ranked.length / 10);
    let running = 0;
    const curve = [];
    for (const [i, r] of ranked.entries()) {
      running += r.sales;
      if ((i + 1) % Math.max(1, top) === 0 || i === ranked.length - 1) curve.push([i + 1, total ? running / total : 0]);
    }
    return {curve, total, top, topSales: ranked.slice(0, top).reduce((n, r) => n + r.sales, 0),
      inactive: ranked.filter(r => r.segment === 'High value inactive')};
  }

  return {aggregate, bridge, compare, priorities};
})();
if (typeof module !== 'undefined') module.exports = analysisCore;
