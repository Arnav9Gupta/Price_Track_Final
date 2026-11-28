const KPI_SUB_LABELS: Record<string, string> = {
  'Assigned requests': 'Assigned, not started',
  'In progress': 'Being estimated',
  'Awaiting approval': 'Waiting on assigned reviewers',
  'Rework / revision': 'Returned or revised scope',
  Approved: 'Pricing approved',
  'Owned cases': 'Your opportunity portfolio',
  'Requested / in progress': 'New and active estimates',
  'Revision context': 'Changes being prepared',
  'Approved pricing': 'Approved quotes available',
  'Needs my review': 'Waiting for your decision',
  'Waiting on others': 'With another reviewer',
  'Returned / revision': 'Changes being prepared',
  'All my cases': 'Your review portfolio',
  'My missing-cost tasks': 'Cost information requested',
  Responded: 'Your response recorded',
  'All assigned': 'Your HR assignments',
  'All cases': 'Accessible case portfolio',
  'Exception route': 'Additional review required',
};

export function kpiSubLabel(title: string) {
  return KPI_SUB_LABELS[title] ?? 'Review the current case queue';
}

export function KpiIcon({ label }: { label: string }) {
  return (
    <i className="pt-kpi-icon">
      <svg className="pt-icon" width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        {/await|review|exception/i.test(label) ? (
          <>
            <path d="m12 2 8 4v6c0 5-8 10-8 10S4 17 4 12V6z" />
            <path d="m8 12 3 3 5-6" />
          </>
        ) : /rework|return|revision/i.test(label) ? (
          <>
            <path d="M3 10a9 9 0 1 1 2 9" />
            <path d="M3 4v6h6" />
          </>
        ) : /approv|respond/i.test(label) ? (
          <>
            <path d="m12 2 3 2 4 1 1 4 2 3-2 3-1 4-4 1-3 2-3-2-4-1-1-4-2-3 2-3 1-4 4-1z" />
            <path d="m8 12 3 3 5-6" />
          </>
        ) : /progress|waiting/i.test(label) ? (
          <>
            <circle cx="12" cy="12" r="9" />
            <path d="M12 6v6l4 2" />
          </>
        ) : (
          <path d="M5 3h14l3 12v6H2v-6zM2 15h6l2 3h4l2-3h6" />
        )}
      </svg>
    </i>
  );
}

export const VIEW_CARD_ICON = (
  <svg className="pt-icon" width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <rect x="3" y="3" width="7" height="7" rx="1" />
    <rect x="14" y="3" width="7" height="7" rx="1" />
    <rect x="3" y="14" width="7" height="7" rx="1" />
    <rect x="14" y="14" width="7" height="7" rx="1" />
  </svg>
);

export const VIEW_TABLE_ICON = (
  <svg className="pt-icon" width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d="M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01" />
  </svg>
);