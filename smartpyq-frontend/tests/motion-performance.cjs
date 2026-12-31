const {chromium}=require('playwright');
const fs=require('node:fs');const path=require('node:path');const assert=require('node:assert/strict');
const base=process.env.SMARTPYQ_TEST_URL||'http://127.0.0.1:4173';
const out=process.env.SMARTPYQ_SCREENSHOTS||'/tmp/smartpyq-motion-evidence';fs.mkdirSync(out,{recursive:true});
const paper={id:123,title:'Synthetic Java exam paper',subject:'Java',stream:'B.Sc',year:2023,semester:'sem5',specialization:'MSCS',status:'approved'};
(async()=>{
const browser=await chromium.launch({executablePath:process.env.CHROME_PATH||undefined,headless:true,args:['--no-sandbox','--disable-dev-shm-usage']});
const ctx=await browser.newContext({viewport:{width:390,height:844},hasTouch:true,isMobile:true,recordVideo:{dir:out,size:{width:390,height:844}},serviceWorkers:'block'});
try{
 await ctx.route('**/*',async route=>{
  const url=new URL(route.request().url());if(url.origin===base||['blob:','data:'].includes(url.protocol))return route.continue();
  if(!url.pathname.startsWith('/api/'))return route.abort();
  const headers={'access-control-allow-origin':'*','access-control-allow-headers':'*','access-control-allow-methods':'GET,POST,OPTIONS'};
  if(route.request().method()==='OPTIONS')return route.fulfill({status:204,headers});
  if(url.pathname.endsWith('/catalog'))return route.fulfill({json:{paper_count:30,streams:[]},headers});
  if(url.pathname.endsWith('/papers/'))return route.fulfill({json:{papers:Array.from({length:30},(_,i)=>({...paper,id:123+i,title:paper.title+' '+(i+1)})),total:30},headers});
  if(url.pathname.endsWith('/download'))return route.fulfill({status:503,json:{detail:'Synthetic preview failure'},headers});
  return route.fulfill({json:{papers:[],items:[],questions:[],total:0},headers});
 });
 const page=await ctx.newPage();const errors=[];page.on('pageerror',e=>errors.push(e.message));const cdp=await ctx.newCDPSession(page);await cdp.send('Emulation.setCPUThrottlingRate',{rate:4});
 await page.goto(base+'/pyq?q=Java');await page.getByRole('button',{name:'Preview Synthetic Java exam paper 1',exact:true}).waitFor();await page.waitForTimeout(300);
 const sampling=page.evaluate(()=>new Promise(resolve=>{
  const times=[];const start=performance.now();let previous=start;
  function frame(now){times.push(now-previous);previous=now;const t=(now-start)/2600;
   if(t<=1){const max=document.documentElement.scrollHeight-innerHeight;window.scrollTo(0,max*.7*Math.sin(Math.PI*t));}
   if(t<1.65)requestAnimationFrame(frame);else resolve(times.slice(1));
  }requestAnimationFrame(frame);
 }));
 await page.waitForTimeout(2800);
 await page.getByRole('button',{name:'Preview Synthetic Java exam paper 1',exact:true}).press('Enter');
 await page.getByRole('dialog').waitFor();await page.keyboard.press('Escape');await page.getByRole('dialog').waitFor({state:'detached'});
 const frames=await sampling;const sorted=[...frames].sort((a,b)=>a-b);
 const result={environment:'Headless Chromium, 390x844 CSS viewport, 4x CPU slowdown, synthetic 30-paper list, no physical-phone GPU',frames:frames.length,averageFps:Math.round(1000/(frames.reduce((a,b)=>a+b,0)/frames.length)*10)/10,p95FrameMs:Math.round(sorted[Math.floor(sorted.length*.95)]*10)/10,over20ms:frames.filter(x=>x>20).length,errors};
 fs.writeFileSync(path.join(out,'frame-timing.json'),JSON.stringify(result,null,2));assert.deepEqual(errors,[]);console.log(result);
 const video=page.video();await page.close();await ctx.close();fs.renameSync(await video.path(),path.join(out,'synthetic-library-scroll.webm'));
}finally{await browser.close();}
})().catch(e=>{console.error(e);process.exit(1)});
