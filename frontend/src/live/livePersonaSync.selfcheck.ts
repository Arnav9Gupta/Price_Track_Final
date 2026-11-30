/**
 * Offline checks for nine-persona email → demo RBAC mapping and auth response parsing.
 */
import assert from 'node:assert/strict';
import { activePersonaFromSession } from '../services/liveApiAdapter';
import {
  PersonaAuthParseError,
  activePersonaFromSessionBody,
  parsePersonaSwitchResponse,
  parseSessionResponse,
} from './livePersonaAuth';
import { LOCAL_DEV_PERSONAS, demoUserForSessionEmail, personaUidForEmail } from './localDevPersonas';

for (const p of LOCAL_DEV_PERSONAS) {
  const uid = personaUidForEmail(p.email);
  assert.ok(uid, `missing uid for ${p.email}`);
  const user = demoUserForSessionEmail(p.email);
  assert.equal(user.name, p.name, p.email);
  assert.equal(user.role, p.role, p.email);
  assert.equal(user.id, uid, p.email);
}

const priya = demoUserForSessionEmail('priya.menon@example.com');
assert.equal(priya.cls, 'cp');
const aarav = demoUserForSessionEmail('aarav.rao@example.com');
assert.equal(aarav.cls, 'est');

assert.equal(personaUidForEmail(undefined), undefined);
assert.equal(personaUidForEmail(null), undefined);
assert.doesNotThrow(() => demoUserForSessionEmail(''));

const actorLogin = 'aarav.rao@example.com';
const activePriya = activePersonaFromSession({
  csrf_token: 'x',
  email: 'priya.menon@example.com',
  user_id: 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb',
  actor_user_id: 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',
});
assert.ok(activePriya);
assert.equal(activePriya!.email, 'priya.menon@example.com');
assert.equal(activePersonaFromSessionBody({ csrf_token: 'x', actor_user_id: actorLogin }), null);

const goodSwitch = parsePersonaSwitchResponse({
  switched: true,
  email: 'priya.menon@example.com',
  user_id: 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb',
  actor_user_id: 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',
});
assert.equal(goodSwitch.email, 'priya.menon@example.com');

for (const bad of [
  {},
  { email: 'a@b.com' },
  { user_id: 'uuid' },
  { email: null, user_id: 'x' },
  { email: '  ', user_id: 'x' },
]) {
  assert.throws(() => parsePersonaSwitchResponse(bad), PersonaAuthParseError);
}

assert.throws(() => parseSessionResponse(null), PersonaAuthParseError);
assert.throws(() => parseSessionResponse({ email: 'a@b.com' }), PersonaAuthParseError);

const staleGet = activePersonaFromSessionBody({
  csrf_token: 'tok',
  email: 'aarav.rao@example.com',
  user_id: 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',
});
assert.ok(staleGet);
const postPersona = parsePersonaSwitchResponse({
  email: 'priya.menon@example.com',
  user_id: 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb',
});
assert.notEqual(staleGet!.user_id, postPersona.user_id);

console.log('livePersonaSync.selfcheck: ok');