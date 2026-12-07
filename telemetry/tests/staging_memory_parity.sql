-- Run against an isolated staging project after migrations 0004 and 0005.
-- Every fixture row is rolled back; no existing row is modified.
begin;
set local search_path = public, extensions;
insert into public.memory_docs
    (doc_id, kind, agent_id, pattern, text, fix, outcome, created_at,
     embed_provider, embed_model, dim, embedding)
values
    ('staging-parity:weak:dc468', 'incident', 'test', 'parity', 'retry weak',
     null, null, '2026-01-01', 'staging-parity-dc468', 'fixed-v1', 2, '[0.1,0.9949874]'),
    ('staging-parity:strong:dc468', 'incident', 'test', 'parity', 'separate relevant',
     null, null, '2026-01-01', 'staging-parity-dc468', 'fixed-v1', 2, '[0.8,0.6]');

-- Verify the same role the server-side client uses, including RLS bypass and
-- function/table privileges. Filter the complete RPC result as the adapter does.
set local role service_role;
do $$
declare
    first_id text;
    accepted_id text;
    accepted_score double precision;
    accepted_vector double precision;
    result_count integer;
begin
    select doc_id into first_id from public.search_memory_docs_hybrid(
        '[1,0]'::vector, array['retry'], 100, 'parity', array[]::text[],
        'staging-parity-dc468', 'fixed-v1') limit 1;
    if first_id is distinct from 'staging-parity:weak:dc468' then
        raise exception 'unexpected fused ranking: %', first_id;
    end if;
    select doc_id, score, vector_score into accepted_id, accepted_score, accepted_vector
      from public.search_memory_docs_hybrid(
        '[1,0]'::vector, array['retry'], 100, 'parity', array[]::text[],
        'staging-parity-dc468', 'fixed-v1')
      where score >= 0.15 and vector_score >= 0.15 limit 1;
    if accepted_id is distinct from 'staging-parity:strong:dc468'
       or abs(accepted_score - 0.5) > 0.00001
       or abs(accepted_vector - 0.8) > 0.00001 then
        raise exception 'unexpected threshold result: %, %, %', accepted_id, accepted_score, accepted_vector;
    end if;
    select count(*) into result_count from public.search_memory_docs_hybrid(
        '[1,0]'::vector, array['retry'], 100, 'different-pattern', array[]::text[],
        'staging-parity-dc468', 'fixed-v1');
    if result_count <> 0 then raise exception 'pattern filter failed'; end if;
    select count(*) into result_count from public.search_memory_docs_hybrid(
        '[1,0]'::vector, array['retry'], 100, 'parity',
        array['staging-parity:weak:dc468','staging-parity:strong:dc468'],
        'staging-parity-dc468', 'fixed-v1');
    if result_count <> 0 then raise exception 'exclusion filter failed'; end if;
end;
$$;
rollback;
