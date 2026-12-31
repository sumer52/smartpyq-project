import {chromium,firefox,webkit} from 'playwright';
import {createRequire} from 'node:module';
import {mkdirSync, writeFileSync} from 'node:fs';
const require=createRequire(import.meta.url);
const axe=require.resolve('axe-core/axe.min.js');
const routes=['/','/pyq','/search?q=Java','/ai','/practice','/repeated-questions','/analyze','/intelligence','/profile','/profile?tab=academic','/profile?tab=activity','/profile?tab=settings','/my-papers','/analysis-history','/admin/login','/contact','/report-issue','/faq','/privacy','/terms','/cookies','/accessibility','/acceptable-use','/error/500','/not-a-real-smartpyq-page','/paper/123','/admin','/admin/upload','/admin/answers'];
const base=process.env.AUDIT_URL||'http://127.0.0.1:4173';
const fixture=process.env.AUDIT_FIXTURE==='1';
const fixtureBackend=process.env.AUDIT_FIXTURE_BACKEND||'https://smartpyq-backend.onrender.com';
const out=process.env.AUDIT_OUTPUT||'.';
const engines={chromium,firefox,webkit};
const engine=process.argv[2]||'chromium';
const results=[];
mkdirSync(out,{recursive:true});
const proxy=process.env.AUDIT_PROXY?{server:process.env.AUDIT_PROXY}:undefined;
const browser=await engines[engine].launch({...(engine==='chromium'&&process.env.CHROME_PATH?{executablePath:process.env.CHROME_PATH,args:['--no-sandbox','--disable-dev-shm-usage']}:{}),...(proxy?{proxy}:{})});
try {
 for(const width of [375,1440]){
 const ctx=await browser.newContext({viewport:{width,height:844},reducedMotion:'reduce',ignoreHTTPSErrors:!!proxy,serviceWorkers:'block',hasTouch:width===375});
 if(fixture) {
  await ctx.route(fixtureBackend+'/**',route=>{
   const path=new URL(route.request().url()).pathname;
   const headers={'access-control-allow-origin':'*'};
   if(path.endsWith('/catalog'))return route.fulfill({json:{paper_count:0,streams:[]},headers});
   if(path.endsWith('/detail'))return route.fulfill({status:404,json:{detail:'Fixture not found'},headers});
   if(path.endsWith('/repeated-questions'))return route.fulfill({json:[],headers});
   if(path.endsWith('/search'))return route.fulfill({json:{query:'Java',papers:[],questions:[],terms:['Java']},headers});
   return route.fulfill({json:{papers:[],items:[],questions:[],years:[],total:0},headers});
  });
  await ctx.route('https://fonts.googleapis.com/**',r=>r.abort());
  await ctx.route('https://fonts.gstatic.com/**',r=>r.abort());
 }
 for(const route of routes) {
 const p=await ctx.newPage();
 const errors=[]; const onError=e=>errors.push(e.message); p.on('pageerror',onError);
 try{
 const response=await p.goto(base+route,{waitUntil:'domcontentloaded',timeout:35000});
 await p.locator('#main-content').waitFor({timeout:15000});
 await p.waitForFunction(()=>!document.querySelector('#main-content > [aria-busy="true"]'),{timeout:15000});
 if(route.startsWith('/admin')&&route!='/admin/login')await p.waitForURL('**/admin/login',{timeout:15000});
 await p.waitForTimeout(1100);
 await p.addScriptTag({path:axe});
 const scan=await p.evaluate(async()=>window.axe.run({runOnly:['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']}));
 const state=await p.evaluate(()=>({main:document.querySelectorAll('main').length,overflow:document.documentElement.scrollWidth>innerWidth+1,title:document.title,headings:document.querySelectorAll('h1').length}));
 const violation=scan.violations.map(v=>({id:v.id,impact:v.impact,nodes:v.nodes.map(n=>({target:n.target,summary:n.failureSummary})).slice(0,12),count:v.nodes.length}));
 const row={engine,width,route,status:response?.status(),final:p.url(),...state,errors,violation,incomplete:scan.incomplete.length};
 console.log(JSON.stringify(row));results.push(row);
 }catch(e){const row={engine,width,route,error:e.message};results.push(row);console.log(JSON.stringify(row));}
 finally{p.off('pageerror',onError);await p.close().catch(()=>{});writeFileSync(`${out}/axe-${engine}.json`,JSON.stringify(results,null,2));}
 }
 await ctx.close();
 }
}finally{await browser.close();}

const failed=results.filter(r=>r.error||r.status!==200||r.main!==1||r.overflow||r.errors?.length||r.violation?.length);
console.log('SUMMARY',JSON.stringify({engine,fixture,checks:results.length,failed:failed.length,routes:failed.map(r=>[r.width,r.route,r.error||r.violation?.map(v=>v.id)||[]])}));
if(failed.length)process.exitCode=1;
