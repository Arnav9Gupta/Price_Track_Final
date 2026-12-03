import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { ConfirmDialog } from './ConfirmDialog';

describe('ConfirmDialog', () => {
  it('renders submit confirmation and fires cancel vs confirm', async () => {
    const user = userEvent.setup();
    const onResolve = vi.fn();
    render(
      <ConfirmDialog
        open
        title="Submit pricing version"
        message="Opportunity Amount: $600,000<br/>Required approvals: BU Head → Sales Lead"
        buttons={[
          { label: 'Cancel', value: 'n' },
          { label: 'Confirm submission', value: 'y', className: 'p' },
        ]}
        onResolve={onResolve}
        onClose={() => onResolve('n')}
      />,
    );
    expect(screen.getByText('Submit pricing version')).toBeInTheDocument();
    expect(screen.getByText(/Opportunity Amount/i)).toBeInTheDocument();
    await user.click(screen.getByText('Cancel'));
    expect(onResolve).toHaveBeenCalledWith('n');
    onResolve.mockClear();
    await user.click(screen.getByText('Confirm submission'));
    expect(onResolve).toHaveBeenCalledWith('y');
  });
});