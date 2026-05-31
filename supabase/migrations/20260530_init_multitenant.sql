-- Life Predictor — initial multi-tenant schema.
--
-- Run this once in the Supabase SQL Editor (Dashboard → SQL Editor → New query).
-- It is idempotent for tables (IF NOT EXISTS) but policies/triggers will error
-- on re-run; that's fine for v1.

-- ---------------------------------------------------------------------------
-- oauth_tokens — Google provider tokens per user.
--
-- Supabase Auth gives us a one-time provider_token + provider_refresh_token at
-- sign-in, but does NOT refresh them. We persist them here and refresh
-- ourselves in the integration-service when access_token is near expiry.
-- ---------------------------------------------------------------------------
create table if not exists public.oauth_tokens (
  user_id        uuid        not null references auth.users(id) on delete cascade,
  provider       text        not null,                   -- 'google'
  access_token   text        not null,
  refresh_token  text,                                   -- nullable: only present on first consent
  expires_at     timestamptz not null,
  scopes         text[]      not null default '{}',
  updated_at     timestamptz not null default now(),
  primary key (user_id, provider)
);

-- ---------------------------------------------------------------------------
-- openviking_keys — one OpenViking USER per Supabase user.
--
-- At signup we POST to OpenViking's admin API to mint a user; we stash the
-- returned key here. Integration-service uses it as X-API-Key for every
-- outbound OpenViking call on that user's behalf.
-- ---------------------------------------------------------------------------
create table if not exists public.openviking_keys (
  user_id     uuid        primary key references auth.users(id) on delete cascade,
  account_id  text        not null,   -- e.g. 'predictor'
  ov_user_id  text        not null,   -- e.g. the Supabase user.id stringified
  user_key    text        not null,   -- secret
  created_at  timestamptz not null default now()
);

-- ---------------------------------------------------------------------------
-- simulations — prediction-run history per user.
-- ---------------------------------------------------------------------------
create table if not exists public.simulations (
  id                      uuid        primary key default gen_random_uuid(),
  user_id                 uuid        not null references auth.users(id) on delete cascade,
  query                   text        not null,
  status                  text        not null default 'pending'
                          check (status in ('pending','running','complete','failed')),
  mirofish_simulation_id  text,
  result                  jsonb,
  error                   text,
  created_at              timestamptz not null default now(),
  updated_at              timestamptz not null default now()
);
create index if not exists simulations_user_created_idx
  on public.simulations (user_id, created_at desc);

-- ---------------------------------------------------------------------------
-- ingestion_jobs — per-source ingestion status per user (Gmail/Calendar/Drive).
-- ---------------------------------------------------------------------------
create table if not exists public.ingestion_jobs (
  id               uuid        primary key default gen_random_uuid(),
  user_id          uuid        not null references auth.users(id) on delete cascade,
  source           text        not null
                   check (source in ('gmail','calendar','drive','notion','slack','voice')),
  status           text        not null default 'pending'
                   check (status in ('pending','running','complete','failed')),
  items_processed  integer     not null default 0,
  error            text,
  started_at       timestamptz not null default now(),
  finished_at      timestamptz
);
create index if not exists ingestion_jobs_user_started_idx
  on public.ingestion_jobs (user_id, started_at desc);

-- ---------------------------------------------------------------------------
-- updated_at auto-touch trigger for simulations.
-- ---------------------------------------------------------------------------
create or replace function public.touch_updated_at()
returns trigger language plpgsql as $$
begin
  new.updated_at = now();
  return new;
end;
$$;

drop trigger if exists simulations_touch_updated_at on public.simulations;
create trigger simulations_touch_updated_at
  before update on public.simulations
  for each row execute function public.touch_updated_at();

-- ---------------------------------------------------------------------------
-- Row-Level Security.
--
-- Threat model: frontend uses the anon key and the user's JWT. The service
-- role key (used only by integration-service) bypasses RLS entirely.
--
-- Tables holding secrets (oauth_tokens, openviking_keys) get RLS enabled
-- with NO policies → authenticated clients get zero access, service role
-- still works.
--
-- User-readable history tables (simulations, ingestion_jobs) get a policy
-- that lets each user see only their own rows.
-- ---------------------------------------------------------------------------
alter table public.oauth_tokens     enable row level security;
alter table public.openviking_keys  enable row level security;
alter table public.simulations      enable row level security;
alter table public.ingestion_jobs   enable row level security;

create policy "users read own simulations"
  on public.simulations
  for select
  using (auth.uid() = user_id);

create policy "users read own ingestion jobs"
  on public.ingestion_jobs
  for select
  using (auth.uid() = user_id);

-- Writes to all four tables go through integration-service (service role),
-- so we deliberately do NOT create insert/update/delete policies for the
-- authenticated role. If we later expose direct writes (e.g. delete a
-- simulation from the UI), add a narrow policy then.
