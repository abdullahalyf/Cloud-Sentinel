-- Backend service access only. RLS protects rows even if API grants change later.
alter table public.commands enable row level security;
alter table public.agent_memory enable row level security;

revoke all on table public.commands, public.agent_memory from public, anon, authenticated;
grant select, insert, update, delete on table public.commands, public.agent_memory to service_role;

revoke all on sequence public.commands_id_seq, public.agent_memory_id_seq from public, anon, authenticated;
grant usage, select on sequence public.commands_id_seq, public.agent_memory_id_seq to service_role;
