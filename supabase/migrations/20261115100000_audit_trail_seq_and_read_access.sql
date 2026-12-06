-- Arrival order: the timeline is ordered by seq, not by timestamp (contract v2, V2-06).
alter table public.audit_trail
    add column if not exists seq bigint generated always as identity;

create index if not exists audit_trail_session_seq_idx
    on public.audit_trail (session_id, seq);

-- Frontend read access: select only. Writes keep using the backend secret key.
drop policy if exists "frontend can read audit trail" on public.audit_trail;
create policy "frontend can read audit trail"
    on public.audit_trail
    for select
    to anon
    using (true);
