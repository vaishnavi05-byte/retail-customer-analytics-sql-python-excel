// Run with Node.js and Playwright installed. BROWSER_PATH optionally points to Chromium.
// Set RETAIL_URL to also verify a running server. All other checks use local files and mock API responses.
const assert = require('node:assert/strict');
const path = require('node:path');
const {chromium} = require('playwright');
const snapshot = require('../web/analyst-snapshot.json');
const {views} = require('../web/config.json');

async function capture(page, name) {
  if (!process.env.RETAIL_CAPTURE) return;
  await page.screenshot({path:path.join(process.env.RETAIL_CAPTURE, name + '.png'), animations:'disabled'});
}

// STUDIO_URL optionally exercises the same view inside the shared project navigation.
async function verifyConcentration(page, root) {
  const open = async query => {
    await page.goto(root + '?view=concentration&' + query);
    await page.waitForSelector('#rank-cursor');
  };
  const current = () => new URL(page.url()).searchParams;
  await open('n=100&region=France&month=2011-06');
  assert.equal(await page.locator('#sku-share').innerText(),'31.55%');
  assert.match(await page.locator('#sku-amount').innerText(),/£2,950,583.74/);
  assert.match(await page.locator('#sku-difference').innerText(),/7.82/);
  assert.equal(await page.locator('#sku-count').inputValue(),'100');
  await page.click('#pin-rank');
  assert.equal(current().get('pin'),'100');
  assert.equal(current().get('region'),null);
  await page.click('[data-rank="50"]');
  assert.equal(current().get('n'),'50');
  assert.match(await page.locator('#sku-difference').innerText(),/−11.02/);
  await page.reload();
  await page.waitForSelector('#rank-cursor');
  assert.match(await page.locator('#sku-comparison').innerText(),/100/);
  assert.equal(await page.locator('#sku-share').innerText(),'20.53%');
  await page.click('#pin-rank');
  assert.equal(current().get('pin'),null);
  await page.fill('#sku-count','250');
  await page.press('#sku-count','Enter');
  assert.equal(await page.locator('#sku-share').innerText(),'50.46%');
  await page.press('#sku-slider','ArrowRight');
  assert.equal(await page.locator('#sku-count').inputValue(),'251');
  await page.press('#sku-slider','End');
  assert.equal(await page.locator('#sku-count').inputValue(),'1000');
  assert.ok(await page.locator('#sku-more').isDisabled());
  assert.match(await page.locator('#sku-change').innerText(),/1,001–1,050/);
  await page.press('#sku-slider','Home');
  assert.equal(await page.locator('#sku-share').innerText(),'1.70%');
  assert.ok(await page.locator('#sku-less').isDisabled());
  await page.click('#sku-more');
  assert.equal(current().get('n'),'2');
  const curve = await page.locator('#sku-curve').boundingBox();
  await page.mouse.move(curve.x+44,curve.y+60);
  await page.mouse.down();
  await page.mouse.move(curve.x+44+(curve.width-64)/2,curve.y+76,{steps:5});
  await page.mouse.up();
  await page.waitForURL(/n=50[01]/);
  assert.ok(Math.abs(Number(current().get('n'))-500)<=1);
  await page.locator('.rank-milestones button').nth(1).click();
  assert.equal(current().get('n'),'246');
  await page.click('#pin-rank');
  await page.click('.rank-presets [data-rank="500"]');
  assert.equal(await page.locator('#sku-share').innerText(),'67.44%');
  assert.equal(await page.locator('#rank-table #table-count').innerText(),'1–10 of 1,000 records');
  await page.click('.rank-method summary');
  assert.match(await page.locator('#rank-binding').innerText(),/500/);
  await open('n=-1&pin=invalid');
  assert.equal(current().get('n'),'100');
  assert.equal(current().has('pin'),false);
  if (root === process.env.STUDIO_URL) {
    await page.click('#pin-rank');
    await page.click('[data-rank="500"]');
    await capture(page,'pinned-desktop');
    await page.setViewportSize({width:390,height:844});
    await page.reload();
    await page.waitForSelector('#rank-cursor');
    assert.equal(await page.locator('#sku-share').innerText(),'67.44%');
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth-innerWidth),0);
    await capture(page,'pinned-mobile');
  }
}

