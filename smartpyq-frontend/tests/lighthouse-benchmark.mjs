import lighthouse from 'lighthouse';
import desktopConfig from 'lighthouse/core/config/desktop-config.js';
import { launch } from 'chrome-launcher';
import {mkdirSync, writeFileSync} from 'node:fs';
const base=process.env.AUDIT_URL||'https://smartpyq-project.vercel.app';
const output=process.env.AUDIT_OUTPUT||'reports';
const mode=process.env.AUDIT_FORM_FACTOR;
let failed=false;
const routes=process.argv.slice(2).length?process.argv.slice(2):['/','/pyq','/search?q=Java','/ai','/practice','/repeated-questions','/profile','/admin/login'];
mkdirSync(output,{recursive:true});
for (const path of routes) for(const formFactor of mode?[mode]:['mobile','desktop']){
 const chrome=await launch({chromePath:process.env.CHROME_PATH||undefined,chromeFlags:['--headless','--no-sandbox','--disable-dev-shm-usage',...(process.env.AUDIT_PROXY?['--ignore-certificate-errors',`--proxy-server=${process.env.AUDIT_PROXY}`]:[])]});
 try{
 const result=await lighthouse(base+path,{port:chrome.port,output:'json',logLevel:'error'},formFactor==='desktop'?desktopConfig:undefined);
 const lhr=result.lhr;
 if(lhr.configSettings.formFactor!==formFactor||lhr.configSettings.screenEmulation.mobile!==(formFactor==='mobile'))throw new Error('Lighthouse form-factor mismatch');
 if(lhr.runtimeError)failed=true;
 let id=path==='/'?'home':path.replace(/[^a-zA-Z0-9]+/g,'-').replace(/^-|-$/g,'');
 writeFileSync(`${output}/${id}-${formFactor}.json`,result.report);
 const metrics=Object.fromEntries(['first-contentful-paint','largest-contentful-paint','speed-index','total-blocking-time','cumulative-layout-shift','interactive'].map(k=>[k,lhr.audits[k]?.numericValue]));
 const issues=Object.entries(lhr.audits).filter(([k,v])=>v.score!==null&&v.score<.9&&v.scoreDisplayMode!=='informative').map(([k,v])=>[k,v.score,v.displayValue||'']).slice(0,35);
 console.log('RESULT',JSON.stringify({path,formFactor,finalUrl:lhr.finalDisplayedUrl,error:lhr.runtimeError||null, scores:Object.fromEntries(Object.entries(lhr.categories).map(([k,v])=>[k,Math.round(v.score*100)])),metrics,issues}));
 }catch(e){failed=true;console.log('ERROR',path,formFactor,e.message)}finally{await chrome.kill()}
}

if(failed)process.exitCode=1;
