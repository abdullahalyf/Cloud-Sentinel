-- FJ-3 transactional outbox. Only the server-side service role may access it.
create table if not exists public.memory_event_outbox (
    id bigint generated always as identity primary key,
    doc_id text not null,
    payload jsonb not null,
    attempts integer not null default 0,
    next_attempt double precision not null default 0,
    lease_until double precision not null default 0,
    lease_token text
);
alter table public.memory_event_outbox enable row level security;
revoke all on public.memory_event_outbox from public, anon, authenticated;
grant select, insert, update, delete on public.memory_event_outbox to service_role;
revoke all on sequence public.memory_event_outbox_id_seq from public, anon, authenticated;
grant usage, select on sequence public.memory_event_outbox_id_seq to service_role;
create index if not exists memory_event_outbox_doc_id on public.memory_event_outbox(doc_id, id);
create index if not exists memory_event_outbox_ready on public.memory_event_outbox(next_attempt, lease_until, id);

create or replace function public.fj3_insert_verdict(p_row jsonb, p_symptoms text)
returns bigint language plpgsql security invoker set search_path = '' as $$
declare
    v_id bigint;
    v_doc_id text;
    v_text text;
begin
    if p_row->>'action' not in ('PAUSE', 'KILL') then
        raise exception 'memory event requires PAUSE or KILL';
    end if;
    insert into public.verdicts(agent_id, source, action, confidence, pattern, reason,
                                suggested_fix, latency_ms, created_at)
    values (p_row->>'agent_id', p_row->>'source', p_row->>'action',
            (p_row->>'confidence')::real, p_row->>'pattern', p_row->>'reason',
            coalesce(p_row->>'suggested_fix', ''), (p_row->>'latency_ms')::real,
            (p_row->>'created_at')::timestamptz)
    returning id into v_id;
    v_doc_id := 'verdict:' || v_id;
    v_text := 'Symptoms: ' || coalesce(p_symptoms, '') || E'\nReason: ' || (p_row->>'reason');
    if coalesce(p_row->>'suggested_fix', '') <> '' then
        v_text := v_text || E'\nSuggested fix (not yet applied): ' || (p_row->>'suggested_fix');
    end if;
    insert into public.memory_event_outbox(doc_id, payload)
    values (v_doc_id, jsonb_build_object('event', 'verdict', 'doc', jsonb_build_object(
        'doc_id', v_doc_id, 'kind', 'verdict', 'agent_id', p_row->>'agent_id',
        'pattern', p_row->>'pattern', 'text', v_text, 'fix', null, 'outcome', null,
        'created_at', p_row->>'created_at')));
    return v_id;
end;
$$;
revoke all on function public.fj3_insert_verdict(jsonb, text) from public, anon, authenticated;
grant execute on function public.fj3_insert_verdict(jsonb, text) to service_role;

create or replace function public.fj3_write_heal(
    p_agent_id text, p_content text, p_edited_by text, p_verdict_id bigint,
    p_patch text, p_reason text, p_base_version integer
) returns jsonb language plpgsql security invoker set search_path = '' as $$
declare
    v_version integer;
    v_row public.agent_memory%rowtype;
    v_doc_id text;
begin
    if p_verdict_id is null or p_verdict_id <= 0 or p_patch is null or p_patch = '' then
        raise exception 'a verdict and applied patch are required';
    end if;
    perform pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended('cs-memory:' || p_agent_id, 0));
    if p_edited_by = 'agent' and p_base_version is not null and exists (
        select 1 from public.agent_memory where agent_id = p_agent_id
        and version > p_base_version and edited_by in ('human', 'mcp')) then
        raise exception 'MEMORY_CONFLICT';
    end if;
    select coalesce(max(version), 0) + 1 into v_version
        from public.agent_memory where agent_id = p_agent_id;
    if p_base_version is not null and v_version - 1 <> p_base_version then
        raise exception 'MEMORY_CONFLICT';
    end if;
    insert into public.agent_memory(agent_id, version, content, edited_by, reason)
        values (p_agent_id, v_version, p_content, p_edited_by, p_reason)
        returning * into v_row;
    v_doc_id := 'verdict:' || p_verdict_id;
    insert into public.memory_event_outbox(doc_id, payload)
    values (v_doc_id, jsonb_build_object('event', 'heal.applied', 'doc_id', v_doc_id, 'fix', p_patch));
    return to_jsonb(v_row);
