import { isRenewal } from '../domain/deckHelpers';
import { validRegionalPct } from '../domain/renewalCola';
import type { PricingCase, Version } from '../domain/types';
import type { RenewalReviewApi } from './liveRenewalReviewState';
import { numOrNull, resolveMasterColaPct, resolveVersionColaPct } from './liveRenewalReviewState';

export type LiveColaReadinessStatus =
  | 'not_applicable'
  | 'loading'
  | 'ready'
  | 'missing_mandatory_snapshot'
  | 'client_partner_review_pending'
  | 'finance_definition_required';

export type LiveColaReadiness = {
  status: LiveColaReadinessStatus;
  mandatoryCola: boolean;
  snapPct: number | null;
  /** When status is not ready/loading/not_applicable — message for Checks panel. */
  checkMessage: string | null;
};

export function resolveLiveColaReadiness(
  c: PricingCase,
  v: Version,
  renewalReview: RenewalReviewApi | null | undefined,
  dbMasterPct?: number | null,
): LiveColaReadiness {
  if (!isRenewal(c)) {
    return { status: 'not_applicable', mandatoryCola: false, snapPct: null, checkMessage: null };
  }
  if (renewalReview === undefined) {
    return { status: 'loading', mandatoryCola: false, snapPct: null, checkMessage: null };
  }

  const mandatoryCola = Boolean(v.mandatoryCola || renewalReview?.mandatory_cola === true);
  const snapPct = resolveVersionColaPct(c, v, renewalReview);

  if (mandatoryCola) {
    if (validRegionalPct(snapPct)) {
      return { status: 'ready', mandatoryCola, snapPct, checkMessage: null };
    }
    return {
      status: 'missing_mandatory_snapshot',
      mandatoryCola,
      snapPct,
      checkMessage: `Working-draft Regional COLA snapshot missing for ${c.region}; reload the case or save draft to capture the active master`,
    };
  }

  if (validRegionalPct(snapPct)) {
    return { status: 'ready', mandatoryCola, snapPct, checkMessage: null };
  }

  const masterPct = resolveMasterColaPct(dbMasterPct, renewalReview);
  const review = renewalReview?.client_partner_review?.trim();
  const cpPending = review === 'Pending' || review === 'Not requested';

  if (cpPending && validRegionalPct(masterPct)) {
    return {
      status: 'client_partner_review_pending',
      mandatoryCola,
      snapPct,
      checkMessage: 'Client Partner COLA review pending',
    };
  }

  if (!validRegionalPct(masterPct)) {
    return {
      status: 'finance_definition_required',
      mandatoryCola,
      snapPct,
      checkMessage: 'COLA awaits Finance definition',
    };
  }

  return {
    status: 'finance_definition_required',
    mandatoryCola,
    snapPct,
    checkMessage: 'COLA awaits Finance definition',
  };
}

export function liveColaCheckFromReadiness(readiness: LiveColaReadiness): [boolean, string] | null {
  if (readiness.status === 'ready' || readiness.status === 'not_applicable' || readiness.status === 'loading') {
    return null;
  }
  const msg = readiness.checkMessage ?? 'COLA readiness check failed';
  return [false, msg];
}