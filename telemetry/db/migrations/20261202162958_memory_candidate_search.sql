set local search_path = pg_catalog, extensions, public;

create or replace function public.search_memory_docs_hybrid(
    q_vec vector, q_terms text[], q_k integer, q_pattern text, q_exclude text[],
    q_provider text, q_model text
) returns table (
    doc_id text, kind text, agent_id text, pattern text, text text,
    fix text, outcome text, created_at text, vector_score double precision,
    keyword_score double precision, score double precision
) language plpgsql stable security invoker
set search_path = pg_catalog, extensions, public as $$
declare
    dims integer := vector_dims(q_vec);
    query_norm double precision := vector_norm(q_vec);
    term_query tsquery;
    distance_bound double precision := 'Infinity';
begin
    if coalesce(q_k, 0) <= 0 or coalesce(cardinality(q_terms), 0) = 0 then return; end if;
    q_exclude := coalesce(q_exclude, '{}'::text[]);
    if exists (select 1 from public.memory_docs d where d.embed_provider=q_provider
        and d.embed_model=q_model and (q_pattern is null or d.pattern=q_pattern)
        and not (d.doc_id = any(q_exclude)) and d.dim <> dims) then
        raise exception 'Embedding dimension mismatch';
    end if;
    select string_agg(query::text, ' | ')::tsquery into term_query
    from (select plainto_tsquery('simple', term) as query from unnest(q_terms) term) terms
    where query::text <> '';
    if term_query is null then return; end if;

    -- Any 50 eligible neighbours give an upper bound on the exact 50th distance.
    -- A filtered HNSW scan can miss neighbours. Recheck all eligible distances
    -- inside that bound (including ties) before assigning deterministic ranks.
    if dims in (384, 768) and query_norm > 0 then
        execute format($plan$
            select case when count(*)=50 then max(distance) else 'Infinity'::float8 end
            from (select d.embedding::vector(%1$s) <=> $1 as distance
                  from public.memory_docs d where d.dim=%1$s and d.embed_provider=$2
                  and d.embed_model=$3 and ($4 is null or d.pattern=$4)
                  and not (d.doc_id=any($5)) order by distance limit 50) sample
        $plan$, dims) into distance_bound using q_vec, q_provider, q_model, q_pattern, q_exclude;
    end if;

    return query
    with eligible as not materialized (
        select d.* from public.memory_docs d where d.embed_provider=q_provider
            and d.embed_model=q_model and (q_pattern is null or d.pattern=q_pattern)
            and not (d.doc_id=any(q_exclude)) and d.dim=dims
    ), nearest as (
        select e.doc_id, e.embedding <=> q_vec as distance from eligible e
        where query_norm > 0 and (e.embedding <=> q_vec) < 1
          and (1.0 - (e.embedding <=> q_vec)) >= (1.0 - distance_bound)
        order by greatest(-1.0, least(1.0, 1.0 - (e.embedding <=> q_vec))) desc,
                 e.doc_id collate "C" limit 50
    ), words as (
        select e.doc_id, ts_rank_cd(e.keywords, term_query)::float8 as relevance
        from eligible e where e.keywords @@ term_query and ts_rank_cd(e.keywords, term_query)>0
        order by relevance desc, e.doc_id collate "C" limit 50
    ), vectors as (
        select n.doc_id, row_number() over (
            order by greatest(-1.0, least(1.0, 1.0-n.distance)) desc, n.doc_id collate "C") as rank
        from nearest n
    ), keywords as (
        select w.doc_id, row_number() over (order by w.relevance desc, w.doc_id collate "C") as rank
        from words w
    ), fused as (
        select coalesce(v.doc_id,k.doc_id) as id,
               coalesce(61.0/(2.0*(60+v.rank)),0.0) + coalesce(61.0/(2.0*(60+k.rank)),0.0) as rrf
        from vectors v full join keywords k on v.doc_id=k.doc_id
    )
    select d.doc_id,d.kind,d.agent_id,d.pattern,d.text,d.fix,d.outcome,d.created_at,
           case when vector_norm(d.embedding)=0 or query_norm=0 then 0.0::float8
                else greatest(-1.0,least(1.0,1.0-(d.embedding <=> q_vec))) end,
           coalesce(ts_rank_cd(d.keywords,term_query)/(select max(w.relevance) from words w),0)::float8,
           f.rrf::float8
    from fused f join public.memory_docs d on d.doc_id=f.id
    order by f.rrf desc, d.doc_id collate "C" limit q_k;
end;
$$;

-- Older clients keep their original binary keyword score and result shape.
create or replace function public.search_memory_docs(
    q_vec vector, q_terms text[], q_k integer, q_pattern text, q_exclude text[],
    q_provider text, q_model text
) returns table (
    doc_id text, kind text, agent_id text, pattern text, text text,
    fix text, outcome text, created_at text, vector_score double precision,
    keyword_score double precision
) language plpgsql stable security invoker set search_path = pg_catalog, extensions, public as $$
declare
    term_query tsquery;
begin
    q_exclude := coalesce(q_exclude, '{}'::text[]);
    if exists (select 1 from public.memory_docs d where d.embed_provider=q_provider
        and d.embed_model=q_model and (q_pattern is null or d.pattern=q_pattern)
        and not (d.doc_id = any(q_exclude)) and d.dim <> vector_dims(q_vec)) then
        raise exception 'Embedding dimension mismatch';
    end if;
    select string_agg(term_ts::text, ' | ')::tsquery
        into term_query from (select plainto_tsquery('simple', term) as term_ts from unnest(q_terms) term) terms
        where term_ts::text <> '';
    return query
        select d.doc_id,d.kind,d.agent_id,d.pattern,d.text,d.fix,d.outcome,d.created_at,
            s.sim, s.hit
        from public.memory_docs d
        cross join lateral (select
            case when vector_norm(d.embedding) = 0 or vector_norm(q_vec) = 0 then 0.0
                 else greatest(-1.0, least(1.0, 1.0 - (d.embedding <=> q_vec))) end as sim,
            (d.keywords @@ term_query)::integer::double precision as hit) s
        where d.embed_provider=q_provider and d.embed_model=q_model
            and (q_pattern is null or d.pattern=q_pattern) and not (d.doc_id = any(q_exclude))
        order by (greatest(0.0,s.sim) + s.hit) desc, d.doc_id collate "C"
        limit greatest(0,q_k);
end;
$$;
