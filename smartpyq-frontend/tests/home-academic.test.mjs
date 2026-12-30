import test from 'node:test';
import assert from 'node:assert/strict';
import { academicOptions, academicQuery, changeSelection, contextPrompt, emptySelection, validYears, validateSelection } from '../src/lib/homeAcademic.js';

const tree=[{name:'B.Sc',paper_count:3,specializations:[
  {name:'MSCS',paper_count:2,semesters:[{name:'sem5',paper_count:2,subjects:[{name:'Java',paper_count:2},{name:'Missing',paper_count:0}]}]},
  {name:'MPCS',paper_count:1,semesters:[{name:'sem4',paper_count:1,subjects:[{name:'Java',paper_count:1}]}]}
]}];
const original={stream:'B.Sc',spec:'MSCS',sem:'sem5',subject:'Java',year:'2025'};

test('dependency selections clear stale semester, subject and year on specialization change',()=>{
  const selection=changeSelection(original,'spec','MPCS');
  assert.deepEqual(selection,{stream:'B.Sc',spec:'MPCS',sem:'',subject:'',year:''});
  assert.deepEqual(academicOptions(tree,selection).semesters.map(n=>n.name),['sem4']);
});
test('saved preference is revalidated against current catalog and invalid branches removed',()=>{
  assert.deepEqual(validateSelection(tree,original),original);
  assert.deepEqual(validateSelection(tree,{...original,spec:'Unknown'}),{...emptySelection(),stream:'B.Sc'});
  assert.deepEqual(validateSelection(tree,{...original,subject:'Missing'}),{...original,subject:'',year:''});
});
test('year and specialization filters round-trip and only actual positive years are shown',()=>{
  assert.deepEqual(validYears([{year:2024,paper_count:0},{year:2023,paper_count:1},{year:2026,paper_count:2}]).map(r=>r.year),[2026,2023]);
  const params=new URLSearchParams(academicQuery(original));
  assert.equal(params.get('specialization'),'MSCS');
  assert.equal(params.get('year'),'2025');
  assert.match(contextPrompt('Explain this',original),/B\.Sc \/ MSCS \/ sem5 \/ Java \/ 2025/);
});
