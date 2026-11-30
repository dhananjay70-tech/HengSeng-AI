import React from "react";
import { NavLink } from "react-router-dom";
import { BarChart3, Globe2, Info, LayoutDashboard, TrendingUp } from "lucide-react";

const NAV_ITEMS = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard },
  { to: "/markets", label: "Market Analysis", icon: Globe2 },
  { to: "/analytics", label: "Analytics", icon: BarChart3 },
  { to: "/about", label: "About", icon: Info },
];

export default function Sidebar({ backendOnline }) {
  return (
    <aside className="sidebar">
      <div className="brand">
        <div className="brand-icon">
          <TrendingUp size={18} />
        </div>
        <div>
          <div className="brand-title">HengSeng AI</div>
          <div className="brand-sub">HKEX &amp; KRX Intelligence</div>
        </div>
      </div>

      <nav className="nav-list" aria-label="Main navigation">
        {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            end={to === "/"}
            className={({ isActive }) => `nav-link${isActive ? " active" : ""}`}
          >
            <Icon size={17} />
            <span>{label}</span>
          </NavLink>
        ))}
      </nav>

      <div className="sidebar-footer">
        <div className={`status-pill ${backendOnline ? "online" : "offline"}`}>
          <span>{backendOnline ? "● Backend Connected" : "● Backend Offline"}</span>
        </div>
      </div>
    </aside>
  );
}
