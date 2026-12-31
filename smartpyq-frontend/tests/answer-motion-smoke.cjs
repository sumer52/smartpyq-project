const {chromium}=require('playwright');
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const base=process.env.SMARTPYQ_TEST_URL||'http://127.0.0.1:4173';
const out=process.env.SMARTPYQ_SCREENSHOTS||'/tmp/smartpyq-motion-evidence';
fs.mkdirSync(out,{recursive:true});
const question={id:7,paper_id:123,question_text:'Synthetic Java question',subject:'Java',topic:'Fixture',has_answer:true,answer_type:'image'};
const image=Buffer.from('<svg xmlns="http://www.w3.org/2000/svg" width="480" height="320"><rect width="480" height="320" fill="#e7e5e4"/><text x="30" y="70" font-size="24">Synthetic answer diagram</text><path d="M30 120h200v120H30z M230 180h180" stroke="#333" stroke-width="5" fill="none"/></svg>');
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROME_PATH||undefined,headless:true,args:['--no-sandbox','--disable-dev-shm-usage']});
 try{
 for(const mode of ['normal','slow','reduced','unsupported']){
  const ctx=await browser.newContext({viewport:{width:390,height:844},hasTouch:true,isMobile:true,reducedMotion:mode==='reduced'?'reduce':'no-preference',serviceWorkers:'block'});
  if(mode==='unsupported')await ctx.addInitScript(()=>Object.defineProperty(document,'startViewTransition',{value:undefined,configurable:true}));
  await ctx.addInitScript(()=>{if(!location.pathname.startsWith('/admin'))return;localStorage.setItem('auth_token','fixture.'+btoa(JSON.stringify({exp:Math.floor(Date.now()/1000)+3600}))+'.fixture');localStorage.setItem('userData',JSON.stringify({id:'fixture-admin',email:'fixture@example.invalid',role:'admin',name:'Synthetic Admin'}));});
  let detail={...question,answer_file_name:'fixture.svg',answer_file_size:image.length,answer_url:'/api/v1/questions/7/answer-file'},deletes=0,saves=0;
  await ctx.route('**/*',async route=>{
   const u=new URL(route.request().url());if(u.origin===base||['data:','blob:'].includes(u.protocol))return route.continue();
   if(!u.pathname.startsWith('/api/'))return route.abort();
   const headers={'access-control-allow-origin':'*','access-control-allow-headers':'*','access-control-allow-methods':'GET,POST,DELETE,OPTIONS'};
   const m=route.request().method();if(m==='OPTIONS')return route.fulfill({status:204,headers});
   if(mode==='slow')await new Promise(r=>setTimeout(r,650));
   if(u.pathname.endsWith('/answer-file'))return route.fulfill({body:image,contentType:'image/svg+xml',headers});
   if(u.pathname.endsWith('/questions/7/answer')&&m==='DELETE'){
    deletes++;if(deletes===1)return route.fulfill({status:500,json:{detail:'Synthetic failure'},headers});
    detail={...question,answer_type:null,has_answer:false,answer_url:null};return route.fulfill({json:{message:'Answer deleted'},headers});
   }
   if(u.pathname.endsWith('/questions/7/answer')&&m==='POST'){
    saves++;await new Promise(r=>setTimeout(r,450));
    if(saves===1)return route.fulfill({status:503,json:{detail:'Synthetic save failure'},headers});
    detail={...question,answer_type:'text',has_answer:true,answer_text:'Synthetic answer text',answer_url:null};
    return route.fulfill({json:{...detail,message:'Answer saved successfully'},headers});
   }
   if(u.pathname.endsWith('/questions/7/detail'))return route.fulfill({json:detail,headers});
   if(u.pathname.endsWith('/practice/history'))return route.fulfill({json:[],headers});
   if(u.pathname.endsWith('/analysis/questions'))return route.fulfill({json:[detail],headers});
   if(u.pathname.endsWith('/catalog'))return route.fulfill({json:{paper_count:0,streams:[]},headers});
   return route.fulfill({json:{papers:[],items:[],questions:[],total:0},headers});
  });
  const page=await ctx.newPage(),errors=[];page.on('pageerror',e=>errors.push(e.message));
  await page.goto(base+'/practice?papers=123');await page.getByRole('button',{name:'Show Answer'}).click();
  const photo=page.getByRole('button',{name:'View answer image'});await photo.waitFor();await photo.scrollIntoViewIfNeeded();
  const before=await page.evaluate(()=>scrollY);
  await page.waitForFunction(()=>Array.from(document.images).some(i=>i.alt==='fixture.svg'&&i.complete&&i.naturalWidth>0));
  await photo.click();const dialog=page.getByRole('dialog');await dialog.waitFor();await page.waitForTimeout(350);
  const zoom=dialog.getByRole('button',{name:'Zoom in'});await zoom.click();await zoom.click();assert.ok(await dialog.getByText('150%',{exact:true}).isVisible());
  await page.waitForTimeout(450);
  const bounds=await dialog.locator('img').evaluate(img=>({left:img.getBoundingClientRect().left,parent:img.parentElement.getBoundingClientRect().left,overflow:img.parentElement.scrollWidth>img.parentElement.clientWidth}));
  assert.ok(bounds.left>=bounds.parent-1,'zoom must retain the left edge');assert.ok(bounds.overflow,'zoom must expose horizontal scrolling');
  await page.screenshot({path:path.join(out,'answer-image-'+mode+'.png')});
  await page.keyboard.press('Escape');await dialog.waitFor({state:'detached'});await page.waitForTimeout(350);
  assert.ok(await photo.isVisible());assert.ok(Math.abs(await page.evaluate(()=>scrollY)-before)<100);
  if(mode!=='unsupported'){
   await page.goto(base+'/admin/answers');await page.locator('#subject-select option[value="Java"]').waitFor({state:'attached'});await page.locator('#subject-select').selectOption('Java');
   await page.getByRole('button',{name:/Synthetic Java question/}).click();
   const del=page.getByRole('button',{name:'Delete answer'});await del.click();
   const confirm=page.getByRole('button',{name:'Confirm action'});await confirm.click();assert.equal(deletes,0);
   await confirm.press('Enter');await page.getByText('The action could not be completed. Try again.').waitFor();assert.equal(deletes,1);
   await confirm.press('Enter');await dialog.waitFor({state:'detached'});assert.equal(deletes,2);
   await page.getByRole('button',{name:'Text Answer',exact:true}).click();
   await page.locator('#answer-text').fill('Synthetic answer text');
   const save=page.getByRole('button',{name:'Save & Publish Answer'});await save.evaluate(el=>{for(let i=0;i<5;i++)el.click();});
   await page.getByText('Server error. Please try again later.',{exact:false}).first().waitFor();assert.equal(saves,1);
   await save.click();await page.getByText('Answer saved successfully',{exact:false}).first().waitFor();assert.equal(saves,2);
   await page.screenshot({path:path.join(out,'admin-answer-'+mode+'.png')});
  }
  assert.deepEqual(errors,[]);console.log('PASS answer image and applicable admin flows',mode);await ctx.close();
 }
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exit(1)});
