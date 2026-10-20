import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { EmptyState, ErrorState, LoadingState } from './states';

describe('Reusable states', () => {
  it('announces loading to assistive technology', () => {
    render(<LoadingState label="Loading workspace" />);
    expect(screen.getByRole('status')).toHaveTextContent('Loading workspace');
  });
  it('explains empty content', () => {
    render(<EmptyState title="No data connected" description="Connect a source later." />);
    expect(screen.getByRole('heading')).toHaveTextContent('No data connected');
  });
  it('provides a working error recovery action', () => {
    const retry = vi.fn();
    render(<ErrorState message="Connection failed" onRetry={retry} />);
    expect(screen.getByRole('alert')).toHaveTextContent('Connection failed');
    fireEvent.click(screen.getByRole('button', { name: 'Try again' }));
    expect(retry).toHaveBeenCalledOnce();
  });
});
