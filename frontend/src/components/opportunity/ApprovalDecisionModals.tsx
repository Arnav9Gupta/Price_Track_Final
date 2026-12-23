import { WorkflowActionModal } from './WorkflowActionModal';

export type ApprovalDecisionModalKind = 'approve' | 'return' | 'reject';

const CONFIG: Record<
  ApprovalDecisionModalKind,
  {
    title: string;
    label: string;
    placeholder: string;
    confirmLabel: string;
    confirmClass: string;
    required: boolean;
  }
> = {
  approve: {
    title: 'Approve Pricing Proposal',
    label: 'Approval Comments',
    placeholder: 'Optional comments for the approval record',
    confirmLabel: 'Confirm Approval',
    confirmClass: 'p',
    required: false,
  },
  return: {
    title: 'Return for Rework',
    label: 'Reason for Rework',
    placeholder: 'Specify the changes required in the pricing proposal.',
    confirmLabel: 'Confirm Return for Rework',
    confirmClass: 'wa',
    required: true,
  },
  reject: {
    title: 'Reject Pricing Proposal',
    label: 'Reason for Rejection',
    placeholder: 'Explain why this pricing proposal is being rejected.',
    confirmLabel: 'Confirm Rejection',
    confirmClass: 'er',
    required: true,
  },
};

export function ApprovalDecisionModals({
  openKind,
  text,
  submitting,
  error,
  onTextChange,
  onClose,
  onConfirm,
}: {
  openKind: ApprovalDecisionModalKind | null;
  text: string;
  submitting: boolean;
  error: string | null;
  onTextChange: (value: string) => void;
  onClose: () => void;
  onConfirm: () => void;
}) {
  if (!openKind) return null;
  const cfg = CONFIG[openKind];
  const confirmDisabled = submitting || (cfg.required && !text.trim());

  return (
    <WorkflowActionModal
      open
      title={cfg.title}
      onClose={submitting ? () => undefined : onClose}
      error={error}
      footer={
        <>
          <button type="button" className="btn" disabled={submitting} onClick={onClose}>
            Cancel
          </button>
          <button
            type="button"
            className={`btn ${cfg.confirmClass}`}
            disabled={confirmDisabled}
            onClick={onConfirm}
          >
            {submitting ? 'Submitting…' : cfg.confirmLabel}
          </button>
        </>
      }
    >
      <label className="pt-workflow-field">
        <span className="pt-workflow-field-label">{cfg.label}</span>
        <textarea
          className="in2 pt-workflow-textarea"
          rows={4}
          value={text}
          disabled={submitting}
          placeholder={cfg.placeholder}
          onChange={(e) => onTextChange(e.target.value)}
        />
      </label>
    </WorkflowActionModal>
  );
}