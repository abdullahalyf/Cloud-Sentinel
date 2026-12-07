-- Failed events leave the active queue atomically and retain their original ID and payload.
create table if not exists public.memory_event_dead_letters (
    id bigint primary key,
    doc_id text not null,
    payload jsonb not null,
    attempts integer not null,
    failed_at timestamptz not null default clock_timestamp()
);
alter table public.memory_event_dead_letters enable row level security;
revoke all on public.memory_event_dead_letters from public, anon, authenticated;
grant select, insert, delete on public.memory_event_dead_letters to service_role;

create or replace function public.fj3_dead_letter_exhausted()
returns trigger language plpgsql security invoker set search_path = '' as $$
begin
    insert into public.memory_event_dead_letters (id,doc_id,payload,attempts)
        values (new.id,new.doc_id,new.payload,new.attempts);
    delete from public.memory_event_outbox where id=new.id;
    return null;
end;
$$;
revoke all on function public.fj3_dead_letter_exhausted() from public, anon, authenticated;
grant execute on function public.fj3_dead_letter_exhausted() to service_role;

-- Both a fenced retry acknowledgement and an expired-lease recovery update attempts.
drop trigger if exists fj3_exhausted on public.memory_event_outbox;
create trigger fj3_exhausted after update of attempts on public.memory_event_outbox
    for each row when (new.attempts >= 8) execute function public.fj3_dead_letter_exhausted();

create or replace function public.fj3_claim_memory_event(p_token text, p_doc_ids text[] default null)
returns jsonb language plpgsql security invoker set search_path = '' as $$
declare
    v_row public.memory_event_outbox%rowtype;
    v_now double precision := extract(epoch from clock_timestamp());
begin
    select e.* into v_row from public.memory_event_outbox e
    where e.next_attempt <= v_now and e.lease_until <= v_now
      and (p_doc_ids is null or e.doc_id = any(p_doc_ids))
      and not exists (select 1 from public.memory_event_outbox active
          where active.doc_id=e.doc_id and active.id<>e.id and active.lease_until>v_now)
      and not exists (select 1 from public.memory_event_outbox earlier
          where earlier.doc_id=e.doc_id and earlier.id<e.id
          and not (e.payload->>'event'='verdict' and earlier.payload->>'event'='heal.applied'))
    order by e.id for update skip locked limit 1;
    if not found then return null; end if;
    if not pg_catalog.pg_try_advisory_xact_lock(pg_catalog.hashtextextended('fj3:' || v_row.doc_id, 0)) then
        return null;
    end if;
    -- This is a new READ COMMITTED statement snapshot taken after the per-doc
    -- lock. A competing claim may have committed since the candidate SELECT.
    v_now := extract(epoch from clock_timestamp());
    if exists (select 1 from public.memory_event_outbox active
               where active.doc_id=v_row.doc_id and active.id<>v_row.id and active.lease_until>v_now)
       or exists (select 1 from public.memory_event_outbox earlier
                  where earlier.doc_id=v_row.doc_id and earlier.id<v_row.id
                  and not (v_row.payload->>'event'='verdict' and earlier.payload->>'event'='heal.applied')) then
        return null;
    end if;
    -- An expired lease used an attempt even if its worker died before acknowledgement.
    if v_row.lease_token is not null then
        v_row.attempts := v_row.attempts + 1;
    end if;
    update public.memory_event_outbox set attempts=v_row.attempts,
        lease_until=v_now+300, lease_token=p_token where id=v_row.id;
    -- The terminal-attempt trigger moved the row within this transaction.
    if not exists (select 1 from public.memory_event_outbox where id=v_row.id) then
        return null;
    end if;
    return jsonb_build_object('id',v_row.id,'payload',v_row.payload,'attempts',v_row.attempts);
end;
$$;