async function test() {
  const browser = await chromium.launch({executablePath:process.env.BROWSER_PATH || undefined});
  const errors = [], questions = [];
  try {
    const page = await browser.newPage({viewport:{width:1440,height:900},reducedMotion:'reduce'});
    page.setDefaultTimeout(6000);
    page.on('pageerror', error => errors.push(error.message));
    let offline = false;
    const origin = 'http://retail.test';
    await page.route(origin + '/**', async route => {
      const request = route.request(), pathname = new URL(request.url()).pathname;
      if (pathname === '/api/health') {
        return offline ? route.fulfill({status:404}) : route.fulfill({json:{status:'ok'}});
      }
      if (pathname === '/api/analyse') {
        const payload = request.postDataJSON();
        questions.push(payload);
        if (payload.question === 'connection lost') return route.abort();
        const example = snapshot.examples.find(x => x.question === payload.question);
        if (!example) return route.fulfill({status:422,json:{detail:'Unknown question <b>try again</b>'}});
        return route.fulfill({json:{...example,engine:'Test engine'}});
      }
      const file = path.basename(pathname) || 'index.html';
      return route.fulfill({path:path.resolve(__dirname,'../web',pathname.startsWith('/assets/')?'assets':'',file)});
    });

    await page.goto(origin);
    await page.waitForSelector('.chart-targets button');
    assert.equal(await page.locator('.chart-targets button').count(), 12);
    await page.locator('.chart-targets button').last().click();
    assert.equal(new URL(page.url()).searchParams.get('month'),'2011-11');
    assert.match(await page.locator('.kpis').innerText(), /1,432,731.70/);
    await page.click('[data-bar="United Kingdom"]');
    assert.equal(new URL(page.url()).searchParams.get('region'),'United Kingdom');
    await page.click('#ask-analyst');
    await page.waitForSelector('#question');
    await capture(page,'analyst-start');
    await page.click('#analyst-suggestions button');
    await page.waitForSelector('.finding');
    assert.deepEqual(questions,[{question:snapshot.examples[0].question}]);
    assert.equal(await page.locator('.finding').count(),snapshot.examples[0].findings.length);
    assert.match(await page.locator('.answer').innerText(),/9,350,947.21/);
    await capture(page,'analyst-answer');
    const product = page.locator('.finding').nth(1);
    await product.locator('summary').click();
    assert.match(await product.innerText(),/LIMIT :n/);
    assert.match(await product.innerText(),/"n": 100/);
    await page.click('#clear-analyst');
    await page.fill('#question','unsupported');
    await page.press('#question','Enter');
    await page.waitForSelector('#analyst-error:not(:empty)');
    assert.equal(await page.locator('#analyst-error').textContent(),'Unknown question <b>try again</b>');
    assert.equal(await page.locator('#analyst-error b').count(),0);
    await page.fill('#question','connection lost');
    await page.press('#question','Enter');
    await page.getByText('No answer received.',{exact:false}).waitFor();
    await page.keyboard.press('Escape');
    assert.equal(await page.evaluate(()=>document.activeElement.id),'ask-analyst');
    await page.click('#reset');
    assert.equal(await page.locator('#table-body tr').count(),10);
    await page.click('#next-page');
    assert.equal(await page.locator('#table-body tr').count(),2);
    await page.click('#previous-page');
    await page.selectOption('[data-filter="region"]','Bahrain');
    assert.ok(await page.locator('#table-body tr').count() < 10);
    await page.click('#reset');

    await verifyConcentration(page,origin);
    for (const width of [320,390,768,1024,1280,1440]) {
      await page.setViewportSize({width,height:844});
      for (const {id,title} of views) {
        await page.click(`[data-view="${id}"]`);
        assert.equal(await page.locator('#page-title').textContent(),title);
        if(id==='concentration') await page.waitForSelector('#rank-cursor');
        const extra = await page.evaluate(()=>document.documentElement.scrollWidth-innerWidth);
        assert.equal(extra,0,`${id} overflows by ${extra}px at ${width}px`);
      }
    }
    await page.click('[data-view="customers"]');
    await page.fill('#table-search','Champions');
    await page.click('[data-detail]');
    assert.ok(await page.locator('.detail').isVisible());
    await page.click('#close-detail');
    assert.equal(await page.locator('.detail').count(),0);
    offline = true;
    await page.setViewportSize({width:390,height:844});
    await page.goto(origin);
    await page.click('#ask-analyst');
    await page.waitForSelector('.finding');
    assert.equal(await page.locator('#question').isVisible(),false);
    await capture(page,'analyst-static');
    await page.getByText(snapshot.examples[1].question,{exact:true}).first().click();
    await page.locator('.finding summary').first().click();
    assert.match(await page.locator('.finding').first().innerText(),/"n": 50/);
    await capture(page,'analyst-sql');
    assert.equal(questions.length,3);
    offline = false;
    await page.click('#analyst-suggestions button');
    await page.waitForSelector('#question');
    await page.keyboard.press('Escape');
    if (process.env.RETAIL_URL) {
      await page.goto(process.env.RETAIL_URL);
      await page.click('#ask-analyst');
      await page.waitForSelector('#question');
      for (const sample of snapshot.examples) {
        await page.fill('#question',sample.question);
        await page.press('#question','Enter');
        await page.waitForSelector('.finding',{timeout:30000});
        assert.equal(await page.locator('.answer').innerText(),sample.summary);
        if (sample.goal === 'brief') {
          assert.equal(await page.locator('#analyst-result a').getAttribute('href'),'/api/brief');
          await capture(page,'live-brief-mobile');
          await page.setViewportSize({width:1440,height:900});
          await capture(page,'live-brief-desktop');
        }
      }
    }
    if (process.env.STUDIO_URL) await verifyConcentration(page,process.env.STUDIO_URL);
    assert.deepEqual(errors,[]);
    console.log('Retail interface passed all eight views at six widths, chart filters, table, analyst, errors and offline mode.' +
      (process.env.RETAIL_URL ? ' Live answers also matched all saved examples.' : ''));
  } finally {
    await browser.close();
  }
}

test().catch(error=>{ console.error(error); process.exitCode=1; });