end;
$$;
revoke all on function public.fj3_write_heal(text,text,text,bigint,text,text,integer)
    from public, anon, authenticated;
grant execute on function public.fj3_write_heal(text,text,text,bigint,text,text,integer) to service_role;

-- Plain writes use the same per-agent lock as a transactional heal, so their
-- version selection cannot race while the feature is enabled.
create or replace function public.fj3_write_memory(
    p_agent_id text, p_content text, p_edited_by text, p_reason text, p_base_version integer
) returns jsonb language plpgsql security invoker set search_path = '' as $$
declare
    v_version integer;
    v_row public.agent_memory%rowtype;
begin
    perform pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended('cs-memory:' || p_agent_id, 0));
    if p_edited_by = 'agent' and p_base_version is not null and exists (
        select 1 from public.agent_memory where agent_id = p_agent_id
        and version > p_base_version and edited_by in ('human', 'mcp')) then
        raise exception 'MEMORY_CONFLICT';
    end if;
    select coalesce(max(version), 0) + 1 into v_version
        from public.agent_memory where agent_id = p_agent_id;
    insert into public.agent_memory(agent_id, version, content, edited_by, reason)
        values (p_agent_id, v_version, p_content, p_edited_by, p_reason)
        returning * into v_row;
    return to_jsonb(v_row);
end;
$$;
revoke all on function public.fj3_write_memory(text,text,text,text,integer) from public, anon, authenticated;
grant execute on function public.fj3_write_memory(text,text,text,text,integer) to service_role;

create or replace function public.fj3_apply_heal_proposal(
    p_proposal_id bigint, p_agent_id text, p_content text, p_edited_by text,
    p_verdict_id bigint, p_patch text, p_reason text, p_base_version integer, p_decided_at text
) returns boolean language plpgsql security invoker set search_path = '' as $$
declare
    v_proposal public.heal_proposals%rowtype;
    v_version integer;
    v_doc_id text;
begin
    select * into v_proposal from public.heal_proposals where id=p_proposal_id for update;
    if not found then raise exception 'HEAL_PROPOSAL_NOT_FOUND'; end if;
    if v_proposal.status <> 'pending' or v_proposal.kind <> 'memory_patch'
       or v_proposal.agent_id <> p_agent_id or v_proposal.verdict_id <> p_verdict_id
       or v_proposal.patch::jsonb is distinct from p_patch::jsonb then
        raise exception 'HEAL_PROPOSAL_CHANGED';
    end if;
    perform pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended('cs-memory:' || p_agent_id, 0));
    select coalesce(max(version), 0) into v_version from public.agent_memory where agent_id=p_agent_id;
    if v_version <> p_base_version then raise exception 'MEMORY_CONFLICT'; end if;
    insert into public.agent_memory(agent_id,version,content,edited_by,reason)
        values(p_agent_id,v_version+1,p_content,p_edited_by,p_reason);
    v_doc_id := 'verdict:' || p_verdict_id;
    insert into public.memory_event_outbox(doc_id,payload)
        values(v_doc_id,jsonb_build_object('event','heal.applied','doc_id',v_doc_id,'fix',p_patch));
    update public.heal_proposals set status='applied', decided_by=p_edited_by,
        reason=p_reason, decided_at=p_decided_at where id=p_proposal_id;
    return true;
end;
$$;
revoke all on function public.fj3_apply_heal_proposal(bigint,text,text,text,bigint,text,text,integer,text)
    from public, anon, authenticated;
grant execute on function public.fj3_apply_heal_proposal(bigint,text,text,text,bigint,text,text,integer,text)
    to service_role;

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
    update public.memory_event_outbox set lease_until=v_now+300, lease_token=p_token where id=v_row.id;
    return jsonb_build_object('id',v_row.id,'payload',v_row.payload,'attempts',v_row.attempts);
