const { chromium } = require('playwright');
const fs = require('node:fs');
const path = require('node:path');
const base=process.env.SMARTPYQ_TEST_URL||'http://127.0.0.1:4173';
const out=process.env.SMARTPYQ_SCREENSHOTS||'/tmp/smartpyq-touch-audit';
const paper={id:123,title:'Fixture Java 2023',subject:'Java',stream:'B.Sc',specialization:'MSCS',semester:'sem5',year:2023,status:'approved',exam_type:'University Exam',file_size:120000};
const catalog={paper_count:1,streams:[{name:'B.Sc',paper_count:1,specializations:[{name:'MSCS',paper_count:1,semesters:[{name:'sem5',paper_count:1,subjects:[{name:'Java',paper_count:1}]}]}]}]};
const routes=['/','/pyq?q=Java','/search?q=Java','/ai','/practice','/repeated-questions','/analyze','/intelligence','/profile?tab=saved','/profile?tab=academic','/profile?tab=activity','/profile?tab=settings','/my-papers','/analysis-history','/admin/login','/contact','/report-issue','/faq','/privacy','/terms','/cookies','/accessibility','/acceptable-use','/error/500','/not-a-real-smartpyq-page','/paper/123'];
const results=[];
const width=Number(process.env.TOUCH_WIDTH||390);
const scenario=process.env.TOUCH_SCENARIO||'reduced';
const selectedRoutes=process.env.TOUCH_ROUTES?process.env.TOUCH_ROUTES.split(','):routes;
fs.mkdirSync(out,{recursive:true});
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROME_PATH||undefined,headless:true,args:['--no-sandbox','--disable-dev-shm-usage']});
 try {
 const ctx=await browser.newContext({viewport:{width,height:844},hasTouch:width<768,isMobile:width<768,deviceScaleFactor:1,reducedMotion:scenario==='reduced'?'reduce':'no-preference',serviceWorkers:'block'});
 await ctx.addInitScript(p=>localStorage.setItem('smartpyq.savedPapers.v1',JSON.stringify([p])),paper);
 await ctx.route('**/*',async route=>{
  const url=new URL(route.request().url());
  if(url.origin===base||['data:','blob:'].includes(url.protocol))return route.continue();
  if(!url.pathname.startsWith('/api/')&&!url.pathname.startsWith('/health'))return route.abort();
  if(scenario==='slow')await new Promise(resolve=>setTimeout(resolve,650));
  const headers={'access-control-allow-origin':'*','access-control-allow-headers':'*','access-control-allow-methods':'GET,POST,OPTIONS,DELETE'};
  if(route.request().method()==='OPTIONS')return route.fulfill({status:204,headers});
  if(url.pathname.endsWith('/catalog'))return route.fulfill({json:catalog,headers});
  if(url.pathname.endsWith('/detail'))return route.fulfill({json:{paper,questions:[],related_papers:[]},headers});
  if(url.pathname.endsWith('/papers/'))return route.fulfill({json:{papers:[paper],total:1},headers});
  if(url.pathname.endsWith('/search'))return route.fulfill({json:{query:'Java',papers:[paper],questions:[],terms:['Java']},headers});
  if(url.pathname.endsWith('/admin/stats'))return route.fulfill({json:{approved_papers:1,total_papers:1,pending_papers:1},headers});
  if(url.pathname.endsWith('/pending-review'))return route.fulfill({json:{papers:[{...paper,status:'pending'}]},headers});
  if(url.pathname.endsWith('/chat/simple'))return route.fulfill({json:{response:'Synthetic Java answer.'},headers});
  if(url.pathname.endsWith('/repeated-questions'))return route.fulfill({json:[],headers});
  if(url.pathname.endsWith('/download'))return route.fulfill({status:503,json:{detail:'Fixture unavailable'},headers});
  return route.fulfill({json:{papers:[],items:[],questions:[],years:[],total:0},headers});
 });
 const p=await ctx.newPage();
 async function scan(label){
  const data=await p.evaluate(()=>{
   const items=[]; const rounded=n=>Math.round(n*10)/10;
   for(const e of document.querySelectorAll('a[href],button,input:not([type=hidden]),select,textarea,[role=button],[role=tab],[role=checkbox],[role=radio],summary')){
    if(e.closest('[inert],[aria-hidden=true]')||e.disabled||e.getAttribute('aria-disabled')==='true')continue;
    const style=getComputedStyle(e),r=e.getBoundingClientRect();
    if(style.visibility!=='visible'||style.display==='none'||style.pointerEvents==='none'||!r.width||!r.height)continue;
    // Native check/radio controls may have larger associated tappable labels.
    const labels=e.labels?Array.from(e.labels):[];
    let w=r.width,h=r.height;
    if(e.matches('input[type=checkbox],input[type=radio]'))for(const label of labels){const l=label.getBoundingClientRect();w=Math.max(w,l.width);h=Math.max(h,l.height);}
    // Offscreen skip links are keyboard-specific and not exposed to touch.
    if(e.matches('.skip-link')&&r.top<0)continue;
    const target={tag:e.tagName.toLowerCase(),name:(e.getAttribute('aria-label')||e.innerText||e.getAttribute('placeholder')||e.title||e.getAttribute('name')||'').trim().replace(/\s+/g,' ').slice(0,70),class:(typeof e.className==='string'?e.className:'').slice(0,140),width:rounded(w),height:rounded(h),inline:style.display==='inline',href:e.tagName==='A'?e.getAttribute('href'):undefined};
    items.push(target);
   }
   return {total:items.length,small:items.filter(t=>t.width<43.9||t.height<43.9),overflow:document.documentElement.scrollWidth>innerWidth+1};
  });
  results.push({route:label,...data});console.log(label,data.total,'targets',data.small.length,'undersized',data.overflow?'OVERFLOW':'');
 }
 for(const route of selectedRoutes){
  await p.goto(base+route,{waitUntil:'domcontentloaded'});
  await p.locator('#main-content').waitFor();
  await p.waitForTimeout(scenario==='slow'?1300:600);
  await scan(route);
  if(route==='/'||route==='/pyq?q=Java'||route==='/ai'){
    await p.screenshot({path:path.join(out,route==='/'?'home.png':route.startsWith('/pyq')?'search.png':'ai.png')});
    if(route==='/')await p.locator('.site-footer').screenshot({path:path.join(out,'footer.png')});
  }
 }
 if(!process.env.TOUCH_ROUTES){
 await p.goto(base+'/pyq?q=Java');await p.getByRole('button',{name:'Preview Fixture Java 2023'}).click();await p.getByRole('dialog').waitFor();await p.waitForTimeout(450);await scan('paper-preview-sheet');await p.keyboard.press('Escape');
 await p.goto(base+'/profile?tab=settings');await p.getByRole('button',{name:'Clear saved papers'}).click();await p.getByRole('dialog').waitFor();await scan('destructive-confirm-dialog');
 }
 if(!process.env.TOUCH_ROUTES){
   await p.goto(base+'/ai'); const input=p.getByRole('textbox',{name:'Ask the AI assistant'});
   await input.fill('Explain Java');await p.getByRole('button',{name:'Send message'}).click();
   await p.getByText('Synthetic Java answer.',{exact:true}).waitFor();await scan('ai-answer');
   await p.goto(base+'/practice');await p.getByRole('button',{name:'Show Answer'}).click();await p.waitForTimeout(700);await scan('practice-answer');
   await p.evaluate(()=>{localStorage.setItem('auth_token','fixture.'+btoa(JSON.stringify({exp:Math.floor(Date.now()/1000)+3600}))+'.fixture');localStorage.setItem('userData',JSON.stringify({id:'fixture-admin',email:'fixture@example.invalid',role:'admin',name:'Synthetic Admin'}));});
   for(const route of ['/admin','/admin/upload','/admin/answers']){
     await p.goto(base+route);await p.locator('#main-content h1').first().waitFor({timeout:15000});await p.waitForTimeout(scenario==='slow'?1300:700);
     await scan(route);
   }
   await p.goto(base+'/admin'); const review=p.getByRole('button',{name:'Review',exact:true}).first();
   await review.waitFor({timeout:15000});await review.click();await p.getByRole('dialog').waitFor();await p.waitForTimeout(600);await scan('admin-review-dialog');
 }
 await ctx.close();
 }finally{await browser.close();fs.mkdirSync(out,{recursive:true});fs.writeFileSync(path.join(out,'touch-targets.json'),JSON.stringify(results,null,2));}
 if(process.env.TOUCH_ENFORCE==='1'&&results.some(r=>r.overflow||r.small.length))process.exitCode=1;
})().catch(e=>{console.error(e);process.exitCode=1});
