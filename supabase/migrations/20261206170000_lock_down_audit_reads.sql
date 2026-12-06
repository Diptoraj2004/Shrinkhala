-- The previous policy allowed every anon client to read every audit row,
-- including full_payload/raw_output. UI masking is not access control.
-- Browser readers must use a session-authorized backend endpoint instead.
alter table public.audit_trail
    add column if not exists detection_status text;

update public.audit_trail
set detection_status = full_payload ->> 'detection_status'
where entry_type = 'DETECTION'
  and detection_status is null;

drop policy if exists "frontend can read audit trail" on public.audit_trail;

revoke all privileges on table public.audit_trail from anon, authenticated;
