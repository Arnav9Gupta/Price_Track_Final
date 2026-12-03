import { latest } from '../domain/permissions';
import type { PricingCase } from '../domain/types';

export type ApprovedQuotesPayload = {
  latest_total_revenue?: string | number | null;
  latest_version_number?: number | null;
  by_version_number?: Record<string, string | number | null>;
  source?: string;
};

export function applyApprovedQuotesToCase(
  pricingCase: PricingCase,
  payload: ApprovedQuotesPayload | null | undefined,
): PricingCase {
  if (!payload) return pricingCase;
  const latestRev = payload.latest_total_revenue;
  const quote =
    latestRev != null && latestRev !== '' && Number.isFinite(Number(latestRev))
      ? Number(latestRev)
      : pricingCase.quote;
  const by = payload.by_version_number ?? {};
  const vs = pricingCase.vs.map((v) => {
    const raw = by[String(v.n)];
    if (raw == null || raw === '' || !Number.isFinite(Number(raw))) return v;
    const rev = Number(raw);
    return {
      ...v,
      savedRes: {
        cost: v.savedRes?.cost ?? null,
        rev,
        cm: v.savedRes?.cm ?? null,
        ts: v.savedRes?.ts ?? v.ts,
        odc: v.savedRes?.odc ?? null,
      },
    };
  });
  return { ...pricingCase, quote: typeof quote === 'number' ? quote : pricingCase.quote, vs };
}

/** Overlay / financial row: historical approved version uses its own snapshot revenue. */
export function resolveApprovedQuoteForView(
  c: PricingCase,
  openVersion: number | null | undefined,
  historicalFinancial: Record<string, unknown> | null | undefined,
  payload: ApprovedQuotesPayload | null | undefined,
): number | null {
  const workingN = latest(c).n;
  const viewingHistorical = openVersion != null && openVersion !== workingN;
  if (viewingHistorical) {
    const fromMap = payload?.by_version_number?.[String(openVersion)];
    if (fromMap != null && Number.isFinite(Number(fromMap))) return Number(fromMap);
    const histRev = historicalFinancial?.provisional_total_revenue;
    if (histRev != null && Number.isFinite(Number(histRev))) return Number(histRev);
    const stub = c.vs.find((v) => v.n === openVersion);
    if (stub?.savedRes?.rev != null && Number.isFinite(Number(stub.savedRes.rev))) {
      return Number(stub.savedRes.rev);
    }
    return null;
  }
  if (typeof c.quote === 'number' && Number.isFinite(c.quote)) return c.quote;
  const latestRev = payload?.latest_total_revenue;
  if (latestRev != null && Number.isFinite(Number(latestRev))) return Number(latestRev);
  return null;
}

export function patchCaseApprovedQuote(
  cases: PricingCase[],
  caseId: string,
  totalRevenue: number,
  status?: string,
): PricingCase[] {
  return cases.map((row) =>
    row.id === caseId
      ? {
          ...row,
          quote: totalRevenue,
          status: status && status === 'Approved' ? 'Approved' : row.status,
        }
      : row,
  );
}