create table if not exists public.audit_trail (
    entry_id uuid primary key,
    session_id uuid,
    turn_id integer,
    source_component text not null,
    entry_type text not null,
    summary text not null,
    full_payload jsonb not null,
    timestamp timestamptz not null,
    created_at timestamptz default now()
);

create index if not exists audit_trail_session_turn_idx
    on public.audit_trail (session_id, turn_id);
