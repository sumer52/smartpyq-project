import {test} from 'node:test';
import assert from 'node:assert/strict';
import {setPaperSaved,isPaperSaved,clearSavedPapers} from '../src/lib/savedPapers.js';
test('save is deterministic and failure does not falsely persist',()=>{
 const map=new Map();globalThis.localStorage={getItem:k=>map.get(k),setItem:(k,v)=>map.set(k,v)};globalThis.window={dispatchEvent(){}};
 const paper={id:8,title:'Fixture'};
 setPaperSaved(paper,true);setPaperSaved(paper,true);assert.equal(isPaperSaved(8),true);
 globalThis.localStorage.setItem=()=>{throw new Error('quota')};
 assert.throws(()=>setPaperSaved(paper,false));assert.equal(isPaperSaved(8),true);
 globalThis.localStorage.setItem=(k,v)=>map.set(k,v);clearSavedPapers();assert.equal(isPaperSaved(8),false);
});
