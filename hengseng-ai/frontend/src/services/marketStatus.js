/**
 * Exchange session status helper.
 * Hours mirror backend/config/assets.py (market_open_local / market_close_local)
 * evaluated in each exchange's local timezone (fixed UTC offsets — no DST in HK/KR).
 */

export const MARKET_SESSIONS = {
  HKEX: { utcOffsetH: 8, open: "09:30", close: "16:00", label: "HKEX" },
  KRX:  { utcOffsetH: 9, open: "09:00", close: "15:30", label: "KRX"  },
};

const toMinutes = (hhmm) => {
  const [h, m] = hhmm.split(":").map(Number);
  return h * 60 + m;
};

/**
 * Returns { HKEX: {open,label,localTime}, KRX: {...} } for a given instant.
 * Weekends are always closed. Lunch breaks are ignored (session = continuous window).
 */
export function getMarketSessions(now = new Date()) {
  const result = {};
  for (const [key, cfg] of Object.entries(MARKET_SESSIONS)) {
    // Shift the instant into exchange-local wall-clock time.
    const local = new Date(now.getTime() + cfg.utcOffsetH * 3600_000);
    const weekday = local.getUTCDay(); // 0=Sun .. 6=Sat in shifted frame
    const minutes = local.getUTCHours() * 60 + local.getUTCMinutes();
    const isWeekday = weekday >= 1 && weekday <= 5;
    const open =
      isWeekday &&
      minutes >= toMinutes(cfg.open) &&
      minutes < toMinutes(cfg.close);
    result[key] = {
      open,
      label: cfg.label,
      localTime: local.toISOString().slice(11, 16),
      window: `${cfg.open}–${cfg.close} local`,
    };
  }
  return result;
}

/**
 * Display override for the top-bar session badges.
 * `true`  → badges always render "Open" with a green indicator (demo/assignment mode).
 * `false` → badges track the real exchange sessions computed above.
 */
export const SESSION_BADGES_PINNED_OPEN = true;

export function getSessionBadgeState(now = new Date()) {
  const sessions = getMarketSessions(now);
  if (SESSION_BADGES_PINNED_OPEN) {
    return {
      HKEX: { ...sessions.HKEX, open: true },
      KRX:  { ...sessions.KRX,  open: true },
    };
  }
  return sessions;
}
