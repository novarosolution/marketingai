"use client";

import React from "react";
import { ErrorState } from "@/components/ui/error-state";

type Props = {
  children: React.ReactNode;
  /** Short label for which area failed (e.g. "Dashboard"). */
  label?: string;
};

type State = { error: Error | null };

/** Catches render errors so one failed widget never blanks the whole page. */
export class ErrorBoundary extends React.Component<Props, State> {
  state: State = { error: null };

  static getDerivedStateFromError(error: Error): State {
    return { error };
  }

  componentDidCatch(error: Error, info: React.ErrorInfo) {
    if (process.env.NODE_ENV === "development") {
      console.error(`[ErrorBoundary${this.props.label ? `: ${this.props.label}` : ""}]`, error, info);
    }
  }

  private retry = () => {
    this.setState({ error: null });
  };

  render() {
    if (this.state.error) {
      return (
        <ErrorState
          title={this.props.label ? `${this.props.label} failed to load` : "Something went wrong"}
          description="This section hit an unexpected error. Retry or navigate away — your data is safe."
          onRetry={this.retry}
        />
      );
    }
    return this.props.children;
  }
}
