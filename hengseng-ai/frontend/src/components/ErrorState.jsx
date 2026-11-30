import React from "react";
import { AlertTriangle, RefreshCw } from "lucide-react";

export default function ErrorState({ title = "Backend Unavailable", message, onRetry }) {
  return (
    <div className="state-box error" role="alert">
      <AlertTriangle size={28} color="#ef4444" />
      <h3 className="state-title">{title}</h3>
      <p className="state-desc">
        {message || "Could not connect to the FastAPI backend. Ensure it is running on port 8001."}
      </p>
      {onRetry && (
        <button type="button" className="btn btn-primary" onClick={onRetry}>
          <RefreshCw size={14} />
          <span>Retry Connection</span>
        </button>
      )}
    </div>
  );
}
