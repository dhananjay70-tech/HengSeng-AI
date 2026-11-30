import React from "react";
import { Inbox } from "lucide-react";

export default function EmptyState({ title = "No Data Available", message, action }) {
  return (
    <div className="state-box">
      <Inbox size={28} color="#64748b" />
      <h3 className="state-title">{title}</h3>
      <p className="state-desc">{message}</p>
      {action}
    </div>
  );
}
