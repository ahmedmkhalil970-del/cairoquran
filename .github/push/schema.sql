-- Prayer alerts: one row per subscribed phone, plus the server's own VAPID key.
CREATE TABLE IF NOT EXISTS subs (
  id TEXT PRIMARY KEY,          -- first 16 bytes of SHA-256 of the push address
  endpoint TEXT NOT NULL,
  p256dh TEXT NOT NULL,
  auth TEXT NOT NULL,
  lat REAL NOT NULL,
  lng REAL NOT NULL,
  method TEXT NOT NULL,
  madhab TEXT NOT NULL,
  tz TEXT NOT NULL,
  city TEXT,
  lang TEXT NOT NULL,
  prayers TEXT NOT NULL,        -- e.g. fajr,maghrib,isha
  next_at INTEGER,              -- ms since epoch of the next alert
  next_prayer TEXT,
  created INTEGER NOT NULL,
  updated INTEGER NOT NULL,
  fails INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS subs_next ON subs (next_at);
CREATE TABLE IF NOT EXISTS config (k TEXT PRIMARY KEY, v TEXT NOT NULL);
