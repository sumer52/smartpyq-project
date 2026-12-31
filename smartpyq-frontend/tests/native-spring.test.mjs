import test from 'node:test';
import assert from 'node:assert/strict';
import {springStep} from '../src/lib/nativeSpring.js';
const spring={stiffness:420,damping:38,mass:.8};
test('shell spring settles without overshoot and retains velocity when retargeted',()=>{
 let x=0,v=0;
 for(let i=0;i<18;i++){[x,v]=springStep(x,v,100,1/60,spring);assert(x>=0&&x<=100);}
 assert(x>98);
 const [reverse,velocity]=springStep(x,v,0,1/120,spring);
 assert(reverse<x&&velocity<0);
 for(let i=0;i<40;i++)[x,v]=springStep(x,v,0,1/60,spring);
 assert(Math.abs(x)<.1);
});
