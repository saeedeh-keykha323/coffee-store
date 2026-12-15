import { describe, expect, it, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import { ErrorBoundary } from '../src/components/ErrorBoundary';

function BrokenComponent() {
  throw new Error('render failed');
}

describe('ErrorBoundary', () => {
  it('renders an accessible fallback after an unexpected render error', () => {
    const error = vi.spyOn(console, 'error').mockImplementation(() => undefined);
    render(<ErrorBoundary><BrokenComponent /></ErrorBoundary>);
    expect(screen.getByRole('alert')).toBeTruthy();
    expect(screen.getByRole('button', { name: 'بارگذاری مجدد' })).toBeTruthy();
    error.mockRestore();
  });
});
