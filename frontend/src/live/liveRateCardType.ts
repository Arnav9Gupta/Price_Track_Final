import { TYPES } from '../domain/constants';

export type RateCardType = (typeof TYPES)[number];

export type RateCardMapping = {
  rateCardType: RateCardType | null;
  /** Raw Salesforce [Opportunity Type] — unchanged for audit. */
  sourceOpportunityType: string | null;
  unmapped: boolean;
};

const CANONICAL = new Set<string>(TYPES);

function normalizeKey(value: string): string {
  return value.trim().toLowerCase().replace(/\s+/g, ' ');
}

/** Verified Salesforce picklist values → display Rate Card Types (Live Mode only). */
const SALESFORCE_TO_RATE_CARD: Record<string, RateCardType> = {
  expansion: TYPES[1],
  'existing expansion': TYPES[1],
  'new business': TYPES[2],
  'existing new business': TYPES[2],
  renewal: TYPES[0],
  'existing renewal': TYPES[0],
};

/**
 * Map sandbox_project-track.dbo.salesforce_opportunities.[Opportunity Type]
 * to the three supported Rate Card Type labels. Does not use opportunity name/title.
 */
export function mapSalesforceOpportunityTypeToRateCard(raw: string | null | undefined): RateCardMapping {
  const source = (raw ?? '').trim();
  if (!source) {
    return { rateCardType: null, sourceOpportunityType: null, unmapped: true };
  }
  if (CANONICAL.has(source)) {
    return { rateCardType: source as RateCardType, sourceOpportunityType: source, unmapped: false };
  }
  const mapped = SALESFORCE_TO_RATE_CARD[normalizeKey(source)];
  if (mapped) {
    return { rateCardType: mapped, sourceOpportunityType: source, unmapped: false };
  }
  return { rateCardType: null, sourceOpportunityType: source, unmapped: true };
}

export function isRateCardRenewal(rateCardType: string | null | undefined): boolean {
  return rateCardType === TYPES[0];
}

export function isRateCardNewBusinessExisting(rateCardType: string | null | undefined): boolean {
  return rateCardType === TYPES[1];
}

export function isRateCardNewBusinessNew(rateCardType: string | null | undefined): boolean {
  return rateCardType === TYPES[2];
}