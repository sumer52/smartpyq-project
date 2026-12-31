// Real browser interactions against a disposable fake API. No production writes.
const { chromium, firefox, webkit } = require('playwright');
const assert = require('node:assert/strict');
const engine = process.argv[2] || 'chromium';
const base = process.env.AUDIT_URL || 'http://127.0.0.1:4173';
const b64 = x => Buffer.from(JSON.stringify(x)).toString('base64');
const token = 'fixture.'+b64({exp:Math.floor(Date.now()/1000)+3600})+'.fixture';
const library = [
 {id:90,title:'Fixture paper A',subject:'Java',stream:'B.Sc',semester:'sem5',year:2025,status:'pending',file_name:'a.png',uploaded_by:{name:'Test Student'}},
 {id:91,title:'Fixture paper B',subject:'Java',stream:'B.Sc',semester:'sem5',year:2025,status:'pending',file_name:'b.png',uploaded_by:{name:'Test Student'}}
];
(async()=>{
 const b = await ({chromium,firefox,webkit}[engine]).launch(engine==='chromium'&&process.env.CHROME_PATH?{executablePath:process.env.CHROME_PATH,args:['--no-sandbox','--disable-dev-shm-usage']}:{});
 try{
 const c = await b.newContext({viewport:{width:1280,height:800},reducedMotion:'reduce',serviceWorkers:'block'});
 let pending=library.slice(), mutations=[];
 await c.route((process.env.SMARTPYQ_FIXTURE_API || 'https://smartpyq-backend.onrender.com/**'),async r=>{
  const req=r.request(), path=new URL(req.url()).pathname, method=req.method();
  const headers={'access-control-allow-origin':'*','access-control-allow-headers':'*','access-control-allow-methods':'*'};
  const fulfill=(json,status=200)=>r.fulfill({json,status,headers});
  if(method==='OPTIONS') return r.fulfill({status:204,headers});
  if(path.endsWith('/admin-login')){
   const data=req.postDataJSON();
   if(data.email==='student@test.edu') return fulfill({detail:'Admin access required'},403);
   if(data.password!=='fixture-only-password') return fulfill({detail:'Invalid credentials'},401);
   return fulfill({access_token:token,refresh_token:'fixture-refresh',user:{id:1,name:'Fixture Admin',email:'admin@test.edu',role:'admin',tenant_id:1}});
  }
  if(path.includes('/admin/')||path.endsWith('/pending-review')||/\/papers\/\d+\/(approve|reject|download)/.test(path)) assert.equal(req.headers().authorization,'Bearer '+token);
  if(path.endsWith('/admin/stats')) return fulfill({total_papers:2,approved_papers:0,pending_papers:pending.length});
  if(path.endsWith('/pending-review')) return fulfill({papers:pending});
  if(path.endsWith('/download')) return r.fulfill({status:200,headers,contentType:'image/png',body:Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+a88cAAAAASUVORK5CYII=','base64')});
  if(/\/papers\/\d+\/(approve|reject)$/.test(path)) {
   assert.equal(method,'POST'); mutations.push(path);
   pending=pending.filter(item=>!path.includes('/'+item.id+'/'));
   return fulfill({message:path.endsWith('/approve')?'Fixture approved':'Fixture rejected'});
  }
  if(path.endsWith('/logout')) return fulfill({message:'Signed out'});
  if(path.endsWith('/catalog')) return fulfill({streams:[],paper_count:0});
  return fulfill({papers:[],items:[],questions:[],years:[],total:0,subjects:[]});
 });
 const p=await c.newPage();
 await p.goto(base+'/admin/upload');
 await p.waitForURL('**/admin/login');
 await p.getByLabel('Username or email').fill('student@test.edu');
 await p.getByLabel('Password',{exact:true}).fill('fixture-only-password');
 await p.getByRole('button',{name:'Sign in',exact:true}).click();
 await p.getByRole('alert').filter({hasText:'does not have admin access'}).waitFor();
 assert.equal(await p.evaluate(()=>localStorage.getItem('auth_token')),null);
 await p.goto(base+'/admin');
 await p.waitForURL('**/admin/login');
 await p.getByLabel('Username or email').fill('admin@test.edu');
 await p.getByLabel('Password',{exact:true}).fill('incorrect');
 await p.getByRole('button',{name:'Sign in',exact:true}).click();
 await p.getByRole('alert').filter({hasText:'Invalid credentials'}).waitFor();
 await p.getByLabel('Password',{exact:true}).fill('fixture-only-password');
 await p.getByRole('button',{name:'Show password'}).click();
 assert.equal(await p.getByLabel('Password',{exact:true}).getAttribute('type'),'text');
 await p.getByRole('button',{name:'Hide password'}).click();
 await p.getByRole('button',{name:'Sign in',exact:true}).click();
 await p.waitForURL('**/admin');
 await p.getByRole('heading',{name:'Admin Dashboard'}).waitFor();
 await p.reload();
 await p.getByRole('heading',{name:'Admin Dashboard'}).waitFor();
 let row=p.getByRole('row').filter({hasText:'Fixture paper A'});
 await row.getByRole('button',{name:'Review'}).click();
 let dialog=p.getByRole('dialog',{name:'Review submission · #90'});
 await dialog.waitFor();
 await p.keyboard.press('Escape');
 await dialog.waitFor({state:'hidden'});
 await p.waitForFunction(()=>document.activeElement?.textContent.includes('Review'));
 await row.getByRole('button',{name:'Review'}).click();
 await dialog.getByLabel('Admin note (optional)').fill('Verified fixture');
 await dialog.getByRole('button',{name:'Approve Paper'}).click();
 await dialog.waitFor({state:'hidden'});
 await p.getByText('Fixture approved',{exact:true}).waitFor();
 row=p.getByRole('row').filter({hasText:'Fixture paper B'});
 await row.getByRole('button',{name:'Review'}).click();
 dialog=p.getByRole('dialog',{name:'Review submission · #91'});
 await dialog.getByRole('button',{name:'Reject Paper'}).click();
 assert.ok(await dialog.getByRole('button',{name:'Confirm Rejection'}).isDisabled());
 await dialog.getByLabel(/Rejection reason/).fill('Fixture document is not valid');
 await dialog.getByRole('button',{name:'Confirm Rejection'}).click();
 await dialog.waitFor({state:'hidden'});
 await p.getByText('Fixture rejected',{exact:true}).waitFor();
 await p.getByRole('link',{name:'Manage Answers'}).click();
 await p.getByRole('heading',{name:'Answer Management'}).waitFor();
 // Wait for the authenticated upload route itself to render; the persistent
 // layout alone can appear before the lazy route and auth guard settle.
 await p.goto(base+'/admin/upload');
 await p.getByRole('heading',{name:/Add a Question Paper/i}).waitFor();
 const fileInput=p.getByLabel(/Choose one question paper PDF/);
 await fileInput.waitFor({state:'attached'});
 assert.ok(await fileInput.isEnabled());
 await p.waitForURL('**/admin/upload');
 await p.goto(base+'/admin');
 await p.getByRole('button',{name:'Logout',exact:true}).click();
 await p.waitForURL(base+'/');
 assert.equal(await p.evaluate(()=>localStorage.getItem('auth_token')),null);
 await p.goto(base+'/admin/answers');await p.waitForURL('**/admin/login');
 assert.deepEqual(mutations,['/api/v1/papers/90/approve','/api/v1/papers/91/reject']);
 console.log('PASS',engine,'guest redirect, student denied, incorrect password, admin login, reload persistence, keyboard dialog, approval/rejection, answers/upload access, logout');
 await c.close();
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exit(1)});
