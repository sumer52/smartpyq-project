import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { isKnownSampleOnly } from '../src/lib/demoPaper.js';
import { routeSkeletonKind } from '../src/lib/routeSkeleton.js';
test('sample-only paper scope is distinguished from unknown and genuine evidence',()=>{
 assert.equal(isKnownSampleOnly({real_paper_count:0,demo_paper_count:5}),true);
 assert.equal(isKnownSampleOnly({real_paper_count:2,demo_paper_count:5}),false);
 assert.equal(isKnownSampleOnly({paper_count:5}),false);
 assert.equal(isKnownSampleOnly({real_paper_count:0,demo_paper_count:0}),false);
});
test('route skeleton matches public and form flows',()=>{
 assert.equal(routeSkeletonKind('/ai'),'chat');assert.equal(routeSkeletonKind('/contribute'),'form');
 assert.equal(routeSkeletonKind('/admin/login'),'form');assert.equal(routeSkeletonKind('/pyq'),'library');
});
test('all functional icons use Lucide and academic fields keep 16px text',()=>{
 const root=new URL('../src/',import.meta.url);
 const files=readdirSync(root,{recursive:true}).filter(f=>/\.(jsx?|tsx?)$/.test(f));
 for(const f of files)assert.doesNotMatch(readFileSync(new URL(f,root),'utf8'),/from ['"]@heroicons\/react/);
 const css=readFileSync(new URL('../src/pages/HomePage.css',import.meta.url),'utf8');
 assert.match(css,/\.academic-fields select[^}]*font-size:16px/);
 assert.doesNotMatch(css,/font-size:\s*11\.5px/);
});
