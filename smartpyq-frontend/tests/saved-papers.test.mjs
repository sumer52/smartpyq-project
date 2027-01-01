import { test } from 'node:test';
import assert from 'node:assert/strict';
import { clearSavedPapers, isPaperSaved, listSavedPapers, toggleSavedPaper } from '../src/lib/savedPapers.js';
test('saving, removing and clearing are atomic; rejected storage writes never report success',()=>{
  const map = new Map();let fail=false,events=0;
  globalThis.localStorage={getItem:k=>map.get(k)||null,setItem:(k,v)=>{if(fail)throw new Error('QuotaExceededError');map.set(k,v)}};
  globalThis.window={dispatchEvent:()=>events++};globalThis.CustomEvent=class {constructor(type){this.type=type}};
  const a={id:1,title:'Fixture paper A'},b={id:2,title:'Fixture paper B'};
  assert.equal(toggleSavedPaper(a),true);assert.equal(toggleSavedPaper(b),true);
  assert.equal(events,2);fail=true;
  assert.throws(()=>toggleSavedPaper(a),/Could not update saved papers/);
  assert.throws(()=>toggleSavedPaper({id:3,title:'Fixture C'}),/Could not update saved papers/);
  assert.throws(()=>clearSavedPapers(),/Could not update saved papers/);
  assert.equal(events,2);assert.equal(isPaperSaved(1),true);assert.equal(isPaperSaved(3),false);
  assert.deepEqual(listSavedPapers().map(p=>p.id),[2,1]);
  fail=false;assert.equal(toggleSavedPaper(a),false);clearSavedPapers();
  assert.deepEqual(listSavedPapers(),[]);assert.equal(events,4);
  delete globalThis.localStorage;delete globalThis.window;delete globalThis.CustomEvent;
});
