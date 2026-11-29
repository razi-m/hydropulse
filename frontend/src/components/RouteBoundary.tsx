import { Component, Suspense, useEffect, useState } from 'react';
import type { ReactNode } from 'react';

function Recovery() {
  return <div className="hybridRouteActions">
    <button type="button" onClick={() => window.location.reload()}>Reload page</button>
    <a href="/#top">Return to overview</a>
  </div>;
}

/** Blank while loading, announced to assistive technology, and explained if it takes too long. */
export function RouteFallback({ label, timeoutMs = 12000 }: { label: string; timeoutMs?: number }) {
  const [slow, setSlow] = useState(false);
  useEffect(() => {
    const timer = window.setTimeout(() => setSlow(true), timeoutMs);
    return () => window.clearTimeout(timer);
  }, [timeoutMs]);
  return <div className="hybridRouteLoading" role="status">
    {slow ? <div className="hybridRouteNotice">
      <p>The {label} is taking longer than expected. Check your connection, then reload.</p>
      <Recovery/>
    </div> : <span className="sr-only">Loading {label}…</span>}
  </div>;
}

class LoadErrorBoundary extends Component<{ label: string; children: ReactNode }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() { return { failed: true }; }
  render() {
    if (!this.state.failed) return this.props.children;
    return <div className="hybridRouteLoading" role="alert">
      <div className="hybridRouteNotice">
        <p>The {this.props.label} could not be opened. The connection may have dropped or the site may have been updated.</p>
        <Recovery/>
      </div>
    </div>;
  }
}

/** Wrap each lazily loaded view. A route-level key clears an error on navigation. */
export function RouteBoundary({ label, children }: { label: string; children: ReactNode }) {
  return <LoadErrorBoundary label={label}>
    <Suspense fallback={<RouteFallback label={label}/>}>{children}</Suspense>
  </LoadErrorBoundary>;
}
