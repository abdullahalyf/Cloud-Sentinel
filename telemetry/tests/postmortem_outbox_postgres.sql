-- Run after the migration on a disposable or designated staging database.
-- All synthetic fixtures roll back.
begin;
set local role service_role;
do $test$
declare
    incident bigint;
    job jsonb;
    doc jsonb;
    v_report jsonb;
    failed boolean := false;
begin
    insert into public.alerts(agent_id,severity,rule,message)
    values ('fj3-postmortem-fixture','warn','test','synthetic') returning id into incident;
    perform public.fj3_request_postmortem(incident);
    job := public.fj3_claim_memory_event('postmortem-test-token', array['postmortem:'||incident]);
    if job->'payload'->>'event' <> 'postmortem.requested' then
        raise exception 'postmortem intent was not durably recorded';
    end if;
    v_report := jsonb_build_object('incident_id',incident,'agent_id','fj3-postmortem-fixture');
    doc := jsonb_build_object('doc_id','postmortem:'||incident,'kind','postmortem',
      'text','synthetic report','created_at','2026-01-01T00:00:00Z');
    begin
        perform public.fj3_complete_postmortem_request((job->>'id')::bigint,'incorrect',v_report,doc);
    exception when others then
        if sqlerrm='Postmortem request lease expired' then failed := true; else raise; end if;
    end;
    if not failed or exists (select 1 from public.postmortem_reports where incident_id=incident) then
        raise exception 'invalid lease persisted report';
    end if;
    perform public.fj3_complete_postmortem_request((job->>'id')::bigint,'postmortem-test-token',v_report,doc);
    if not exists (select 1 from public.postmortem_reports where incident_id=incident and report=v_report)
       or not exists (select 1 from public.memory_event_outbox where id=(job->>'id')::bigint
                      and payload->>'event'='postmortem' and lease_token is null) then
        raise exception 'report and event transition did not commit';
    end if;
    if has_function_privilege('anon','public.fj3_request_postmortem(bigint)','execute') or
       has_table_privilege('authenticated','public.postmortem_reports','select') then
        raise exception 'postmortem storage is accessible to an untrusted role';
    end if;
end;
$test$;
rollback;
