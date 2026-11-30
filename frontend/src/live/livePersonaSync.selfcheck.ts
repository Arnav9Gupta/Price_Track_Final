/**
 * Offline checks for nine-persona email → demo RBAC mapping (run via tsx if needed).
 */
import assert from 'node:assert/strict';
import { activePersonaFromSession } from '../services/liveApiAdapter';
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

const actorLogin = 'aarav.rao@example.com';
const activePriya = activePersonaFromSession({
  csrf_token: 'x',
  email: 'priya.menon@example.com',
  user_id: 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb',
  actor_user_id: 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',
});
assert.ok(activePriya);
assert.equal(activePriya!.email, 'priya.menon@example.com');
assert.notEqual(activePersonaFromSession({ csrf_token: 'x', actor_user_id: actorLogin })?.email, actorLogin);

console.log('livePersonaSync.selfcheck: ok');