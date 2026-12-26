-- Only this boolean check reads auth.users. Review writes retain caller permissions.
create schema if not exists triager_private;
revoke all on schema triager_private from public, anon, authenticated;
grant usage on schema triager_private to service_role;
create or replace function triager_private.verified_manager(candidate uuid)
returns boolean language sql stable security definer set search_path = '' as $$
  select exists (
    select 1 from auth.users as u
    where u.id = candidate and u.raw_app_meta_data->>'role' = 'manager'
      and u.email_confirmed_at is not null and u.deleted_at is null
      and (u.banned_until is null or u.banned_until <= now())
  )
$$;
revoke all on function triager_private.verified_manager(uuid) from public, anon, authenticated;
grant execute on function triager_private.verified_manager(uuid) to service_role;
create or replace function public.finish_review(p_approval uuid,p_manager uuid,p_decision text,p_reply text) returns void
language plpgsql security invoker set search_path='' as $$
declare thread uuid;
begin
  if p_decision is null or p_decision not in ('approved','rejected') or nullif(trim(p_reply),'') is null then raise exception 'Invalid decision'; end if;
  if not triager_private.verified_manager(p_manager) then raise exception 'Manager required'; end if;
  update public.approvals set status=p_decision,manager_id=p_manager,decided_at=now()
    where id=p_approval and status='pending' returning conversation_id into thread;
  if not found then raise exception 'Decision already recorded'; end if;
  insert into public.messages(conversation_id,sender,content) values(thread,'agent',p_reply);
  update public.conversations set status='completed' where id=thread;
end $$;
revoke all on function public.finish_review(uuid,uuid,text,text) from public, anon, authenticated;
grant execute on function public.finish_review(uuid,uuid,text,text) to service_role;
