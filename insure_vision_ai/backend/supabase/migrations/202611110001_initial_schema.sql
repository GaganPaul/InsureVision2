create table if not exists public.users (
    id text primary key,
    name text not null,
    email text not null,
    phone text not null default '',
    password_hash text not null,
    vehicle_type text not null default '',
    vehicle_number text not null default '',
    created_at timestamptz not null default now()
);

create unique index if not exists users_email_lower_unique
    on public.users (lower(email));

create table if not exists public.incidents (
    id text primary key,
    user_id text not null references public.users(id) on delete cascade,
    date text not null,
    time text not null,
    location text not null,
    severity text not null,
    speed text not null,
    speed_limit text not null,
    braking text not null,
    signal text not null,
    impact text not null,
    status text not null,
    created_at timestamptz not null default now()
);

create index if not exists incidents_user_created_idx
    on public.incidents (user_id, created_at desc);

create table if not exists public.fault_analysis (
    id text primary key,
    incident_id text not null references public.incidents(id) on delete cascade,
    user_fault integer not null check (user_fault between 0 and 100),
    other_fault integer not null check (other_fault between 0 and 100),
    confidence integer not null check (confidence between 0 and 100),
    analysis_method text not null,
    created_at timestamptz not null default now()
);

create index if not exists fault_analysis_incident_idx
    on public.fault_analysis (incident_id);

create table if not exists public.factors (
    id text primary key,
    incident_id text not null references public.incidents(id) on delete cascade,
    factor text not null,
    responsible text not null,
    description text not null
);

create index if not exists factors_incident_idx on public.factors (incident_id);

create table if not exists public.insurance (
    id text primary key,
    user_id text not null references public.users(id) on delete cascade,
    provider text not null,
    policy_number text not null,
    expiry_date date not null,
    vehicle_type text not null,
    coverage_type text not null,
    updated_at timestamptz not null default now()
);

create index if not exists insurance_user_idx on public.insurance (user_id);

create table if not exists public.services (
    id text primary key,
    type text not null,
    name text not null,
    rating double precision not null check (rating >= 0 and rating <= 5),
    distance_km double precision not null check (distance_km >= 0),
    estimated_minutes integer not null check (estimated_minutes >= 0),
    phone text not null default '',
    address text not null default '',
    latitude double precision not null,
    longitude double precision not null
);

create table if not exists public.safety_tips (
    id text primary key,
    tip text not null,
    category text not null
);

create table if not exists public.contacts (
    id text primary key,
    user_id text not null references public.users(id) on delete cascade,
    name text not null,
    relationship text not null,
    phone text not null
);

create index if not exists contacts_user_idx on public.contacts (user_id);

create table if not exists public.sos_requests (
    id text primary key,
    user_id text not null references public.users(id) on delete cascade,
    incident_id text references public.incidents(id) on delete set null,
    latitude double precision,
    longitude double precision,
    location text not null,
    status text not null,
    created_at timestamptz not null default now()
);

create index if not exists sos_requests_user_created_idx
    on public.sos_requests (user_id, created_at desc);

create table if not exists public.assistance_requests (
    id text primary key,
    user_id text not null references public.users(id) on delete cascade,
    incident_id text references public.incidents(id) on delete set null,
    assistance_type text not null,
    location text not null,
    status text not null,
    created_at timestamptz not null default now()
);

create index if not exists assistance_requests_user_created_idx
    on public.assistance_requests (user_id, created_at desc);

alter table public.users enable row level security;
alter table public.incidents enable row level security;
alter table public.fault_analysis enable row level security;
alter table public.factors enable row level security;
alter table public.insurance enable row level security;
alter table public.services enable row level security;
alter table public.safety_tips enable row level security;
alter table public.contacts enable row level security;
alter table public.sos_requests enable row level security;
alter table public.assistance_requests enable row level security;
