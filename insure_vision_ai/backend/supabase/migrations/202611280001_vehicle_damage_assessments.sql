create table if not exists public.vehicle_damage_assessments (
    id uuid primary key default gen_random_uuid(),
    user_id text not null references public.users(id) on delete cascade,
    incident_id text references public.incidents(id) on delete set null,
    image_path text not null,
    image_mime_type text not null,
    assessment_json jsonb not null
        check (jsonb_typeof(assessment_json) = 'object'),
    created_at timestamptz not null default now()
);

create index if not exists vehicle_damage_assessments_user_created_idx
    on public.vehicle_damage_assessments (user_id, created_at desc);

alter table public.vehicle_damage_assessments enable row level security;

insert into storage.buckets (id, name, public, allowed_mime_types)
values (
    'vehicle-damage-images',
    'vehicle-damage-images',
    false,
    array['image/jpeg', 'image/png', 'image/webp']
)
on conflict (id) do update
set public = false,
    allowed_mime_types = excluded.allowed_mime_types;
