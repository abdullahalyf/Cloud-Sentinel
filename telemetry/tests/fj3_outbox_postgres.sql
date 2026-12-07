-- Run on a disposable database after the FJ-3 migration. All synthetic rows roll back.
begin;
do $test$
begin
    if has_table_privilege('anon','public.memory_event_outbox','SELECT')
       or has_table_privilege('authenticated','public.memory_event_outbox','INSERT')
       or has_sequence_privilege('anon','public.memory_event_outbox_id_seq','USAGE')
       or has_sequence_privilege('authenticated','public.memory_event_outbox_id_seq','USAGE')
       or has_function_privilege('anon','public.fj3_insert_verdict(jsonb,text)','EXECUTE') then
        raise exception 'outbox is accessible to an untrusted role';
    end if;
    if not has_sequence_privilege('service_role','public.memory_event_outbox_id_seq','USAGE') then
        raise exception 'service role cannot write to outbox';
    end if;
end;
$test$;
create function pg_temp.reject_synthetic_event() returns trigger language plpgsql as $fn$
begin
    if new.payload->'doc'->>'agent_id' = 'fj3-rollback' or new.doc_id = 'verdict:9876543' then
        raise exception 'synthetic outbox failure';
    end if;
    return new;
end;
$fn$;
create trigger fj3_reject_synthetic before insert on public.memory_event_outbox
    for each row execute function pg_temp.reject_synthetic_event();
set local role service_role;
do $test$
declare v_job jsonb;
begin
    insert into public.memory_event_outbox(doc_id,payload)
        values ('fj3-unrelated', '{"event":"verdict"}'), ('fj3-target', '{"event":"verdict"}');
    v_job := public.fj3_claim_memory_event('scoped-token', array['fj3-target']);
    if v_job->'payload'->>'event' <> 'verdict'
       or not exists (select 1 from public.memory_event_outbox
                      where id=(v_job->>'id')::bigint and doc_id='fj3-target') then
        raise exception 'scoped claim selected the wrong document';
    end if;
    if not public.fj3_finish_memory_event((v_job->>'id')::bigint,'scoped-token',false) then
        raise exception 'scoped acknowledgement failed';
    end if;
    if not exists (select 1 from public.memory_event_outbox where doc_id='fj3-unrelated') then
        raise exception 'unrelated event was touched';
    end if;
    delete from public.memory_event_outbox where doc_id='fj3-unrelated';
end;
$test$;
do $test$
declare
    v_id bigint;
    v_job jsonb;
    v_doc jsonb;
    v_memory jsonb;
    v_failed boolean := false;
begin
    v_id := public.fj3_insert_verdict(
        '{"agent_id":"fj3-synthetic","source":"fallback","action":"PAUSE","confidence":0.9,
          "pattern":"token_spike","reason":"synthetic","suggested_fix":"limit","latency_ms":0,
          "created_at":"2026-01-01T00:00:00Z"}'::jsonb, 'synthetic symptoms');
    if not exists (select 1 from public.verdicts where id=v_id) or
       not exists (select 1 from public.memory_event_outbox where doc_id='verdict:'||v_id) then
        raise exception 'source verdict and outbox event must both exist';
    end if;

    v_job := public.fj3_claim_memory_event('verdict-lease');
    v_doc := jsonb_build_object('doc_id','verdict:'||v_id,'kind','verdict','agent_id','fj3-synthetic',
        'pattern','token_spike','text','synthetic symptoms','created_at','2026-01-01',
        'embed_provider','fixture','embed_model','fixture','dim',2,'embedding',jsonb_build_array(1,0));
    if public.fj3_commit_memory_document((v_job->>'id')::bigint,'wrong-token',v_doc) then
        raise exception 'wrong lease was accepted';
    end if;
    if not public.fj3_commit_memory_document((v_job->>'id')::bigint,'verdict-lease',v_doc) then
        raise exception 'valid verdict lease was rejected';
    end if;

    v_memory := public.fj3_write_memory('fj3-synthetic','{"retries":1}','human','synthetic',null);
    begin
        perform public.fj3_write_heal('fj3-synthetic','{"retries":3}','human',v_id,
                                      '{"memory":[]}','synthetic',0);
    exception when others then
        if sqlerrm = 'MEMORY_CONFLICT' then v_failed := true; else raise; end if;
    end;
    if not v_failed or exists (select 1 from public.memory_event_outbox where doc_id='verdict:'||v_id) then
        raise exception 'stale heal did not roll back';
    end if;
    v_memory := public.fj3_write_heal('fj3-synthetic','{"retries":3}','human',v_id,
                                      '{"memory":[]}','synthetic',1);
    if (v_memory->>'version')::integer <> 2 then raise exception 'incorrect memory version'; end if;
    v_job := public.fj3_claim_memory_event('heal-lease');
    v_doc := v_doc || jsonb_build_object('text','healed','fix','bounded','outcome','healed');
    if not public.fj3_commit_memory_document((v_job->>'id')::bigint,'heal-lease',v_doc) then
        raise exception 'valid heal lease was rejected';
    end if;
    if (select outcome from public.memory_docs where doc_id='verdict:'||v_id) <> 'healed' then
        raise exception 'healed document missing';
    end if;
