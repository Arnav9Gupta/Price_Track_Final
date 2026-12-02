import assert from 'node:assert/strict';
import { liveMoney, livePctFromFraction, liveRate } from './liveFormatNumbers';

assert.equal(liveMoney(67600.99), '$67,601');
assert.equal(liveRate(30.7), '$31');
assert.equal(livePctFromFraction(0.227), '23%');
assert.notEqual(30.7, 31);

console.log('liveFormatNumbers.selfcheck: ok');