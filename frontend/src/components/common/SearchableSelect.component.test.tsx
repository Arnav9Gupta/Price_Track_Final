import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { SearchableSelect } from './SearchableSelect';

describe('SearchableSelect', () => {
  it('filters options case-insensitively and commits canonical selection', async () => {
    const user = userEvent.setup();
    const onCommit = vi.fn();
    render(
      <SearchableSelect
        value=""
        options={['Analytics', 'Data Engineering', 'BI']}
        placeholder="Select Category"
        ariaLabel="Category"
        onCommit={onCommit}
      />,
    );
    const input = screen.getByRole('combobox', { name: 'Category' });
    await user.click(input);
    await user.type(input, 'data');
    expect(screen.getByText('Data Engineering')).toBeInTheDocument();
    await user.click(screen.getByText('Data Engineering'));
    expect(onCommit).toHaveBeenCalledWith('Data Engineering');
  });
});