end;
$$;
revoke all on function public.fj3_claim_memory_event(text,text[]) from public, anon, authenticated;
grant execute on function public.fj3_claim_memory_event(text,text[]) to service_role;

create or replace function public.fj3_finish_memory_event(p_id bigint, p_token text, p_retry boolean)
returns boolean language plpgsql security invoker set search_path = '' as $$
declare v_count integer;
begin
    if p_retry then
        update public.memory_event_outbox
        set next_attempt=extract(epoch from clock_timestamp()) + least(30.0, 0.25 * power(2, least(attempts, 7))),
            attempts=attempts+1, lease_until=0, lease_token=null
        where id=p_id and lease_token=p_token and lease_until>extract(epoch from clock_timestamp());
    else
        delete from public.memory_event_outbox where id=p_id and lease_token=p_token
          and lease_until>extract(epoch from clock_timestamp());
    end if;
    get diagnostics v_count = row_count;
    return v_count = 1;
end;
$$;
revoke all on function public.fj3_finish_memory_event(bigint,text,boolean) from public, anon, authenticated;
grant execute on function public.fj3_finish_memory_event(bigint,text,boolean) to service_role;

-- Check the lease while holding its row lock; the index update and acknowledgement
-- commit together, so a worker whose lease expired cannot overwrite a newer fix.
create or replace function public.fj3_commit_memory_document(p_id bigint, p_token text, p_row jsonb)
returns boolean language plpgsql security invoker set search_path = '' as $$
declare v_doc_id text;
begin
    select doc_id into v_doc_id from public.memory_event_outbox
      where id=p_id and lease_token=p_token and lease_until>extract(epoch from clock_timestamp())
      for update;
    if not found then return false; end if;
    perform pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended('fj3:' || v_doc_id, 0));
    if p_row->>'doc_id' is distinct from v_doc_id then raise exception 'document does not match event'; end if;
    insert into public.memory_docs(doc_id,kind,agent_id,pattern,text,fix,outcome,created_at,
                                   embed_provider,embed_model,dim,embedding)
    select r.doc_id,r.kind,r.agent_id,r.pattern,r.text,r.fix,r.outcome,r.created_at,
           r.embed_provider,r.embed_model,r.dim,r.embedding::extensions.vector
    from jsonb_to_record(p_row) as r(doc_id text,kind text,agent_id text,pattern text,text text,
        fix text,outcome text,created_at text,embed_provider text,embed_model text,dim integer,embedding text)
    on conflict(doc_id) do update set kind=excluded.kind,agent_id=excluded.agent_id,
        pattern=excluded.pattern,text=excluded.text,fix=excluded.fix,outcome=excluded.outcome,
        created_at=excluded.created_at,embed_provider=excluded.embed_provider,
        embed_model=excluded.embed_model,dim=excluded.dim,embedding=excluded.embedding
    where public.memory_docs.outcome is distinct from 'healed'
       or excluded.outcome is not null or excluded.kind is distinct from 'verdict';
    delete from public.memory_event_outbox where id=p_id and lease_token=p_token;
    return true;
end;
$$;
revoke all on function public.fj3_commit_memory_document(bigint,text,jsonb) from public, anon, authenticated;
grant execute on function public.fj3_commit_memory_document(bigint,text,jsonb) to service_role;

create or replace function public.fj3_commit_memory_chunks(p_id bigint, p_token text, p_rows jsonb)
returns boolean language plpgsql security invoker set search_path = '' as $$
declare v_doc_id text;
begin
    select doc_id into v_doc_id from public.memory_event_outbox
      where id=p_id and lease_token=p_token and lease_until>extract(epoch from clock_timestamp())
      for update;
    if not found then return false; end if;
    perform pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended('fj3:' || v_doc_id, 0));
    perform public.replace_memory_chunks(v_doc_id, p_rows);
    delete from public.memory_event_outbox where id=p_id and lease_token=p_token;
    return true;
end;
$$;
revoke all on function public.fj3_commit_memory_chunks(bigint,text,jsonb) from public, anon, authenticated;
grant execute on function public.fj3_commit_memory_chunks(bigint,text,jsonb) to service_role;