end;
$test$;
do $test$
declare v_failed boolean := false;
begin
    begin
        perform public.fj3_insert_verdict(
            '{"agent_id":"fj3-rollback","source":"fallback","action":"PAUSE","confidence":0.9,
              "pattern":"token_spike","reason":"synthetic","suggested_fix":"","latency_ms":0,
              "created_at":"2026-01-01T00:00:00Z"}'::jsonb, 'synthetic');
    exception when others then
        if sqlerrm = 'synthetic outbox failure' then v_failed := true; else raise; end if;
    end;
    if not v_failed or exists (select 1 from public.verdicts where agent_id='fj3-rollback') then
        raise exception 'failed event did not roll back verdict';
    end if;
    v_failed := false;
    begin
        perform public.fj3_write_heal('fj3-rollback','{"retries":3}','human',9876543,
                                      '{"memory":[]}','synthetic',null);
    exception when others then
        if sqlerrm = 'synthetic outbox failure' then v_failed := true; else raise; end if;
    end;
    if not v_failed or exists (select 1 from public.agent_memory where agent_id='fj3-rollback') then
        raise exception 'failed event did not roll back heal';
    end if;
end;
$test$;
do $test$
declare v_proposal bigint; v_failed boolean := false; v_patch text := '{"memory":[{"op":"set","key":"retries","value":3}]}';
begin
    insert into public.heal_proposals(agent_id,kind,patch,status,verdict_id,base_version)
        values ('fj3-proposal-rollback','memory_patch',v_patch,'pending',9876543,0) returning id into v_proposal;
    begin
        perform public.fj3_apply_heal_proposal(v_proposal,'fj3-proposal-rollback','{"retries":3}',
                    'human',9876543,v_patch,'approved',0,'2026-01-01T00:00:00Z');
    exception when others then
        if sqlerrm = 'synthetic outbox failure' then v_failed := true; else raise; end if;
    end;
    if not v_failed or (select status from public.heal_proposals where id=v_proposal)<>'pending'
       or exists (select 1 from public.agent_memory where agent_id='fj3-proposal-rollback') then
        raise exception 'proposal, memory and event did not roll back together';
    end if;
    insert into public.heal_proposals(agent_id,kind,patch,status,verdict_id,base_version)
        values ('fj3-proposal-success','memory_patch',v_patch,'pending',12345678,0) returning id into v_proposal;
    if not public.fj3_apply_heal_proposal(v_proposal,'fj3-proposal-success','{"retries":3}',
                  'human',12345678,v_patch,'approved',0,'2026-01-01T00:00:00Z') then
        raise exception 'proposal transaction was not confirmed';
    end if;
    if (select status from public.heal_proposals where id=v_proposal)<>'applied'
       or not exists (select 1 from public.agent_memory where agent_id='fj3-proposal-success')
       or not exists (select 1 from public.memory_event_outbox where doc_id='verdict:12345678') then
        raise exception 'proposal, memory and event not committed together';
    end if;
end;
$test$;
rollback;
