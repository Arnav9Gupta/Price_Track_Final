import type { AppDataMode } from '../context/AppDataContext';
import type { PricingCase } from '../domain/types';
import type { LiveWorkspaceFinancialDisplay } from './liveWorkspaceFinancialDisplay';

export type FinancialQuoteComparison = {
  /** Numeric quote used for Difference (full precision). */
  quoteAmount: number | null;
  opportunityAmount: number | null;
  difference: number | null;
  isProvisionalQuote: boolean;
  quoteCurrency: string;
  opportunityCurrency: string;
  /** False when currencies differ or required inputs are missing. */
  canComputeDifference: boolean;
  revenueRestricted: boolean;
};

function parseAmount(raw: unknown): number | null {
  if (raw == null || raw === '') return null;
  const n = Number(raw);
  return Number.isFinite(n) ? n : null;
}

function normalizeCurrency(code: string | null | undefined): string {
  const t = (code ?? 'USD').trim().toUpperCase();
  return t.length === 3 ? t : 'USD';
}

function financialCurrencyCode(apiFinancial?: Record<string, unknown> | null, caseCurrency?: string): string {
  const raw = apiFinancial as { currency_code?: unknown; draft_currency_code?: unknown } | null | undefined;
  return normalizeCurrency(
    (typeof raw?.currency_code === 'string' ? raw.currency_code : null) ??
      (typeof raw?.draft_currency_code === 'string' ? raw.draft_currency_code : null) ??
      caseCurrency,
  );
}

export function resolveFinancialQuoteComparison(input: {
  mode: AppDataMode;
  editable: boolean;
  viewingHistorical: boolean;
  revenueVisible: boolean;
  c: PricingCase;
  approvedQuote?: number | null;
  liveDisplay: LiveWorkspaceFinancialDisplay | null;
  previewCalculatedRevenue?: number | null;
  apiFinancial?: Record<string, unknown> | null;
}): FinancialQuoteComparison {
  const quoteCurrency = financialCurrencyCode(input.apiFinancial, input.c.cur);
  const opportunityCurrency = normalizeCurrency(input.c.cur);
  const opportunityAmount = parseAmount(input.c.src);

  if (!input.revenueVisible) {
    return {
      quoteAmount: null,
      opportunityAmount,
      difference: null,
      isProvisionalQuote: false,
      quoteCurrency,
      opportunityCurrency,
      canComputeDifference: false,
      revenueRestricted: true,
    };
  }

  const useProvisionalDisplay =
    !input.viewingHistorical &&
    input.editable &&
    (input.mode === 'live' || input.mode === 'preview');

  let quoteAmount: number | null = null;
  let isProvisionalQuote = false;

  if (useProvisionalDisplay) {
    if (input.mode === 'live') {
      quoteAmount = input.liveDisplay?.revenue ?? null;
    } else {
      quoteAmount = input.previewCalculatedRevenue ?? null;
    }
    isProvisionalQuote = quoteAmount != null;
  } else if (input.approvedQuote != null && Number.isFinite(input.approvedQuote)) {
    quoteAmount = input.approvedQuote;
  } else if (typeof input.c.quote === 'number' && Number.isFinite(input.c.quote)) {
    quoteAmount = input.c.quote;
  } else if (input.mode === 'live' && input.liveDisplay?.revenue != null) {
    quoteAmount = input.liveDisplay.revenue;
  } else if (input.previewCalculatedRevenue != null && Number.isFinite(input.previewCalculatedRevenue)) {
    quoteAmount = input.previewCalculatedRevenue;
  }

  const currenciesAligned = quoteCurrency === opportunityCurrency;
  const canComputeDifference =
    currenciesAligned &&
    quoteAmount != null &&
    opportunityAmount != null;

  const difference =
    canComputeDifference && quoteAmount != null && opportunityAmount != null
      ? quoteAmount - opportunityAmount
      : null;

  return {
    quoteAmount,
    opportunityAmount,
    difference,
    isProvisionalQuote,
    quoteCurrency,
    opportunityCurrency,
    canComputeDifference,
    revenueRestricted: false,
  };
}