import { describe, expect, it, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import { ErrorBoundary } from '../src/components/ErrorBoundary';

function BrokenComponent(): never {
  throw new Error('render failed');
}

describe('ErrorBoundary', () => {
  it('renders an accessible fallback after an unexpected render error', () => {
    const error = vi.spyOn(console, 'error').mockImplementation(() => {});

    try {
      render(
        <ErrorBoundary>
          <BrokenComponent />
        </ErrorBoundary>
      );

      expect(screen.getByRole('alert')).toBeTruthy();
      expect(screen.getByRole('button')).toBeTruthy();
    } finally {
      error.mockRestore();
    }
  });
});