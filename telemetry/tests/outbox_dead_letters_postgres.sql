-- Run after the dead-letter migration. Only synthetic rows in this transaction are used.
begin;
do $$
begin
    if has_table_privilege('anon','public.memory_event_dead_letters','SELECT')
       or has_table_privilege('authenticated','public.memory_event_dead_letters','SELECT') then
        raise exception 'dead letters must be private';
    end if;
end $$;
set local role service_role;
do $$
declare
    tag text := 'audit-outbox:' || gen_random_uuid();
    first_id bigint;
    next_id bigint;
    claimed jsonb;
    n integer;
begin
    insert into public.memory_event_outbox(doc_id,payload) values(tag,'{"event":"verdict","marker":"poison"}') returning id into first_id;
    insert into public.memory_event_outbox(doc_id,payload) values(tag,'{"event":"verdict"}') returning id into next_id;
    for n in 1..8 loop
        claimed := public.fj3_claim_memory_event(n::text,array[tag]);
        if (claimed->>'id')::bigint is distinct from first_id or (claimed->>'attempts')::int <> n-1 then
            raise exception 'unexpected claim on attempt %',n;
        end if;
        if public.fj3_finish_memory_event(first_id,'stale-token',true) then raise exception 'stale lease'; end if;
        if n=3 then
            update public.memory_event_outbox set lease_until=0 where id=first_id;
        else
            if not public.fj3_finish_memory_event(first_id,n::text,true) then raise exception 'missing ack'; end if;
            update public.memory_event_outbox set next_attempt=0 where id=first_id;
        end if;
    end loop;
    if not exists(select 1 from public.memory_event_dead_letters where id=first_id
                  and attempts=8 and payload->>'marker'='poison') then raise exception 'missing dead letter'; end if;
    claimed := public.fj3_claim_memory_event('next',array[tag]);
    if (claimed->>'id')::bigint is distinct from next_id then raise exception 'blocked successor'; end if;
end $$;
rollback;
