import assert from 'node:assert/strict';
import {format, ms} from '../src/index.ts';

for (const [unit, suffix, name] of [
  [1000, 's', 'second'], [60000, 'm', 'minute'], [3600000, 'h', 'hour'],
  [86400000, 'd', 'day'], [604800000, 'w', 'week'],
  [2629800000, 'mo', 'month'], [31557600000, 'y', 'year'],
]) {
  for (const sign of [-1, 1]) {
    for (const [ratio, rounded] of [[1.5, 2], [1.49, 1], [2.5, 3]]) {
      const value = sign * ratio * unit;
      assert.equal(format(value), sign * rounded + suffix);
      assert.equal(ms(value, {long: true}), sign * rounded + ' ' + name + (rounded === 1 ? '' : 's'));
    }
  }
}
assert.equal(format(-999.5), '-999.5ms');
assert.equal(format(-59999), '-60s');
console.log('OK');
