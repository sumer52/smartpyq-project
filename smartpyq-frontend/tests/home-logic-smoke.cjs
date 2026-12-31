const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const BASE = process.env.SMARTPYQ_TEST_URL || 'http://127.0.0.1:4173';
const own = {stream:'B.Sc',specialization:'MSCS',semester:'Semester 5',subject:'Java',status:'approved'};
const papers = [
 {...own,id:101,title:'Java MSCS 2025',year:2025},
 {...own,id:102,title:'Java MSCS 2024',year:2024},
 {...own,id:103,title:'Java MSDS 2024',year:2024,specialization:'MSDS'}
];
const catalog={paper_count:3,streams:[{name:'B.Sc',paper_count:3,specializations:['MSCS','MSDS'].map((name,i)=>({name,paper_count:i?1:2,semesters:[{name:'Semester 5',paper_count:i?1:2,subjects:[{name:'Java',paper_count:i?1:2}]}]}))}]};
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROME_PATH||undefined,headless:true,args:['--no-sandbox','--disable-dev-shm-usage']});
 for(const width of [390,1440]){
  const context=await browser.newContext({viewport:{width,height:width===390?844:900},hasTouch:width===390,isMobile:width===390,deviceScaleFactor:1,serviceWorkers:'block',reducedMotion:'reduce'});
  const errors=[],requests=[];
  await context.route('https://smartpyq-backend.onrender.com/**',async route=>{
    const url=new URL(route.request().url()),path=url.pathname;
    const headers={'access-control-allow-origin':'*','access-control-allow-headers':'*','access-control-allow-methods':'GET,POST,OPTIONS'};
    if(route.request().method()==='OPTIONS')return route.fulfill({status:204,headers});
    let json={};
    if(path.endsWith('/papers/catalog'))json=catalog;
    else if(path.endsWith('/papers/')){requests.push(Object.fromEntries(url.searchParams));json={papers,total:papers.length,total_pages:1};}
    else if(path.endsWith('/search'))json={papers:[],questions:[],query:url.searchParams.get('q'),terms:[]};
    else if(path.endsWith('/chat/simple')){
      const body=route.request().postDataJSON();
      assert.equal(body.study_mode,'practice');
      json=body.study_query==='Reviewed'?{response:'Fixture review recorded.',study_state:{mode:'practice',practice_id:'db:2',last_attempt_id:'db:1',last_attempt_status:'reviewed',subject:'Java'}}:{response:'Fixture question. What is Java?',study_state:{mode:'practice',practice_id:'db:1',subject:'Java',paper_ids:[101,102]}};
    }
    else if(path.endsWith('/analysis/questions'))json=[];
    return route.fulfill({json,headers});
  });
  await context.route('https://fonts.googleapis.com/**',r=>r.abort());
  await context.route('https://fonts.gstatic.com/**',r=>r.abort());
  const page=await context.newPage();page.on('pageerror',e=>errors.push(e.message));
  await page.goto(BASE);await page.getByText('3 approved papers').waitFor();
  if (width === 390) {
    assert.equal(requests.filter(r=>r.per_page==='3').length,0,'recent shelf does not compete with mobile first paint');
  }
  await page.getByRole('heading',{name:'Recently added papers'}).scrollIntoViewIfNeeded();
  await page.getByText('Java MSCS 2025',{exact:true}).waitFor();
  assert.ok(requests.some(r=>r.per_page==='3'),'recent shelf requested on approach');
  await page.locator('.study-main-actions button').click();
  await page.getByRole('alert').filter({hasText:'Choose your course'}).waitFor();
  await page.locator('[data-academic-field=stream]').selectOption('bsc');
  await page.locator('[data-academic-field=specialization]').selectOption('mscs');
  await page.locator('[data-academic-field=semester]').selectOption('sem5');
  await page.locator('[data-academic-field=subject]').selectOption('Java');
  await page.getByText('2 papers for your selection',{exact:true}).waitFor();
  await page.reload();await page.getByText('2 papers for your selection',{exact:true}).waitFor();
  assert.equal(await page.locator('[data-academic-field=subject]').inputValue(),'Java');
  await page.locator('.study-main-actions button').click();
  await page.waitForURL('**/ai?mode=plan&*');
  const box=page.getByRole('textbox',{name:'Ask the AI assistant'});await box.waitFor();assert.match(await box.inputValue(),/B.Sc MSCS Semester 5 Java/);
  await page.goto(BASE);await page.getByText('2 papers for your selection',{exact:true}).waitFor();
  await page.getByRole('button',{name:/Analyze PYQs Compare/}).click();
  await page.waitForURL('**/ai?mode=analysis&*');
  await box.waitFor();assert.match(await box.inputValue(),/paper IDs 101, 102/);assert.ok(!(await box.inputValue()).includes('103'));
  await page.goto(BASE);await page.getByText('2 papers for your selection',{exact:true}).waitFor();
  await page.getByRole('button',{name:/Practice questions Revise/}).click();await page.waitForURL('**/ai?mode=practice&*');
  await box.waitFor();await page.getByRole('button',{name:'Send message'}).click();
  await page.getByText('Fixture question. What is Java?',{exact:true}).waitFor();
  await box.fill('Reviewed');await page.getByRole('button',{name:'Send message'}).click();
  await page.getByText('Fixture review recorded.',{exact:true}).waitFor();
  await page.goto(BASE+'/profile?tab=activity');await page.getByText(/Reviewed ·/).waitFor();
  await page.goto(BASE);await page.getByText('2 papers for your selection',{exact:true}).waitFor();
  await page.getByRole('link',{name:'Open my papers'}).click();
  await page.getByRole('button',{name:'Browse papers from 2024'}).waitFor({timeout:10000});
  assert.equal(await page.getByRole('button',{name:'Browse papers from 2024'}).getByText('1 paper',{exact:true}).count(),1);
  await page.getByRole('button',{name:'Browse papers from 2024'}).click();
  await page.getByText('Java MSCS 2024',{exact:true}).waitFor();
  assert.equal(await page.getByText('Java MSDS 2024',{exact:true}).count(),0);
  assert.ok(requests.some(r=>r.specialization==='MSCS'&&r.year==='2024'));
  await page.goto(BASE+'/practice?papers=101');await page.getByRole('heading',{name:'Exam Practice Mode'}).waitFor();
  await page.waitForTimeout(400);
  assert.equal(await page.getByText(/Showing the built-in practice set/).count(),0);
  await page.goto(BASE);await page.getByText('2 papers for your selection',{exact:true}).waitFor();
  await page.locator('[data-academic-field=stream]').selectOption('bcom');
  assert.equal(await page.locator('[data-academic-field=specialization]').inputValue(),'');
  assert.ok(await page.locator('[data-academic-field=semester]').isDisabled());
  await page.getByRole('searchbox',{name:'Search papers and questions'}).fill('Java 2024');
  await page.locator('.study-search button').click();
  await page.waitForURL('**/search?q=Java%202024');
  assert.deepEqual(errors,[]);
  console.log('PASS homepage logic, scoped papers, mock AI review, persisted progress, search and dependency reset',width);
  await context.close();
 }
 await browser.close();
})().catch(e=>{console.error(e);process.exit(1)});
