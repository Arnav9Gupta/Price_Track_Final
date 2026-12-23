import { describe, expect, it } from 'vitest';
import { USERS } from '../domain/constants';
import {
  isLiveStandaloneCommentsExcludedUser,
  shouldSuppressStandaloneReviewerComments,
} from './roleStandaloneCommentsPolicy';

describe('roleStandaloneCommentsPolicy', () => {
  it.each([
    ['saleslead', true],
    ['priya', true],
    ['neha', true],
    ['evpfinance', true],
    ['ceo', true],
    ['hr1', true],
    ['hr2', true],
    ['aarav', false],
    ['asha', false],
  ])('user %s excluded=%s', (id, excluded) => {
    const user = USERS.find((u) => u.id === id)!;
    expect(isLiveStandaloneCommentsExcludedUser(user)).toBe(excluded);
    expect(shouldSuppressStandaloneReviewerComments(user, 'live')).toBe(excluded);
    expect(shouldSuppressStandaloneReviewerComments(user, 'preview')).toBe(false);
  });
});