import test from 'node:test';
import assert from 'node:assert/strict';
import { academicLink, academicScope, mergeAcademicCatalog, resolveAcademic, scopedStudyPrompt, validateCatalog, listScopedPapers, yearCountsFor } from '../src/lib/academicCatalog.js';

const raw = {paper_count:3,streams:[{name:'B.Sc',paper_count:2,specializations:[{name:'MSCS',paper_count:2,semesters:[{name:'Semester 5',paper_count:2,subjects:[{name:'Java',paper_count:2}]}]}]},{name:'New course',paper_count:1,specializations:[]}]};
const selection = {stream:'bsc',specialization:'mscs',semester:'sem5',subject:'Java'};
const resolved = resolveAcademic(mergeAcademicCatalog(raw), selection);
test('live names, extra subjects and new courses are reachable; aliases do not duplicate semesters',()=>{
  const tree = mergeAcademicCatalog(raw);
  assert.equal(tree.length, 20); // 12 collected entries + 6 B.Sc combinations + live B.Sc + New course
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
  assert.deepEqual(yearCountsFor(list),{2024:{total:1,real:1,demo:0},2025:{total:1,real:1,demo:0}});
});
