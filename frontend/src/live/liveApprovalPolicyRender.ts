/** Approval Policy table source — mirrors LiveAdministrationWorkspace band selection. */
import type { ApprovalPolicyPayload } from './liveAdminApi';

export type ApprovalPolicyRow = ApprovalPolicyPayload['verified_bands'][number];

export function approvalPolicyTableBands(payload: ApprovalPolicyPayload): {
  rows: ApprovalPolicyRow[];
  label: string;
} {
  const useVerified = payload.governance_active && payload.verified_bands.length > 0;
  return {
    rows: useVerified ? payload.verified_bands : payload.reference_bands,
    label: useVerified ? 'Verified SQL governance' : 'Reference requirements',
  };
}