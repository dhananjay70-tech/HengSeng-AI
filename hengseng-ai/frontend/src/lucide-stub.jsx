// Stub module for lucide-react icons to satisfy Vite build when the actual library cannot be resolved.
// Each exported component is a minimal React component that renders nothing.
// This preserves the import statements across the codebase without pulling in the full icon library.

import React from "react";

// Helper to create a dummy component
const createDummy = (name) => {
  const Component = () => null;
  Component.displayName = name;
  return Component;
};

// List of icons used in the project (add more if needed)
export const ArrowDownRight = createDummy("ArrowDownRight");
export const ArrowRight = createDummy("ArrowRight");
export const ArrowUpRight = createDummy("ArrowUpRight");
export const Inbox = createDummy("Inbox");
export const AlertTriangle = createDummy("AlertTriangle");
export const RefreshCw = createDummy("RefreshCw");
export const Search = createDummy("Search");
export const BarChart3 = createDummy("BarChart3");
export const Globe2 = createDummy("Globe2");
export const Info = createDummy("Info");
export const LayoutDashboard = createDummy("LayoutDashboard");
export const TrendingUp = createDummy("TrendingUp");
export const ArrowLeft = createDummy("ArrowLeft");
export const Activity = createDummy("Activity");
export const Layers = createDummy("Layers");
export const Play = createDummy("Play");
export const TrendingDown = createDummy("TrendingDown");
// Additional icons (if any) can be added here.
export const Radio = createDummy("Radio");
export const Newspaper = createDummy("Newspaper");
export const Database = createDummy("Database");
export const Globe = createDummy("Globe");
