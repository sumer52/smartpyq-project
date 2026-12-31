const browsers = require('playwright');
const browserName=process.env.BROWSER||'chromium';
const engine=browsers[browserName];
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const base = process.env.SMARTPYQ_TEST_URL || 'http://127.0.0.1:4173';
const out = process.env.SMARTPYQ_SCREENSHOTS || '/tmp/smartpyq-motion-evidence';
fs.mkdirSync(out,{recursive:true});
const paper = {id:123,title:'Fixture Java 2023',subject:'Java',stream:'B.Sc',specialization:'MSCS',semester:'sem5',year:2023,status:'approved',exam_type:'University Exam',file_size:120000};
const catalog={paper_count:1,streams:[{name:'B.Sc',paper_count:1,specializations:[{name:'MSCS',paper_count:1,semesters:[{name:'sem5',paper_count:1,subjects:[{name:'Java',paper_count:1}]}]}]}]};
const target=process.env.ITEM || 'all', phase=process.env.PHASE || 'after';
const routes={foundation:'/',skeleton:'/pyq?q=Java',tabs:'/profile?tab=saved',bookmark:'/paper/123',shared:'/pyq?q=Java',detents:'/',roll:'/profile?tab=settings',sheet:'/pyq?q=Java',confirm:'/profile?tab=settings',progress:'/ai',polish:'/'};
const selected=target==='all'?Object.keys(routes):[target];
(async()=>{
 const browser=await engine.launch({executablePath:browserName==='chromium'?process.env.CHROME_PATH||undefined:undefined,headless:true,...(browserName==='chromium'?{args:['--no-sandbox','--disable-dev-shm-usage']}:{})});
 try{
 for(const item of selected)for(const scenario of (phase==='before'?['normal']:(process.env.SCENARIO?[process.env.SCENARIO]:['normal','slow','reduced']))){
 const context=await browser.newContext({viewport:{width:390,height:844},hasTouch:true,isMobile:browserName!=='firefox',deviceScaleFactor:1,reducedMotion:scenario==='reduced'?'reduce':'no-preference',serviceWorkers:'block'});
 let chatRequests=0;
 await context.addInitScript(p=>{localStorage.setItem('smartpyq.savedPapers.v1',JSON.stringify([p]));},paper);
 await context.route('**/*',async route=>{
  const url=new URL(route.request().url());
  if(url.origin===base || ['data:','blob:'].includes(url.protocol))return route.continue();
  if(!url.pathname.startsWith('/api/') && !url.pathname.startsWith('/health')) return route.abort();
  if(scenario==='slow') await new Promise(r=>setTimeout(r,650));
  const headers={'access-control-allow-origin':'*','access-control-allow-headers':'*','access-control-allow-methods':'GET, POST, OPTIONS, DELETE'};
  if(route.request().method()==='OPTIONS')return route.fulfill({status:204,headers});
  if(url.pathname.endsWith('/chat/simple')){chatRequests++;await new Promise(r=>setTimeout(r,450));return route.fulfill({json:{response:'Synthetic Java answer.'},headers});}
  if(url.pathname.endsWith('/catalog'))return route.fulfill({json:catalog,headers});
  if(url.pathname.endsWith('/detail'))return route.fulfill({json:{paper,questions:[],related_papers:[]},headers});
  if(url.pathname.endsWith('/papers/'))return route.fulfill({json:{papers:item==='shared'?Array.from({length:16},(_,i)=>({...paper,id:123+i,title:'Fixture Java '+(2023-i)})):[paper],total:item==='shared'?16:1},headers});
  if(url.pathname.endsWith('/download'))return route.fulfill({status:503,json:{detail:'Fixture preview unavailable'},headers});
  return route.fulfill({json:{papers:[],questions:[],items:[],total:0},headers});
 });
 const page=await context.newPage();const errors=[];page.on('pageerror',e=>errors.push(e.message));
 await page.goto(base+routes[item],{waitUntil:'domcontentloaded'});
 if(item==='progress')await page.getByRole('textbox',{name:'Ask the AI assistant'}).waitFor({timeout:15000});
 else await page.locator('main h1').first().waitFor({timeout:15000});
 if(item==='skeleton'&&phase==='after'&&scenario==='slow'){
  await page.locator('[data-motion-skeleton="shown"]').first().waitFor({timeout:6000});
  await page.screenshot({path:path.join(out,item+'-loading-slow.png')});
 }
 if(['skeleton','shared','sheet'].includes(item))await page.getByRole('button',{name:'Preview Fixture Java 2023'}).waitFor({timeout:15000});
 if(item==='bookmark')await page.getByRole('button',{name:'Saved',exact:true}).waitFor({timeout:15000});
 if(item==='tabs'){
  await page.getByRole('tab',{name:'Saved papers'}).waitFor();
  for(const n of ['Academic info','My activity','Settings'])await page.getByRole('tab',{name:n}).click({delay:0});
  assert.equal(await page.getByRole('tab',{name:'Settings'}).getAttribute('aria-selected'),'true');
  await page.getByRole('tab',{name:'Settings'}).press('Home');
  assert.equal(await page.getByRole('tab',{name:'Saved papers'}).getAttribute('aria-selected'),'true');
 }
 if(item==='sheet'){await page.getByRole('button',{name:'Preview Fixture Java 2023'}).click();await page.getByRole('dialog').waitFor();}
 if(item==='confirm'&&phase==='after'){await page.getByRole('button',{name:'Clear saved papers'}).click();await page.getByRole('dialog').waitFor();}
 await page.waitForTimeout(450);
 await page.screenshot({path:path.join(out,item+'-'+phase+'-'+scenario+(browserName==='chromium'?'':'-'+browserName)+'.png')});
 assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+2),'horizontal overflow');
 if(phase==='after'){
  if(item==='bookmark'){
   await page.getByRole('button',{name:'Saved',exact:true}).click();await page.getByRole('button',{name:'Save paper',exact:true}).waitFor();
   await page.evaluate(()=>{const set=Storage.prototype.setItem;Storage.prototype.setItem=function(k,v){if(k==='smartpyq.savedPapers.v1')throw new Error('fixture quota');return set.call(this,k,v);};});
   await page.getByRole('button',{name:'Save paper',exact:true}).click();await page.getByRole('alert').filter({hasText:'Could not save the change'}).waitFor();assert.equal(await page.getByRole('button',{name:'Save paper',exact:true}).getAttribute('aria-pressed'),'false');
  }
  if(item==='shared'){
   const link=page.getByRole('link',{name:'Fixture Java 2015',exact:true});
   await link.scrollIntoViewIfNeeded();const scroll=await page.evaluate(()=>scrollY);assert.ok(scroll>100);
   await link.click();await page.waitForURL('**/paper/131');await page.getByRole('button',{name:'Save paper'}).or(page.getByRole('button',{name:'Saved',exact:true})).waitFor();
   await page.goBack();await page.getByRole('link',{name:'Fixture Java 2015',exact:true}).waitFor();await page.waitForTimeout(650);const restored=await page.evaluate(()=>scrollY);assert.ok(Math.abs(scroll-restored)<100,'scroll restore '+scroll+' / '+restored);
  }
  if(item==='confirm'){
   const button=page.getByRole('button',{name:'Confirm action'});
   await button.click();await page.waitForTimeout(150);assert.ok(await page.getByRole('dialog').isVisible(),'quick tap must not clear');
   if(scenario==='slow'){
    const box=await button.boundingBox();await page.mouse.move(box.x+box.width/2,box.y+box.height/2);await page.mouse.down();await page.waitForTimeout(1100);await page.mouse.up();
   }else await button.press('Enter');
   await page.getByRole('dialog').waitFor({state:'detached'});
   assert.equal(await page.evaluate(()=>JSON.parse(localStorage.getItem('smartpyq.savedPapers.v1')).length),0);
  }
  if(item==='sheet'){
   await page.goBack();await page.getByRole('dialog').waitFor({state:'detached'});
   await page.getByRole('button',{name:'Preview Fixture Java 2023'}).click();await page.getByRole('dialog').waitFor();
   if(scenario!=='reduced'){
    const handle=page.getByRole('button',{name:'Close or drag down paper preview'});await page.waitForTimeout(550);
    const b=await handle.boundingBox();await page.mouse.move(b.x+b.width/2,b.y+b.height/2);await page.mouse.down();await page.mouse.move(b.x+b.width/2,b.y+b.height/2+310,{steps:10});await page.mouse.up();
   }else await page.keyboard.press('Escape');
   await page.getByRole('dialog').waitFor({state:'detached',timeout:4000});
  }
  if(item==='progress'){
   await page.getByRole('textbox',{name:'Ask the AI assistant'}).fill('Explain Java');
   await page.evaluate(()=>{const form=document.querySelector('.ai-composer');for(let i=0;i<5;i++)form.dispatchEvent(new Event('submit',{bubbles:true,cancelable:true}));});
   await page.getByText('Synthetic Java answer.',{exact:false}).first().waitFor({timeout:6000});assert.equal(chatRequests,1,'five rapid submissions must send once');
  }
  if(item==='detents'){
   const select=page.locator('[data-academic-field=stream]').first();const val=await select.locator('option').nth(1).getAttribute('value');await select.selectOption(val);assert.equal(await select.inputValue(),val);
  }
 }
 assert.deepEqual(errors,[]);
 console.log('PASS',item,phase,scenario);
 await context.close();
 }
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exit(1)});
