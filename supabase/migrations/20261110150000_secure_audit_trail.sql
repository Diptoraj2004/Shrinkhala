alter table public.audit_trail enable row level security;

create or replace function public.audit_trail_append_only()
returns trigger
language plpgsql
as $$
begin
    raise exception 'audit_trail is append-only';
end;
$$;

drop trigger if exists audit_trail_no_update_delete on public.audit_trail;
create trigger audit_trail_no_update_delete
    before update or delete on public.audit_trail
    for each row execute function public.audit_trail_append_only();
