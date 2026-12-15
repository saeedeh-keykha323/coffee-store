import { Component, type ErrorInfo, type ReactNode } from 'react';

type Props = { children: ReactNode };
type State = { failed: boolean };

export class ErrorBoundary extends Component<Props, State> {
  state: State = { failed: false };

  static getDerivedStateFromError(): State {
    return { failed: true };
  }

  componentDidCatch(error: Error, _info: ErrorInfo) {
    // Keep the UI resilient without sending potentially sensitive details to a remote logger.
    if (import.meta.env.DEV) console.error('Unexpected UI rendering error:', error.name);
  }

  render() {
    if (this.state.failed) {
      return (
        <main className="container py-16" dir="rtl">
          <section className="card mx-auto max-w-xl text-center" role="alert">
            <h1 className="text-xl font-bold">نمایش صفحه با خطا روبه‌رو شد.</h1>
            <p className="mt-3">می‌توانید صفحه را دوباره بارگذاری کنید.</p>
            <button className="btn mt-5" onClick={() => window.location.reload()}>بارگذاری مجدد</button>
          </section>
        </main>
      );
    }
    return this.props.children;
  }
}
