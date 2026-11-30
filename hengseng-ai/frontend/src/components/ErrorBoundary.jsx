import React, { Component } from "react";

// A simple error boundary that fits the dark dashboard styling (uses .state-box and .state-title from index.css)
export default class ErrorBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false, error: null };
    this.handleReset = this.handleReset.bind(this);
  }

  static getDerivedStateFromError(error) {
    // Update state so the next render shows the fallback UI.
    return { hasError: true, error };
  }

  componentDidCatch(error, errorInfo) {
    // You could log the error to an external service here.
    console.error("ErrorBoundary caught an error:", error, errorInfo);
  }

  handleReset() {
    // Reset the error state to attempt a re‑render of children.
    this.setState({ hasError: false, error: null });
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="state-box error page-content">
          <h2 className="state-title">Something went wrong</h2>
          <p className="state-desc">
            {this.state.error?.toString() || "An unexpected error occurred in the UI."}
          </p>
          <button className="btn btn-primary" onClick={this.handleReset}>
            Try Again
          </button>
        </div>
      );
    }

    return this.props.children;
  }
}
