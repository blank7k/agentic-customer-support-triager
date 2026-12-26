-- Optional store memory. Apply once before setting SUPPORT_CONTEXT=postgres.
-- Default is off. Set SUPPORT_CONTEXT=memory and restart to disable.
-- No backfill. Old messages and final manager decisions reset chat context.
alter table public.messages add column if not exists support_context jsonb;
create index if not exists messages_agent_context_lookup
  on public.messages (conversation_id, created_at desc) where sender='agent';
