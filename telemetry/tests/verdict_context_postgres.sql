-- Run against a disposable database after the migrations; fixtures roll back.
begin;
set local role service_role;
do $test$
declare
    base jsonb := '{"agent_id":"c3-fixture","source":"fallback","action":"PAUSE","confidence":0.9,
      "pattern":"token_spike","reason":"synthetic","suggested_fix":"limit","latency_ms":0,
      "created_at":"2026-01-01T00:00:00Z"}'::jsonb;
    incidents jsonb := '[{"doc_id":"example","score":0.9,"fix":"limit"}]'::jsonb;
    v_id bigint;
begin
    v_id := public.fj3_insert_verdict(base || jsonb_build_object('provider','ollama','similar_incidents',incidents::text), 'symptoms');
    if not exists (select 1 from public.verdicts where id=v_id and provider='ollama'
                   and similar_incidents::jsonb=incidents) or
       not exists (select 1 from public.memory_event_outbox where doc_id='verdict:'||v_id) then
        raise exception 'verdict metadata or transactional outbox missing';
    end if;
    v_id := public.fj3_insert_verdict(base || '{"action":"KILL"}'::jsonb, 'symptoms');
    if not exists (select 1 from public.verdicts where id=v_id and provider='' and similar_incidents='[]') then
        raise exception 'missing optional values did not use compatible defaults';
    end if;
    if has_function_privilege('anon','public.fj3_insert_verdict(jsonb,text)','execute')
       or has_function_privilege('authenticated','public.fj3_insert_verdict(jsonb,text)','execute') then
        raise exception 'untrusted role may execute verdict RPC';
    end if;
end;
$test$;
rollback;
