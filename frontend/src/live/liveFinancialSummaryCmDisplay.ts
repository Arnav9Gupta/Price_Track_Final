/** Live Financial Summary low-CM UI state (mirrors FinancialSummary rendering gates). */
import type { AppDataMode } from '../context/AppDataContext';
import { formatLiveCm } from './liveFinancial';
import { LOW_OVERALL_CM_WARNING, overallCmLowWarning } from './liveLowContributionMargin';

export function financialSummaryLiveCmState(
  mode: AppDataMode,
  overallCmFraction: number | null,
): {
  lowCmWarning: boolean;
  showBanner: boolean;
  heroCmLabel: string;
  bannerText: string;
} {
  const lowCmWarning = mode === 'live' && overallCmLowWarning(overallCmFraction);
  const heroCmLabel =
    mode === 'live' ? formatLiveCm(overallCmFraction) : overallCmFraction == null ? '' : String(overallCmFraction);
  return {
    lowCmWarning,
    showBanner: lowCmWarning,
    heroCmLabel,
    bannerText: LOW_OVERALL_CM_WARNING,
  };
}