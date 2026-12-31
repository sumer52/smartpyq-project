const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const base = process.env.SMARTPYQ_TEST_URL || 'http://127.0.0.1:4173';
const out = process.env.SMARTPYQ_SCREENSHOTS || '/tmp/smartpyq-motion-evidence';
fs.mkdirSync(out,{recursive:true});
const paper = {id:123,title:'Fixture Java 2023',subject:'Java',stream:'B.Sc',specialization:'MSCS',semester:'sem5',year:2023,status:'approved',exam_type:'University Exam',file_size:120000};
const catalog={paper_count:1,streams:[{name:'B.Sc',paper_count:1,specializations:[{name:'MSCS',paper_count:1,semesters:[{name:'sem5',paper_count:1,subjects:[{name:'Java',paper_count:1}]}]}]}]};
const target=process.env.ITEM || 'all', phase=process.env.PHASE || 'after';
const routes={foundation:'/',skeleton:'/pyq?q=Java',tabs:'/profile?tab=saved',bookmark:'/paper/123',shared:'/pyq?q=Java',detents:'/',roll:'/',sheet:'/pyq?q=Java',confirm:'/profile?tab=settings',progress:'/ai',polish:'/'};
(async()=>{
const browser=await chromium.launch({executablePath:process.env.CHROME_PATH||'/usr/bin/chromium',headless:true,args:['--no-sandbox']});
try{
 for(const scenario of ['normal','slow','reduced']){
 const context=await browser.newContext({viewport:{width:390,height:844},hasTouch:true,isMobile:true,deviceScaleFactor:1,reducedMotion:scenario==='reduced'?'reduce':'no-preference',serviceWorkers:'block'});
 await context.addInitScript(p=>localStorage.setItem('smartpyq.savedPapers.v1',JSON.stringify([p])),paper);
 await context.route('**/*',async route=>{
  const url=new URL(route.request().url());
  if(url.origin===base || ['data:','blob:'].includes(url.protocol))return route.continue();
  if(!url.pathname.startsWith('/api/') && !url.pathname.startsWith('/health')) return route.abort();
  if(scenario==='slow') await new Promise(r=>setTimeout(r,650));
  const headers={'access-control-allow-origin':'*','access-control-allow-headers':'*','access-control-allow-methods':'GET, POST, OPTIONS, DELETE'};
  if(route.request().method()==='OPTIONS')return route.fulfill({status:204,headers});
  if(url.pathname.endsWith('/catalog'))return route.fulfill({json:catalog,headers});
  if(url.pathname.endsWith('/detail'))return route.fulfill({json:{paper,questions:[],related_papers:[]},headers});
  if(url.pathname.endsWith('/papers/'))return route.fulfill({json:{papers:[paper],total:1},headers});
  if(url.pathname.endsWith('/download'))return route.fulfill({status:503,json:{detail:'Fixture preview unavailable'},headers});
  return route.fulfill({json:{papers:[],questions:[],items:[],total:0},headers});
 });
 const page=await context.newPage();const errors=[];page.on('pageerror',e=>errors.push(e.message));
 await page.goto(base+(routes[target]||'/'),{waitUntil:'domcontentloaded'});
 await page.locator('main h1').first().waitFor({timeout:15000});
 if(['skeleton','shared','sheet'].includes(target))await page.getByRole('button',{name:'Preview Fixture Java 2023'}).waitFor({timeout:15000});
 if(target==='bookmark')await page.getByRole('button',{name:'Saved',exact:true}).waitFor({timeout:15000});
 if(target==='tabs'){await page.getByRole('tab',{name:'Saved papers'}).waitFor(); for(const n of ['Academic info','My activity','Settings']) await page.getByRole('tab',{name:n}).click({delay:0}); assert.equal(await page.getByRole('tab',{name:'Settings'}).getAttribute('aria-selected'),'true');}
 if(target==='sheet'){await page.getByRole('button',{name:'Preview Fixture Java 2023'}).click();await page.getByRole('dialog').waitFor();}
 if(target==='confirm' && phase==='after'){await page.getByRole('button',{name:'Clear saved papers'}).click(); await page.getByRole('dialog').waitFor();}
 await page.waitForTimeout(450);
 await page.screenshot({path:path.join(out,target+'-'+phase+'-'+scenario+'.png')});
 assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+2),'horizontal overflow');
 assert.deepEqual(errors,[]);
 console.log('PASS',target,phase,scenario);
 await context.close();
 }
}finally{await browser.close();}
})().catch(e=>{console.error(e);process.exit(1)});
