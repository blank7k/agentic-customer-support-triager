-- Only trusted app_metadata grants manager privileges. Existing profiles are historical.
create or replace function public.handle_new_user() returns trigger language plpgsql security definer set search_path = '' as $$
begin
  insert into public.profiles(id,email,role)
  values(new.id,new.email,case when new.raw_app_meta_data->>'role'='manager' then 'manager' else 'customer' end);
  return new;
end $$;
revoke execute on function public.handle_new_user() from public,anon,authenticated;
alter table public.approvals add column if not exists snapshot jsonb;
create unique index if not exists one_pending_per_thread on public.approvals(conversation_id) where status='pending';
create index if not exists conversation_history on public.conversations(user_id,created_at desc);
create index if not exists chat_history on public.messages(conversation_id,created_at);
create index if not exists ticket_history on public.tickets(conversation_id);
create index if not exists approval_history on public.approvals(conversation_id);
create index if not exists approval_managers on public.approvals(manager_id);
drop policy if exists "Managers can manage all approvals" on public.approvals;
drop policy if exists "Only managers can decide approvals" on public.approvals;
drop policy if exists "Only managers can view approvals" on public.approvals;
drop policy if exists "Managers can view all conversations" on public.conversations;
drop policy if exists "Users can view and manage their own conversations" on public.conversations;
drop policy if exists "Managers can read all messages" on public.messages;
drop policy if exists "Users can insert messages into their own conversations" on public.messages;
drop policy if exists "Users can view messages in their conversations" on public.messages;
drop policy if exists "Managers can read all profiles" on public.profiles;
drop policy if exists "Users can read their own profiles" on public.profiles;
drop policy if exists "Managers can manage all tickets" on public.tickets;
drop policy if exists "Users can insert their own tickets" on public.tickets;
drop policy if exists "Users can view their own tickets" on public.tickets;
revoke all on public.approvals, public.messages, public.profiles, public.tickets, public.conversations from anon, authenticated;
grant select on public.approvals, public.messages, public.profiles, public.tickets, public.conversations to authenticated;
grant insert(user_id,status) on public.conversations to authenticated;
grant insert(conversation_id,sender,content) on public.messages to authenticated;
grant insert(conversation_id,category,subject,status) on public.tickets to authenticated;
-- Block previously shared guest identity without deleting its history.
do $$
declare guest uuid; t text;
begin
  select id into guest from auth.users where email='customer_guest@triager.io';
  if guest is not null then
    foreach t in array array['profiles','approvals','messages','conversations','tickets'] loop
      execute format('create policy block_shared_guest on public.%I as restrictive for all to authenticated using ((select auth.uid()) <> %L::uuid)', t,guest);
    end loop;
  end if;
end $$;
create policy scoped_read on public.profiles for select to authenticated using (((select auth.jwt())->'app_metadata'->>'role' = 'manager') or id = (select auth.uid()));
create policy scoped_read on public.approvals for select to authenticated using (((select auth.jwt())->'app_metadata'->>'role' = 'manager') or false);
create policy scoped_read on public.conversations for select to authenticated using (((select auth.jwt())->'app_metadata'->>'role' = 'manager') or user_id = (select auth.uid()));
create policy scoped_read on public.messages for select to authenticated using (((select auth.jwt())->'app_metadata'->>'role' = 'manager') or conversation_id in (select id from public.conversations where user_id = (select auth.uid())));
create policy scoped_read on public.tickets for select to authenticated using (((select auth.jwt())->'app_metadata'->>'role' = 'manager') or conversation_id in (select id from public.conversations where user_id = (select auth.uid())));
create policy open_chat on public.conversations for insert to authenticated with check (user_id = (select auth.uid()) and status='active');
create policy customer_message on public.messages for insert to authenticated with check (sender='customer' and conversation_id in (select id from public.conversations where user_id = (select auth.uid()) and status <> 'pending_approval'));
create policy open_ticket on public.tickets for insert to authenticated with check (conversation_id in (select id from public.conversations where user_id = (select auth.uid())) and status='open');
-- Each transition and its writes commit together. Service role only.
create function public.queue_review(p_thread uuid,p_reason text,p_snapshot jsonb) returns void
language plpgsql security invoker set search_path='' as $$
begin
  update public.conversations set status='pending_approval' where id=p_thread and status<>'pending_approval';
  if not found then raise exception 'Conversation unavailable'; end if;
  insert into public.approvals(conversation_id,reason,snapshot) values(p_thread,p_reason,p_snapshot);
end $$;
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
revoke all on function public.queue_review(uuid,text,jsonb),public.finish_review(uuid,uuid,text,text) from public,anon,authenticated;
grant execute on function public.queue_review(uuid,text,jsonb),public.finish_review(uuid,uuid,text,text) to service_role;
