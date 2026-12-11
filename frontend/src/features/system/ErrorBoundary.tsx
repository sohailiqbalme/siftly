import { Component, type ReactNode } from "react";
import type { View } from "../shell/views";
import { ErrorPage } from "./SystemPages";

type ErrorBoundaryProps = {
  onNavigate: (view: View) => void;
  children: ReactNode;
};

type ErrorBoundaryState = {
  error: Error | null;
};

/** Fail-closed boundary (FR-24): a screen that throws is replaced by
 * the plain error page — never a half-rendered screen with figures
 * that cannot be trusted. The request ID is shown when the error
 * carries one (API errors do). Retry clears the boundary and renders
 * the screen again. */
export class ErrorBoundary extends Component<ErrorBoundaryProps, ErrorBoundaryState> {
  state: ErrorBoundaryState = { error: null };

  static getDerivedStateFromError(error: Error): ErrorBoundaryState {
    return { error };
  }

  render() {
    const { error } = this.state;
    if (error) {
      const requestId = (error as { requestId?: unknown }).requestId;
      return (
        <ErrorPage
          onNavigate={this.props.onNavigate}
          onRetry={() => this.setState({ error: null })}
          requestId={typeof requestId === "string" ? requestId : null}
        />
      );
    }
    return this.props.children;
  }
}
