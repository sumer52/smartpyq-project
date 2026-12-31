import {test} from 'node:test';import assert from 'node:assert/strict';import {zoomDetent,tickSelection} from '../src/lib/selectionFeedback.js';
test('zoom always snaps to bounded quarter increments, optional haptic never throws',()=>{assert.equal(zoomDetent(.1),.5);assert.equal(zoomDetent(1.13),1.25);assert.equal(zoomDetent(8),4);assert.doesNotThrow(tickSelection);});
