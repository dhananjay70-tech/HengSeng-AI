import React from "react";

export default function LoadingState({ message = "Loading market intelligence..." }) {
  return (
    <div className="state-box" role="status" aria-live="polite">
      <div className="spinner" />
      <p className="state-title">Loading</p>
      <p className="state-desc">{message}</p>
    </div>
  );
}
