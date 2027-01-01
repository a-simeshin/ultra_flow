import assert from 'node:assert/strict';
import {parse} from '../src/index.ts';

assert.equal(parse('1:02:03'), 3723000);
assert.equal(parse('-000:00:59'), -59000);
assert.equal(parse('120:59:59'), 435599000);
assert.equal(parse('0:00:00'), 0);
for (const invalid of ['1:60:00', '1:00:60', '0:1:00', '1:00:0', '1:02', ':00:00',
                       '+1:00:00', ' 1:00:00', '1:00:00s', '1:00:00.5']) {
  assert.ok(Number.isNaN(parse(invalid)), invalid);
}
assert.equal(parse('-1.5 HRS'), -5400000);
assert.equal(parse('123'), 123);
assert.throws(() => parse('1'.repeat(95) + ':00:00'));
console.log('OK');
