const {chromium}=require('playwright');
const assert=require('node:assert/strict');const fs=require('node:fs');const path=require('node:path');
const base=process.env.SMARTPYQ_TEST_URL||'http://127.0.0.1:4173';const out=process.env.SMARTPYQ_SCREENSHOTS||'/tmp/smartpyq-motion-evidence';
fs.mkdirSync(out,{recursive:true});
const paper={id:123,title:'Synthetic Java 2023',subject:'Java',stream:'B.Sc',semester:'sem5',specialization:'MSCS',year:2023,status:'approved'};
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROME_PATH||undefined,headless:true,args:['--no-sandbox','--disable-dev-shm-usage']});
 try{
 for(const scenario of ['normal','reduced']){
  for(const flow of ['admin','upload']){
   const ctx=await browser.newContext({viewport:{width:390,height:844},hasTouch:true,isMobile:true,reducedMotion:scenario==='reduced'?'reduce':'no-preference',serviceWorkers:'block'});
   if(flow==='admin')await ctx.addInitScript(()=>{localStorage.setItem('auth_token','fixture.'+btoa(JSON.stringify({exp:Math.floor(Date.now()/1000)+3600}))+'.fixture');localStorage.setItem('userData',JSON.stringify({id:'fixture-admin',email:'fixture@example.invalid',role:'admin',name:'Synthetic Admin'}));});
   let deletes=0,uploads=0;const errors=[];
   await ctx.route('**/*',async route=>{
    const url=new URL(route.request().url());if(url.origin===base||['data:','blob:'].includes(url.protocol))return route.continue();
    if(!url.pathname.startsWith('/api/'))return route.abort();
    const headers={'access-control-allow-origin':'*','access-control-allow-headers':'*','access-control-allow-methods':'GET,POST,DELETE,OPTIONS'};
    const method=route.request().method();if(method==='OPTIONS')return route.fulfill({status:204,headers});
    if(method==='DELETE'&&url.pathname.endsWith('/papers/123')){deletes++;await new Promise(r=>setTimeout(r,450));return deletes===1?route.fulfill({status:500,json:{detail:'Synthetic error'},headers}):route.fulfill({json:{message:'Deleted fixture'},headers});}
    if(method==='POST'&&url.pathname.endsWith('/papers/analyze'))return route.fulfill({json:{confidence:0.99,metadata:{title:'Java 2023',stream:'bsc',semester:'sem5',subject:'Java',year:2023,university:'Osmania University'},questions:[]},headers});
    if(method==='POST'&&url.pathname.endsWith('/papers/upload-student')){uploads++;await new Promise(r=>setTimeout(r,650));return uploads===1?route.fulfill({status:503,json:{detail:'Synthetic storage unavailable'},headers}):route.fulfill({json:{...paper,status:'pending',message:'Synthetic submission accepted'},headers});}
    if(url.pathname.endsWith('/papers/'))return route.fulfill({json:{papers:flow==='admin'&&deletes<2?[paper]:[],total:flow==='admin'&&deletes<2?1:0},headers});
    if(url.pathname.endsWith('/admin/stats'))return route.fulfill({json:{approved_papers:1,draft_papers:0,unpublished_papers:0,total_papers:1,ai_analyses:0,total_users:1,total_downloads:0,pending_papers:0},headers});
    if(url.pathname.endsWith('/catalog'))return route.fulfill({json:{paper_count:0,streams:[]},headers});
    return route.fulfill({json:{papers:[],items:[],questions:[],total:0},headers});
   });
   const page=await ctx.newPage();page.on('pageerror',e=>errors.push(e.message));
   if(flow==='admin'){
    await page.goto(base+'/admin');const del=page.getByRole('button',{name:'Delete Synthetic Java 2023'});await del.waitFor();await del.press('Enter');
    const confirm=page.getByRole('button',{name:'Confirm action'});await confirm.waitFor();await confirm.click();assert.equal(deletes,0);
    await confirm.press('Enter');await page.getByText('The action could not be completed. Try again.').waitFor();assert.equal(deletes,1);
    await confirm.press('Enter');await page.getByRole('dialog').waitFor({state:'detached'});assert.equal(deletes,2);await del.waitFor({state:'detached'});
    await page.screenshot({path:path.join(out,'admin-delete-'+scenario+'.png')});
   }else{
    await page.goto(base+'/my-papers');await page.locator('input[type=file]').first().setInputFiles({name:'fixture-java.pdf',mimeType:'application/pdf',buffer:Buffer.from('%PDF-1.4\n% synthetic fixture\n%%EOF')});
    await page.getByRole('button',{name:'Review Upload'}).waitFor({timeout:15000});
    // The synthetic metadata must resolve to actual visible select options.
    const selects=page.locator('main select');
    for(let i=0;i<4;i++){const sel=selects.nth(i);if(!(await sel.inputValue())){const option=await sel.locator('option').nth(1).getAttribute('value');if(option)await sel.selectOption(option);}}
    await page.getByRole('button',{name:'Review Upload'}).click();
    const skip=page.getByRole('button',{name:'Skip All'});if(await skip.isVisible())await skip.click();
    const submit=page.getByRole('button',{name:'Submit for Verification',exact:true});
    await submit.waitFor({timeout:10000});await page.screenshot({path:path.join(out,'upload-confirm-'+scenario+'.png')});
    await submit.evaluate(el=>{for(let i=0;i<5;i++)el.click();});await page.getByText('Synthetic storage unavailable',{exact:false}).first().waitFor({timeout:10000});assert.equal(uploads,1);
    await page.getByRole('button',{name:'Submit for Verification',exact:true}).click();
    await page.getByRole('button',{name:'Upload Another Paper'}).waitFor({timeout:10000});assert.equal(uploads,2);
    await page.screenshot({path:path.join(out,'upload-success-'+scenario+'.png')});
   }
   assert.deepEqual(errors,[]);console.log('PASS',flow,scenario);await ctx.close();
  }
 }
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exit(1)});
