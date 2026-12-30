import test from 'node:test';
import assert from 'node:assert/strict';
import { academicLink, academicScope, mergeAcademicCatalog, resolveAcademic, scopedStudyPrompt, validateCatalog, listScopedPapers, yearCountsFor } from '../src/lib/academicCatalog.js';
import { recordChatPractice, listLocalPractice, clearLocalPractice } from '../src/lib/practiceHistory.js';

const raw = {paper_count:3,streams:[{name:'B.Sc',paper_count:2,specializations:[{name:'MSCS',paper_count:2,semesters:[{name:'Semester 5',paper_count:2,subjects:[{name:'Java',paper_count:2}]}]}]},{name:'New course',paper_count:1,specializations:[]}]};
const selection = {stream:'bsc',specialization:'mscs',semester:'sem5',subject:'Java'};
const resolved = resolveAcademic(mergeAcademicCatalog(raw), selection);
test('live names, extra subjects and new courses are reachable; aliases do not duplicate semesters',()=>{
  const tree = mergeAcademicCatalog(raw);
  assert.equal(tree.length, 5);
  assert.equal(tree[0].specializations[0].semesters.length,6);
  assert.equal(resolved.subject.paper_count,2);
  assert.equal(academicScope(resolved).semester,'Semester 5');
  assert.match(academicLink(resolved),/specialization=MSCS/);
  assert.match(scopedStudyPrompt('plan',resolved),/B.Sc MSCS Semester 5 Java/);
  assert.equal(resolveAcademic(tree,{}).stream,undefined);
});
test('malformed backend data is not an empty catalog',()=> {
  assert.throws(()=>validateCatalog({streams:[],error:'failed'}));
  assert.throws(()=>validateCatalog(null));
});
test('scoped paging rejects mixed specializations, years and unapproved rows',async()=>{
  const calls=[];
  const base={stream:'B.Sc',specialization:'MSCS',semester:'sem5',subject:'Java',year:2024,status:'approved'};
  const api={getPapers:async params=>{calls.push(params);return params.page===1?{papers:[{...base,id:1},{...base,id:2,specialization:'MSDS'},{...base,id:3,status:'pending'}],total_pages:2}:{papers:[{...base,id:4,year:2025}],total_pages:2};}};
  const list=await listScopedPapers(api,academicScope(resolved));
  assert.deepEqual(list.map(x=>x.id),[1,4]);assert.equal(calls[0].specialization,'MSCS');
  assert.deepEqual(yearCountsFor(list),{2024:1,2025:1});
});
test('local practice tracks explicit review, not skipping; updates rather than duplicates',()=>{
  const data=new Map();globalThis.localStorage={getItem:k=>data.get(k),setItem:(k,v)=>data.set(k,v),removeItem:k=>data.delete(k)};
  const prev={practice_id:'db:7',subject:'Java'};
  const state={last_attempt_id:'db:7',last_attempt_status:'attempted'};
  recordChatPractice(state,prev,'next');assert.equal(listLocalPractice().length,0);
  recordChatPractice(state,prev,'Needs practice');assert.equal(listLocalPractice()[0].status,'attempted');
  recordChatPractice({...state,last_attempt_status:'reviewed'},prev,'Reviewed');assert.equal(listLocalPractice().length,1);assert.equal(listLocalPractice()[0].status,'reviewed');
  clearLocalPractice();assert.equal(listLocalPractice().length,0);
});
