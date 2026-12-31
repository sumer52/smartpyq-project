// Real browser interactions against a disposable fake API. No production writes.
const { chromium, firefox, webkit } = require('playwright');
const assert = require('node:assert/strict');
const http = require('node:http');
const engine = process.argv[2] || 'chromium';
const base = process.env.AUDIT_URL || 'http://127.0.0.1:4173';
const origin = new URL(base).origin;
const fixtureOrigin = 'http://127.0.0.1:4180';
assert.equal(new URL(base).hostname,'127.0.0.1','Admin mutations require a loopback UI fixture');
const b64 = x => Buffer.from(JSON.stringify(x)).toString('base64');
const token = 'fixture.'+b64({exp:Math.floor(Date.now()/1000)+3600})+'.fixture';
// A tiny, structurally valid, synthetic PDF; no real exam material or storage.
function fixturePdf() {
 const stream='BT /F1 12 Tf 20 80 Td (QA ONLY - not an exam paper) Tj ET';
 const objects=['<< /Type /Catalog /Pages 2 0 R >>','<< /Type /Pages /Kids [3 0 R] /Count 1 >>','<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 100] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>','<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>','<< /Length '+stream.length+' >>\nstream\n'+stream+'\nendstream'];
 let pdf='%PDF-1.4\n', offsets=[0];
 objects.forEach((obj,i)=>{offsets.push(Buffer.byteLength(pdf));pdf+=(i+1)+' 0 obj\n'+obj+'\nendobj\n'});
 const xref=Buffer.byteLength(pdf);
 pdf+='xref\n0 '+offsets.length+'\n0000000000 65535 f \n'+offsets.slice(1).map(n=>String(n).padStart(10,'0')+' 00000 n \n').join('')+'trailer\n<< /Size '+offsets.length+' /Root 1 0 R >>\nstartxref\n'+xref+'\n%%EOF\n';
 return Buffer.from(pdf);
}
const library = [
 {id:90,title:'Fixture paper A',subject:'Java',stream:'B.Sc',semester:'sem5',year:2025,status:'pending',file_name:'a.png',uploaded_by:{name:'Test Student'}},
 {id:91,title:'Fixture paper B',subject:'Java',stream:'B.Sc',semester:'sem5',year:2025,status:'pending',file_name:'b.png',uploaded_by:{name:'Test Student'}}
];
(async()=>{
 let pending=library.slice(), mutations=[], analyses=0, fixtureError;
 // Use a real loopback HTTP server, not Playwright's route.postDataBuffer:
 // WebKit interception may omit native multipart file data. Verify the bytes
 // received by the server and never forward a request to production.
 const server=http.createServer(async(req,res)=>{
  res.setHeader('access-control-allow-origin',origin);
  res.setHeader('access-control-allow-headers','authorization, content-type, x-request-id');
  res.setHeader('access-control-allow-methods','GET, POST, OPTIONS');
  const fulfill=(json,status=200)=>{res.writeHead(status,{'content-type':'application/json'});res.end(JSON.stringify(json))};
  try{
   const path=new URL(req.url,fixtureOrigin).pathname,method=req.method;
   if(method==='OPTIONS'){res.writeHead(204);return res.end()}
   const chunks=[];for await(const chunk of req)chunks.push(chunk);
   const body=Buffer.concat(chunks);
   if(path.endsWith('/admin-login')){
    const data=JSON.parse(body.toString());
    if(data.email==='student@test.edu') return fulfill({detail:'Admin access required'},403);
    if(data.password!=='fixture-only-password') return fulfill({detail:'Invalid credentials'},401);
    return fulfill({access_token:token,refresh_token:'fixture-refresh',user:{id:1,name:'Fixture Admin',email:'admin@test.edu',role:'admin',tenant_id:1}});
   }
   if(path.includes('/admin/')||path.endsWith('/pending-review')||/\/papers\/\d+\/(approve|reject|download)/.test(path))assert.equal(req.headers.authorization,'Bearer '+token);
   if(path.endsWith('/papers/analyze')||path.endsWith('/papers/upload')){
    assert.equal(method,'POST');assert.equal(req.headers.authorization,'Bearer '+token);
    assert.match(req.headers['content-type'],/^multipart\/form-data;.*boundary=/i);
    assert.ok(body.includes(fixturePdf()),'server must receive the complete original PDF bytes');
    assert.ok(body.includes(Buffer.from('qa-only.pdf')));
    if(path.endsWith('/analyze')){analyses++;return fulfill({confidence:1,metadata:{title:'QA-only fixture paper',stream:'bsc',semester:'sem5',subject:'Computer Science',year:2025,university:'Osmania University'},questions:[]})}
    assert.ok(body.includes(Buffer.from('QA-only fixture paper')));
    assert.ok(body.includes(Buffer.from('name="publish_now"')));
    mutations.push(path);return fulfill({id:92,paper_id:92,status:'approved',message:'Fixture uploaded'},201);
   }
   if(path.endsWith('/admin/stats'))return fulfill({total_papers:2,approved_papers:0,pending_papers:pending.length});
   if(path.endsWith('/pending-review'))return fulfill({papers:pending});
   if(path.endsWith('/download')){res.writeHead(200,{'content-type':'image/png'});return res.end(Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+a88cAAAAASUVORK5CYII=','base64'))}
   if(/\/papers\/\d+\/(approve|reject)$/.test(path)){
    assert.equal(method,'POST');mutations.push(path);
    pending=pending.filter(item=>!path.includes('/'+item.id+'/'));
    return fulfill({message:path.endsWith('/approve')?'Fixture approved':'Fixture rejected'});
   }
   if(path.endsWith('/logout'))return fulfill({message:'Signed out'});
   if(path.endsWith('/catalog'))return fulfill({streams:[],paper_count:0});
   return fulfill({papers:[],items:[],questions:[],years:[],total:0,subjects:[]});
  }catch(e){fixtureError=e;console.error('Fixture server assertion:',e);if(!res.headersSent)fulfill({detail:'Fixture request failed'},500);else res.end()}
 });
 await new Promise((resolve,reject)=>{server.once('error',reject);server.listen(4180,'127.0.0.1',resolve)});
 let b;
 try{
 b=await ({chromium,firefox,webkit}[engine]).launch(engine==='chromium'&&process.env.CHROME_PATH?{executablePath:process.env.CHROME_PATH,args:['--no-sandbox','--disable-dev-shm-usage']}:{});
 const c=await b.newContext({viewport:{width:1280,height:800},reducedMotion:'reduce',serviceWorkers:'block'});
 // Refuse all non-loopback network traffic, even if the Vite build was
 // accidentally configured with the production backend.
 await c.route(url=>url.origin!==origin&&url.origin!==fixtureOrigin,route=>route.abort());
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
 await fileInput.setInputFiles({name:'qa-only.pdf',mimeType:'application/pdf',buffer:fixturePdf()});
 await p.getByRole('button',{name:'Review Upload'}).waitFor();
 await p.getByRole('button',{name:'Review Upload'}).click();
 const skip=p.getByRole('button',{name:'Skip All'});
 await Promise.race([skip.waitFor(),p.getByRole('heading',{name:'Confirm Your Upload'}).waitFor()]);
 if(await skip.isVisible()) await skip.click();
 await p.getByRole('button',{name:'Confirm & Upload'}).click();
 await p.getByText(/Upload successful!/i).waitFor();
 assert.ok(mutations.includes('/api/v1/papers/upload'),'fixture PDF submitted');
 assert.equal(analyses,1,'fixture PDF analyzed over HTTP');
 await p.goto(base+'/admin');
 await p.getByRole('button',{name:'Logout',exact:true}).click();
 await p.waitForURL(base+'/');
 assert.equal(await p.evaluate(()=>localStorage.getItem('auth_token')),null);
 await p.goto(base+'/admin/answers');await p.waitForURL('**/admin/login');
 assert.deepEqual(mutations,['/api/v1/papers/90/approve','/api/v1/papers/91/reject','/api/v1/papers/upload']);
 console.log('PASS',engine,'guest redirect, student denied, incorrect password, admin login, reload persistence, keyboard dialog, approval/rejection, answer access, authenticated PDF submission, logout');
 await c.close();
 }finally{if(b)await b.close();await new Promise(resolve=>server.close(resolve));if(fixtureError)throw fixtureError}
})().catch(e=>{console.error(e);process.exit(1)});
