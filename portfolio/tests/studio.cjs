// Run with the local studio active. NODE_PATH may point to a shared Playwright install.
const {chromium}=require('playwright');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const origin=process.env.STUDIO_URL||'http://127.0.0.1:8787/';
const tasks=[
 ['retail','?view=concentration&n=100','Give me an executive summary','31.55%','What share of revenue came from the top 75 products?','26.43%'],
 ['delivery','?view=priority','Compare Rio de Janeiro and São Paulo on late deliveries','12.11%','What is the overall late rate?','6.77%'],
 ['pharma','','Compare 5 vs 10 vs 20 reviews','39.71%','How many alerts did we have in December 2025?','253'],
 ['hospital','','What changes if we review 1+ instead of 3+ prior stays?','20.11%',"What's the overall readmission rate?",'8.97%']
];
async function test(){
 const browser=await chromium.launch({executablePath:process.env.BROWSER_PATH||undefined});
 const errors=[];
 try{
  for(const width of [1440,390,320,768]){
   const page=await browser.newPage({viewport:{width,height:width>800?940:844},reducedMotion:'reduce',hasTouch:width<600});
   page.setDefaultTimeout(6500);
   page.on('pageerror',e=>errors.push(e.message));
   page.on('response',r=>{if(r.status()>=400&&r.status()!==422)errors.push([r.status(),r.url()])});
   for(const [k,query,q,expected,next,expected2] of tasks){
    await page.goto(origin+k+'/'+query,{waitUntil:'load'});
    await page.evaluate(()=>document.fonts.ready);
    const host=page.locator('portfolio-navigation');
    const find=s=>host.locator(s);
    const save=async suffix=>{if([1440,390].includes(width))await page.screenshot({path:'review/'+k+'-'+width+suffix+'.png',animations:'disabled'})};
    await find('.ask').waitFor();
    if(k==='retail')await page.getByText(/31\.55%/).first().waitFor({state:'attached'});
    if(k==='pharma')await page.locator('#report').waitFor();
    if(k==='delivery')await page.locator('.priority-summary').first().waitFor({state:'attached'});
    await page.waitForTimeout(150);
    assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),k+' page overflow '+width);
    assert(await find('nav').evaluate(el=>el.scrollWidth<=el.clientWidth+1),k+' navigation overflow '+width);
    await save('');
    if(width===768)await page.keyboard.press('Control+k');else await find('.ask').click();
    await find('.prompts button').first().waitFor();
    await find('textarea').fill(q);
    await find('.go').click();
    await find('.lead').waitFor();
    assert((await find('.lead').innerText()).includes(expected),k+' wrong summary');
    await save('-ask');
    await find('details summary').first().click();
    assert(await find('details[open] table').first().isVisible(),k+' missing evidence');
    assert(await find('main').evaluate(el=>el.scrollWidth<=el.clientWidth+2),k+' analyst overflow '+width);
    if(width===1440){
      const saved=page.waitForEvent('download');await find('#save').click();
      const file=await saved;
      const text=fs.readFileSync(await file.path(),'utf8');
      assert(text.includes(expected)&&text.includes('<table>')&&!text.includes('<script'));
      await file.saveAs('review/'+k+'-analysis.html');
      await find('textarea').fill(next);await find('textarea').press('Enter');
      await find('#previous').waitFor();
      assert((await find('.lead').innerText()).includes(expected2),k+' second answer');
      await find('#previous').click();
      assert((await find('.lead').innerText()).includes(expected),k+' history');
      await find('.prompts button').first().click();
      await find('#previous').waitFor();
      await find('#reset').click();
      await find('textarea').fill('What is tomorrow’s weather?');
      await find('.go').click();
      await find('#error:not(:empty)').waitFor();
      assert.equal(await find('.lead').count(),0);
    }
    await page.keyboard.press('Escape');
    await find('dialog').waitFor({state:'hidden'});
    if(width===390){
      const target=k==='delivery'?'pharma':'delivery';
      await find('select').selectOption(target);
      await page.waitForURL('**/'+target+'/**');
    }
    console.log(k,width,'ok');
   }
   await page.close();
  }
  assert.deepEqual(errors,[]);
 }finally{await browser.close()}
}
test().catch(e=>{console.error(e);process.exitCode=1});
