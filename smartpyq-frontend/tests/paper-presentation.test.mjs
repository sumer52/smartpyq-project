import test from 'node:test';
import assert from 'node:assert/strict';
import { formatFileSize, isSamplePaper, sampleLabel } from '../src/lib/paperPresentation.js';
test('small sizes never display as 0.0 MB',()=>{assert.equal(formatFileSize(800),'800 B');assert.equal(formatFileSize(2048),'2.0 KB');assert.equal(formatFileSize(1048576),'1.0 MB');assert.equal(formatFileSize(null),'');});
test('demo provenance shown without implying approval equals authenticity',()=>{assert.equal(isSamplePaper({is_demo:true}),true);assert.equal(isSamplePaper({tags:['sample']}),true);assert.equal(isSamplePaper({file_name:'demo_pyq_2024.pdf'}),true);assert.equal(isSamplePaper({description:'Demo previous-year question paper'}),true);assert.equal(sampleLabel({is_demo:false,title:'Math 2022'}),null);});
