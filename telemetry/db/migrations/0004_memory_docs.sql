-- Staging prerequisite: Taseen enables pgvector in the database first.
create table if not exists public.memory_docs (
    doc_id text primary key, kind text not null, agent_id text, pattern text,
    text text not null, fix text, outcome text, created_at text not null,
    embed_provider text not null, embed_model text not null,
    dim integer not null check (dim > 0), embedding vector not null,
    keywords tsvector generated always as (to_tsvector('simple', text)) stored,
    check (vector_dims(embedding) = dim)
);
alter table public.memory_docs enable row level security;
create index if not exists memory_keywords on public.memory_docs using gin (keywords);
create index if not exists memory_vectors_384 on public.memory_docs
    using hnsw ((embedding::vector(384)) vector_cosine_ops) where dim = 384;
create index if not exists memory_vectors_768 on public.memory_docs
    using hnsw ((embedding::vector(768)) vector_cosine_ops) where dim = 768;

create or replace function public.search_memory_docs(
    q_vec vector, q_terms text[], q_k integer, q_pattern text, q_exclude text[],
    q_provider text, q_model text
) returns table (
    doc_id text, kind text, agent_id text, pattern text, text text,
    fix text, outcome text, created_at text, vector_score double precision,
    keyword_score double precision
) language plpgsql stable security invoker as $$
declare
    term_query tsquery;
begin
    if exists (select 1 from public.memory_docs d where d.embed_provider=q_provider
        and d.embed_model=q_model and (q_pattern is null or d.pattern=q_pattern)
        and not (d.doc_id = any(q_exclude)) and d.dim <> vector_dims(q_vec)) then
        raise exception 'Embedding dimension mismatch';
    end if;
    select string_agg(plainto_tsquery('simple', term)::text, ' | ')::tsquery
        into term_query from unnest(q_terms) term;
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
revoke execute on function public.search_memory_docs(vector,text[],integer,text,text[],text,text)
    from public, anon, authenticated;
grant execute on function public.search_memory_docs(vector,text[],integer,text,text[],text,text)
    to service_role;
