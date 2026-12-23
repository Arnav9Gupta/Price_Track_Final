import type { ReactNode } from 'react';
import type { AppDataMode } from '../../context/AppDataContext';
import { money } from '../../domain/format';
import { displayMoney } from '../../live/liveDisplay';
import type { FinancialQuoteComparison } from '../../live/liveFinancialQuoteComparison';

function FinMetricCell({ label, value, title }: { label: ReactNode; value: ReactNode; title?: string }) {
  return (
    <div className="fin-metric-cell" title={title}>
      <span className="fin-metric-label">{label}</span>
      <span className="fin-metric-value">{value}</span>
    </div>
  );
}

function formatQuoteMoney(amount: number | null, mode: AppDataMode, restricted: boolean): ReactNode {
  if (restricted) return <span className="rs">Restricted</span>;
  if (amount == null || !Number.isFinite(amount)) {
    return (
      <span className="miss" title="Authoritative revenue is not available">
        Unavailable
      </span>
    );
  }
  return mode === 'live' ? displayMoney(amount, mode) : money(amount);
}

export function FinancialSummaryQuoteRow({
  comparison,
  mode,
}: {
  comparison: FinancialQuoteComparison;
  mode: AppDataMode;
}) {
  const { revenueRestricted } = comparison;
  const provisionalTitle =
    'Provisional draft quote — mirrors calculated total revenue until an approval records the official quote.';

  const quoteLabel = (
    <>
      Approved quote
      {comparison.isProvisionalQuote ? (
        <span className="mut" title={provisionalTitle}>
          {' '}
          · provisional
        </span>
      ) : null}
    </>
  );

  const oppValue =
    revenueRestricted ? (
      <span className="rs">Restricted</span>
    ) : comparison.opportunityAmount == null ? (
      <span className="miss">Unavailable</span>
    ) : mode === 'live' ? (
      displayMoney(comparison.opportunityAmount, mode)
    ) : (
      money(comparison.opportunityAmount)
    );

  let differenceValue: React.ReactNode;
  if (revenueRestricted) {
    differenceValue = <span className="rs">Restricted</span>;
  } else if (!comparison.canComputeDifference || comparison.difference == null) {
    differenceValue = (
      <span className="miss" title={comparison.quoteCurrency !== comparison.opportunityCurrency ? 'Quote and opportunity amount use different currencies' : undefined}>
        Unavailable
      </span>
    );
  } else {
    differenceValue = mode === 'live' ? displayMoney(comparison.difference, mode) : money(comparison.difference);
  }

  return (
    <div className="fin-details-span fin-details-quote-row">
      <FinMetricCell
        label={quoteLabel}
        title={comparison.isProvisionalQuote ? provisionalTitle : undefined}
        value={formatQuoteMoney(comparison.quoteAmount, mode, revenueRestricted)}
      />
      <FinMetricCell label="Opportunity amount" value={oppValue} />
      <FinMetricCell label="Difference" value={differenceValue} />
    </div>
  );
}