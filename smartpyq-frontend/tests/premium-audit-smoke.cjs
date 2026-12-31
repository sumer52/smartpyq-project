// Run against the built app with a fully synthetic backend; no real writes.
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const base = process.env.SMARTPYQ_TEST_URL || 'http://127.0.0.1:4173';
const paper = {id:123, title:'Fixture Java 2023', subject:'Java', stream:'B.Sc', semester:'sem5', specialization:'MSCS', year:2023, status:'approved'};
const catalog = {paper_count:1,streams:[{name:'B.Sc',paper_count:1,specializations:[]}]};
const group = {id:1,subject:'Java',frequency:3,representative_text:'Explain inheritance'};
(async () => {
  const browser = await chromium.launch({executablePath:process.env.CHROME_PATH || undefined,headless:true,args:['--no-sandbox','--disable-dev-shm-usage']});
  const results = [];
  try {
    for (const [width,height,reduced] of [[375,812,false],[1440,900,false],[375,812,true]]) {
      const context = await browser.newContext({viewport:{width,height},hasTouch:width<768,isMobile:width<768,reducedMotion:reduced?'reduce':'no-preference',serviceWorkers:'block'});
      let failure = true;
      await context.addInitScript(p => localStorage.setItem('smartpyq.savedPapers.v1',JSON.stringify([p])),paper);
      await context.route((process.env.SMARTPYQ_FIXTURE_API || 'https://smartpyq-backend.onrender.com/**'),async route => {
        const path = new URL(route.request().url()).pathname;
        const headers = {'access-control-allow-origin':'*'};
        if(path.endsWith('/papers/catalog')) return route.fulfill({json:catalog,headers});
        if(path.endsWith('/papers/')) return route.fulfill({json:{papers:[paper],total:1},headers});
        if(path.endsWith('/download')) return route.fulfill({status:503,json:{detail:'Fixture preview error'},headers});
        if(path.endsWith('/repeated-questions/1')) return route.fulfill({status:503,json:{detail:'Fixture detail error'},headers});
        if(path.endsWith('/repeated-questions')) {
          if(failure) { return route.fulfill({status:503,json:{detail:'Fixture list error'},headers}); }
          return route.fulfill({json:[group],headers});
        }
        return route.fulfill({json:{papers:[],questions:[],items:[],total:0},headers});
      });
      await context.route('https://fonts.googleapis.com/**',r=>r.abort());
      await context.route('https://fonts.gstatic.com/**',r=>r.abort());
      const page=await context.newPage();
      const errors=[];page.on('pageerror',error=>errors.push(error.message));
      await page.goto(base+'/profile?tab=saved');
      await page.getByRole('tab',{name:'Saved papers'}).waitFor();
      assert.equal(await page.locator('main').count(),1);
      const saved=page.getByRole('tab',{name:'Saved papers'});
      await saved.press('ArrowRight');
      const academic=page.getByRole('tab',{name:'Academic info'});
      assert.equal(await academic.getAttribute('aria-selected'),'true');
      assert.equal(await academic.evaluate(el=>document.activeElement===el),true);
      await academic.press('End');
      assert.equal(await page.getByRole('tab',{name:'Settings'}).getAttribute('aria-selected'),'true');
      assert.equal(await page.getByRole('tabpanel').count(),1);
      const clear=page.getByRole('button',{name:'Clear saved papers'});
      await clear.click();await page.getByRole('button',{name:'Cancel'}).click();
      assert.equal(await page.getByText('1 saved',{exact:true}).count(),1,'cancel protects saved papers');
      await clear.click();await page.getByRole('button',{name:'Confirm action'}).press('Enter');
      await page.getByText('0 saved',{exact:true}).waitFor();
      if(reduced) {
        assert.equal(await page.locator('.premium-tab-panel').evaluate(el=>getComputedStyle(el).animationName),'none');
      }
      await page.goto(base+'/pyq?q=Java');
      const preview=page.getByRole('button',{name:'Preview Fixture Java 2023'});
      await preview.waitFor();
      await preview.click();
      const modal=page.getByRole('dialog',{name:paper.title});
      await modal.waitFor();
      await modal.getByRole('alert').waitFor();
      await modal.getByRole('button',{name:'Try again'}).waitFor();
      await page.keyboard.press('Escape');
      await modal.waitFor({state:'detached'});
      await page.waitForFunction(() => document.activeElement?.getAttribute('aria-label') === 'Preview Fixture Java 2023');
      assert.equal(await preview.evaluate(el=>document.activeElement===el),true,'preview restores focus');
      await page.goto(base+'/repeated-questions');
      await page.getByText('Could not load repeated questions. Try again.').waitFor();failure=false;
      await page.getByRole('button',{name:'Try again'}).click();
      const item=page.getByRole('button',{name:/Explain inheritance/});
      await item.waitFor();
      await item.press('Enter');
      await page.getByText('Could not load year-wise evidence. Try again.').waitFor();
      assert.equal(await item.getAttribute('aria-pressed'),'true');
      await page.getByRole('tab',{name:'Repeated questions'}).press('ArrowRight');
      await page.getByText('No analyses yet').waitFor();
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
      if(width===1440) {
        await page.goto(base+'/');
        await page.getByRole('button',{name:'Ask SmartPYQ',exact:true}).click();
        await page.getByRole('dialog',{name:'Ask SmartPYQ assistant'}).waitFor();
        await page.keyboard.press('Escape');
        await page.getByRole('dialog',{name:'Ask SmartPYQ assistant'}).waitFor({state:'detached'});
        assert.equal(await page.getByRole('button',{name:'Ask SmartPYQ',exact:true}).evaluate(el=>document.activeElement===el),true);
      }
      assert.deepEqual(errors,[]);
      results.push({width,reduced,result:'pass'});console.log('PASS',width,reduced?'reduced':'standard');
      await context.close();
    }
  } finally { await browser.close(); }
  console.log(JSON.stringify(results));
})().catch(error=>{console.error(error);process.exit(1)});
