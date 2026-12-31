const { chromium } = require('playwright');
const assert = require('node:assert/strict');

const base = process.env.SMARTPYQ_TEST_URL || 'http://127.0.0.1:4173';
(async () => {
  const browser = await chromium.launch({executablePath: process.env.CHROME_PATH || undefined, headless: true, args: ['--no-sandbox', '--disable-dev-shm-usage']});
  try {
    for (const [width,height,reduced] of [[1440,900,false],[390,844,false],[320,640,true],[1024,768,true]]) {
      const context = await browser.newContext({viewport:{width,height}, hasTouch:width<768, isMobile:width<768, reducedMotion:reduced?'reduce':'no-preference', serviceWorkers:'block'});
      await context.route((process.env.SMARTPYQ_FIXTURE_API || 'https://smartpyq-backend.onrender.com/**'), route => route.fulfill({json:{paper_count:0,streams:[],papers:[],questions:[],items:[],years:[],total:0},headers:{'access-control-allow-origin':'*'}}));
      await context.route('https://fonts.googleapis.com/**', r=>r.abort());
      await context.route('https://fonts.gstatic.com/**', r=>r.abort());
      const page = await context.newPage();
      const errors=[];page.on('pageerror', e=>errors.push(e.message));
      const nav = width<768 ? '.mtb' : '.fh__nav';
      const pill = nav + ' > .sliding-nav__pill';
      await page.goto(base);
      await page.locator(nav+'[data-pill-ready="true"]').waitFor();
      await page.waitForFunction(sel=>document.querySelector(sel)?.dataset.pillAnimated==='true',nav);
      const border = await page.locator('.fh__pill').evaluate(e=>{const s=getComputedStyle(e);return[s.backgroundColor,s.borderTopColor]});
      assert.equal(border[0], border[1], 'navbar outer edge matches surface');
      const before=await page.locator(pill).evaluate(e=>e.getBoundingClientRect().x);
      const samples=page.evaluate(sel=>new Promise(resolve=>{
        const start=performance.now(), points=[];
        function frame(){const e=document.querySelector(sel);if(e)points.push(e.getBoundingClientRect().x);if(performance.now()-start<550)requestAnimationFrame(frame);else resolve(points);}
        requestAnimationFrame(frame);
      }),pill);
      await page.locator(nav+' a[href="/ai"]').click();
      await page.waitForURL('**/ai');
      await page.locator(nav+' [aria-current="page"][href="/ai"]').waitFor();
      const points=await samples;
      const final = await page.locator(pill).evaluate(e=>{const a=e.parentElement.querySelector('[aria-current="page"]');const r=e.getBoundingClientRect(),b=a.getBoundingClientRect();return {x:r.x,dx:Math.abs(r.x-b.x),dy:Math.abs(r.y-b.y),dw:Math.abs(r.width-b.width),dh:Math.abs(r.height-b.height),duration:getComputedStyle(e).transitionDuration}});
      assert.ok(final.dx<1.5&&final.dy<1.5&&final.dw<1.5&&final.dh<1.5,JSON.stringify(final));
      assert.ok(Math.abs(final.x-before)>40, 'active capsule moved');
      if(reduced) assert.ok(final.duration.split(',').every(d=>parseFloat(d)<=0.001),'motion is disabled');
      else {
        assert.ok(final.duration.split(',').every(d=>parseFloat(d)<=.001),'no CSS layout-size transition; JS drives the transform spring');
        assert.ok(points.some(x=>x>Math.min(before,final.x)+5&&x<Math.max(before,final.x)-5),'observed intermediate animation frames');
      }
      await page.goBack();
      await page.locator(nav+' [aria-current="page"][href="/"]').waitFor();
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'no viewport overflow');
      assert.deepEqual(errors,[]);
      console.log('PASS',width,reduced?'reduced motion':'sliding capsule');
      await context.close();
    }
  } finally { await browser.close(); }
})().catch(e=>{console.error(e);process.exit(1)});
