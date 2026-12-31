const { chromium } = require('playwright');
const assert = require('node:assert/strict');
// Synthetic test fixture — never sends AI prompts or modifies live data.
const BASE = process.env.SMARTPYQ_TEST_URL || 'http://127.0.0.1:4173';
const path = require('node:path');
const fs = require('node:fs');
const out = process.env.SMARTPYQ_SCREENSHOTS || path.join(process.cwd(), 'test-results');
fs.mkdirSync(out, {recursive:true});
const viewportSizes = [[320,640],[360,740],[390,844],[430,932],[768,1024],[1024,768],[1280,800],[1440,900],[1920,1080],[844,390]];
const catalog = {paper_count: 3, streams:[{name:'B.Sc',paper_count:3,specializations:[{name:'MSCS',paper_count:3,semesters:[{name:'Semester 5',paper_count:3,subjects:[{name:'Java',paper_count:3}]}]}]}]};
async function instrument(context, status=200){
  await context.route((process.env.SMARTPYQ_FIXTURE_API || 'https://smartpyq-backend.onrender.com/**'), async route => {
    const path = new URL(route.request().url()).pathname;
    if(path.endsWith('/papers/catalog')){
      if(status!==200) return route.fulfill({status,contentType:'application/json',body:'{"detail":"Fixture unavailable"}',headers:{'access-control-allow-origin':'*'}});
      return route.fulfill({json:catalog,headers:{'access-control-allow-origin':'*'}});
    }
    if(path.endsWith('/search')) return route.fulfill({json:{papers:[],questions:[],terms:['Java']},headers:{'access-control-allow-origin':'*'}});
    return route.fulfill({json:{papers:[],items:[],years:[],total:0},headers:{'access-control-allow-origin':'*'}});
  });
  await context.route('https://fonts.googleapis.com/**',r=>r.abort());
  await context.route('https://fonts.gstatic.com/**',r=>r.abort());
}
async function checkLayout(page,name){
 const o=await page.evaluate(()=>({w:document.documentElement.clientWidth,sw:document.documentElement.scrollWidth,overflow:[...document.querySelectorAll('main a,main button,main input')].filter(e=>{let r=e.getBoundingClientRect();return r.width>0&&r.height>0&&(r.left<-2||r.right>innerWidth+2)}).map(e=>e.textContent.trim().slice(0,40)).slice(0,5)}));
 assert.ok(o.sw<=o.w+1,name+' horizontal overflow '+JSON.stringify(o));
 assert.equal(o.overflow.length,0,name+' controls beyond viewport '+JSON.stringify(o));
}
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROME_PATH || undefined,headless:true,args:['--no-sandbox','--disable-dev-shm-usage']});
 const result=[];const errors=[];
 for (const [width,height] of viewportSizes) {
  const ctx=await browser.newContext({viewport:{width,height},hasTouch:width<768,isMobile:width<768,deviceScaleFactor:1,reducedMotion:width===320?'reduce':'no-preference',serviceWorkers:'block'});
  await instrument(ctx);const page=await ctx.newPage();
  page.on('pageerror',e=>errors.push(e.message));
  await page.goto(BASE + '/',{waitUntil:'domcontentloaded'});
  await page.getByRole('heading',{name:'Study with a plan. Prepare with evidence.'}).waitFor({timeout:10000});
  await page.getByText('3 approved papers').waitFor({timeout:5000});
  assert.equal(await page.locator('.sp-intro').count(),0,'first visit should not be blocked');
  assert.equal(await page.locator('.study-course').count(),4);
  assert.equal(await page.locator('.study-course').first().getAttribute('data-available'),'yes');
  await checkLayout(page,'home '+width);
  if(width<768){
   assert.ok(await page.locator('.mtb').isVisible());
   const pos=await page.evaluate(()=>({course:document.querySelector('.study-courses').getBoundingClientRect().top,desk:document.querySelector('.study-desk').getBoundingClientRect().top}));
   assert.ok(pos.course<pos.desk);
  }else assert.ok(await page.locator('.fh__nav').isVisible());
  if(width===390||width===1440) {
   await page.screenshot({path:path.join(out,'smartpyq-home-'+width+'.png')});
   await page.getByRole('searchbox',{name:'Search papers and questions'}).fill('Java');
   await page.locator('.study-search button').click();
   await page.waitForURL('**/search?q=Java');
   await page.getByRole('heading',{name:'Search papers & questions'}).waitFor({timeout:8000});
   await checkLayout(page,'search '+width);
   await page.goto(BASE + '/');await page.locator('.study-course').first().click();
   await page.waitForURL('**/pyq?stream=bsc');await page.waitForTimeout(350);await checkLayout(page,'library '+width);
   await page.goto(BASE + '/ai?mode=plan');await page.getByRole('textbox',{name:'Ask the AI assistant'}).waitFor({timeout:10000});
   await checkLayout(page,'AI '+width);await page.screenshot({path:path.join(out,'smartpyq-ai-'+width+'.png')});
   await page.getByRole('textbox',{name:'Ask the AI assistant'}).fill('Explain Java inheritance');
   assert.ok(await page.getByRole('button',{name:'Send message'}).isEnabled());
   await page.getByRole('button',{name:'Attach files or images'}).waitFor();
   await page.locator('input[type=file]').setInputFiles({name:'example.txt',mimeType:'text/plain',buffer:Buffer.from('Test fixture for attachments.')});
   await page.getByText('example.txt',{exact:true}).waitFor();
   await page.getByRole('button',{name:'Remove example.txt'}).click();
   await page.goto(BASE + '/');
   await page.getByRole('button',{name:'Watch intro'}).click();
   await page.locator('.sp-intro').waitFor({timeout:10000});await page.keyboard.press('Escape');
   await page.locator('.sp-intro').waitFor({state:'detached'});
   if(width===1440){
    await page.getByRole('button',{name:'Ask SmartPYQ',exact:true}).click();
    await page.getByRole('dialog',{name:'Ask SmartPYQ assistant'}).waitFor({timeout:10000});
    await page.getByRole('button',{name:'Close chat',exact:true}).last().click();
    await page.getByRole('dialog',{name:'Ask SmartPYQ assistant'}).waitFor({state:'detached'});
   }
  }
  if(width===390 || width===1440){
    await page.goto(BASE + '/profile?tab=saved');
    await page.locator('#main-content').waitFor();
    await page.waitForTimeout(250);
    await checkLayout(page,'profile '+width);
    await page.goto(BASE + '/my-papers'); await page.waitForTimeout(250); await checkLayout(page,'contribute '+width);
    await page.goto(BASE + '/admin'); await page.waitForURL('**/admin/login'); await checkLayout(page,'admin login '+width);
  }
  result.push({width,height,status:'pass'});console.log('PASS',width,height);await ctx.close();
 }
 const errCtx=await browser.newContext({viewport:{width:390,height:844},serviceWorkers:'block'});
 await instrument(errCtx,500);const p=await errCtx.newPage();await p.goto(BASE + '/');
 await p.getByText("Couldn't load library availability.",{exact:false}).waitFor({timeout:10000});
 assert.ok(await p.locator('.study-course').first().isVisible()); await p.locator('.study-course').first().click(); await p.waitForURL('**/pyq?stream=bsc');console.log('PASS catalog-error navigation');
 assert.deepEqual(errors,[],'JavaScript errors');
 await browser.close();console.log(JSON.stringify({viewports:result,errors},null,2));
})().catch(e=>{console.error(e);process.exit(1)});
