// Keyboard-only route traversal with synthetic responses. No pointer clicks or
// live account data. Direct URLs stand in for address-bar navigation.
const {chromium}=require('playwright'),assert=require('node:assert/strict');
const base=process.env.SMARTPYQ_TEST_URL||'http://127.0.0.1:4173';
const routes=['/','/pyq?q=Java','/paper/123','/search?q=Java','/practice','/repeated-questions','/intelligence','/analyze','/analysis-history','/ai','/my-papers','/profile?tab=saved','/profile?tab=academic','/profile?tab=activity','/profile?tab=settings','/contact','/report-issue','/faq','/privacy','/terms','/cookies','/accessibility','/acceptable-use','/admin/login'];
const paper={id:123,title:'Synthetic Java 2023',subject:'Java',stream:'B.Sc',specialization:'MSCS',semester:'sem5',year:2023,status:'approved'};
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROME_PATH||undefined,headless:true,args:['--no-sandbox','--disable-dev-shm-usage']});
 const ctx=await browser.newContext({viewport:{width:1440,height:900},reducedMotion:'reduce',serviceWorkers:'block'});
 try{
 await ctx.route('**/*',async route=>{
  const u=new URL(route.request().url());if(u.origin===base||['data:','blob:'].includes(u.protocol))return route.continue();
  if(!u.pathname.startsWith('/api/'))return route.abort();
  const headers={'access-control-allow-origin':'*','access-control-allow-headers':'*','access-control-allow-methods':'GET,POST,OPTIONS'};
  if(route.request().method()==='OPTIONS')return route.fulfill({status:204,headers});
  if(u.pathname.endsWith('/papers/'))return route.fulfill({json:{papers:[paper],total:1},headers});
  if(u.pathname.endsWith('/papers/123/detail'))return route.fulfill({json:{paper,questions:[],related_papers:[]},headers});
  if(u.pathname.endsWith('/papers/catalog'))return route.fulfill({json:{paper_count:1,streams:[]},headers});
  if(u.pathname.endsWith('/analysis/questions'))return route.fulfill({json:[{id:7,paper_id:123,question_text:'Synthetic question',subject:'Java'}],headers});
  if(u.pathname.endsWith('/repeated-questions'))return route.fulfill({json:[],headers});
  return route.fulfill({json:{papers:[],items:[],questions:[],total:0},headers});
 });
 const page=await ctx.newPage(),errors=[];page.on('pageerror',e=>errors.push(e.message));
 for(const route of routes){
  await page.goto(base+route,{waitUntil:'domcontentloaded'});
  await page.locator('main').waitFor();await page.waitForFunction(()=>!document.querySelector('#main-content > [aria-busy="true"]'));
  const targets=new Set();
  for(let i=0;i<25;i++){
   await page.keyboard.press('Tab');
   const focused=await page.evaluate(()=>{
    const e=document.activeElement;
    if(!e||e===document.body)return null;
    const r=e.getBoundingClientRect(),s=getComputedStyle(e);
    return {label:e.getAttribute('aria-label')||e.innerText?.trim().slice(0,80)||e.tagName,visible:r.width>0&&r.height>0&&s.visibility!=='hidden'&&!e.closest('[inert],[aria-hidden="true"]')};
   });
   if(focused){assert.ok(focused.visible,route+' focused hidden/inert '+focused.label);targets.add(focused.label);}
  }
  assert.ok(targets.size>=3,route+' too few keyboard-reachable targets');assert.deepEqual(errors,[]);
  console.log('PASS keyboard traversal',route,targets.size,'distinct targets');
 }
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exit(1)});
