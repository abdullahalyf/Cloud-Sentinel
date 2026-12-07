-- C3 verdict metadata uses the same JSON-text representation as SQLite.
alter table public.verdicts add column if not exists provider text not null default '';
alter table public.verdicts add column if not exists similar_incidents text not null default '[]';

-- Keep source verdict and indexing event in the same transaction.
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
                                suggested_fix, latency_ms, created_at, provider, similar_incidents)
    values (p_row->>'agent_id', p_row->>'source', p_row->>'action',
            (p_row->>'confidence')::real, p_row->>'pattern', p_row->>'reason',
            coalesce(p_row->>'suggested_fix', ''), (p_row->>'latency_ms')::real,
            (p_row->>'created_at')::timestamptz, coalesce(p_row->>'provider', ''),
            coalesce(p_row->>'similar_incidents', '[]'))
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
