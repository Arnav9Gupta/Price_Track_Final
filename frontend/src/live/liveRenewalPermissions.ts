/** Live Regional COLA administration — Admin and EVP only (not general admin navigation). */
import type { DemoUser } from '../domain/types';

export function canManageRegionalColaLive(user: DemoUser): boolean {
  const role = (user.role ?? '').toLowerCase();
  const cls = (user.cls ?? '').toLowerCase();
  if (cls === 'admin' || role.includes('admin')) return true;
  if (cls === 'evp' || role === 'evp') return true;
  return user.id === 'asha' || user.id === 'priya';
}

export function hideRenewalReviewForUser(user: DemoUser): boolean {
  return user.cls === 'hr';
}