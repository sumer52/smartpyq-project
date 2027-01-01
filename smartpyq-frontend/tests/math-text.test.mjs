import test from 'node:test';
import assert from 'node:assert/strict';
import { tokenizeMath } from '../src/lib/mathText.js';

const maths = (s) => tokenizeMath(s).filter((t) => t.type === 'math').map((t) => t.value);
const plain = (s) => tokenizeMath(s).filter((t) => t.type === 'text').map((t) => t.value).join('');

test('bare LaTeX from extracted questions becomes maths, not raw text', () => {
  assert.deepEqual(maths('Evaluate \\frac{1}{2} + \\sqrt{x}'), ['\\frac{1}{2}', '\\sqrt{x}']);
  assert.match(plain('Evaluate \\frac{1}{2}'), /Evaluate/);
});

test('delimited maths and environments are recognised', () => {
  assert.deepEqual(maths('Find $x^2 + 1$ now'), ['x^2 + 1']);
  assert.equal(tokenizeMath('$$\\int_0^1 x dx$$')[0].display, true);
  assert.equal(tokenizeMath('\\begin{matrix} a & b \\end{matrix}')[0].type, 'math');
});

test('scripts like x^2 and a_n are maths; ordinary prose is untouched', () => {
  assert.deepEqual(maths('If x^2 = 4 and a_n grows'), ['x^2', 'a_n']);
  const prose = 'Explain normalization in DBMS with an example.';
  assert.deepEqual(tokenizeMath(prose), [{ type: 'text', value: prose }]);
});

test('empty and null input are safe', () => {
  assert.deepEqual(tokenizeMath(''), []);
  assert.deepEqual(tokenizeMath(null), []);
});
