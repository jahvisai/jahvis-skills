-- ============================================================
-- Accounts table for jah-competitor-finder
-- Run this in your Supabase SQL Editor (one time, safe to re-run).
-- ============================================================
-- Creates the accounts table (your competitor watchlist) if it is missing,
-- or adds the niche_relation tag to an accounts table you already have.
-- Idempotent: safe to run more than once.

-- 1) Build accounts if it does not exist yet. Skips silently if it exists.
CREATE TABLE IF NOT EXISTS accounts (
  id serial PRIMARY KEY,
  handle text NOT NULL,
  account_type text NOT NULL DEFAULT 'competitor',
  platform text NOT NULL DEFAULT 'instagram',
  avg_views integer DEFAULT 0,
  total_videos integer DEFAULT 0,
  follower_count integer DEFAULT 0,
  is_active boolean DEFAULT true,
  category text,
  niche_relation text DEFAULT 'direct',
  notes text,
  created_at timestamp DEFAULT now(),
  updated_at timestamp DEFAULT now(),
  CONSTRAINT accounts_unique UNIQUE (handle, platform)
);

-- 2) Add the niche_relation tag to an existing table (no-op if present).
--    'direct' = same niche as you. 'cross_niche' = adjacent audience.
ALTER TABLE accounts ADD COLUMN IF NOT EXISTS niche_relation text DEFAULT 'direct';

-- 3) Speed up the dedupe lookups the finder runs on every search.
CREATE INDEX IF NOT EXISTS accounts_handle_platform_idx ON accounts (handle, platform);

-- 4) Lock the table down. This table is server-side only. RLS is ON and
-- FORCED with NO policies, so the public (anon or publishable) key is denied
-- every read and write. The finder uses the SERVICE ROLE key, which bypasses
-- RLS by design. Keep that key in .env: never in a browser, never in a repo.
-- Do NOT add an "allow all" policy: it would publish the whole table.
ALTER TABLE accounts ENABLE ROW LEVEL SECURITY;
ALTER TABLE accounts FORCE ROW LEVEL SECURITY;
