// Public-route read-only sweep. Synthetic data only (including admin redirect).
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const BASE = process.env.SMARTPYQ_TEST_URL || 'http://127.0.0.1:4173';
const routes = ['/', '/pyq', '/search?q=Java', '/paper/123', '/repeated-questions', '/analyze', '/practice', '/ai', '/intelligence', '/analysis-history', '/my-papers', '/profile', '/profile?tab=academic', '/profile?tab=activity', '/profile?tab=settings', '/contact', '/report-issue', '/faq', '/privacy', '/terms', '/cookies', '/accessibility', '/acceptable-use', '/error/500', '/admin/login', '/admin', '/admin/upload', '/admin/answers', '/not-a-real-smartpyq-page'];
(async () => {
 const browser=await chromium.launch({executablePath:process.env.CHROME_PATH||undefined,headless:true,args:['--no-sandbox','--disable-dev-shm-usage']});
 try {
  for (const width of [375,1440]) {
   const ctx=await browser.newContext({viewport:{width,height:844},isMobile:width===375,hasTouch:width===375,reducedMotion:'reduce',serviceWorkers:'block'});
   await ctx.route((process.env.SMARTPYQ_FIXTURE_API || 'https://smartpyq-backend.onrender.com/**'),route=>{
    const path=new URL(route.request().url()).pathname, headers={'access-control-allow-origin':'*'};
    if(path.endsWith('/catalog'))return route.fulfill({json:{paper_count:0,streams:[]},headers});
    if(path.endsWith('/detail'))return route.fulfill({status:404,json:{detail:'Fixture not found'},headers});
    if(path.endsWith('/repeated-questions'))return route.fulfill({json:[],headers});
    if(path.endsWith('/search'))return route.fulfill({json:{query:'Java',papers:[],questions:[],terms:['Java']},headers});
    return route.fulfill({json:{papers:[],items:[],questions:[],years:[],total:0},headers});
   });
   await ctx.route('https://fonts.googleapis.com/**',r=>r.abort());await ctx.route('https://fonts.gstatic.com/**',r=>r.abort());
   const p=await ctx.newPage(); const errors=[];
   p.on('pageerror',e=>errors.push(e.message));
   for(const route of routes){
    await p.goto(BASE+route,{waitUntil:'domcontentloaded'});
    // Wait until lazy routing resolves, not the network-backed data.
    await p.locator('#main-content').waitFor();
    await p.waitForFunction(()=>!document.querySelector('#main-content > [aria-busy="true"]'));
    if(route.startsWith('/admin')&&route!='/admin/login') await p.waitForURL('**/admin/login');
    assert.equal(await p.locator('main').count(),1,route+' duplicate landmarks');
    assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),route+' horizontal page overflow');
    assert.deepEqual(errors,[],route+' uncaught JS error');
    console.log('PASS',width,route);
   }
   await ctx.close();
  }
 } finally {await browser.close();}
})().catch(error=>{console.error(error);process.exit(1)});
