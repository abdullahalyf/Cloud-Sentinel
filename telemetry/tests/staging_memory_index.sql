-- Independent exact ranking oracle for both partial HNSW index dimensions.
begin;
set local search_path = pg_catalog, extensions, public;
do $$
declare
    dims integer;
    tag text := 'fj-index-test-' || gen_random_uuid();
    q vector;
    actual text[];
    expected text[];
begin
    foreach dims in array array[384,768] loop
        q := (array[1::real,0::real] || array_fill(0::real,array[dims-2]))::vector;
        insert into public.memory_docs(doc_id,kind,text,created_at,embed_provider,embed_model,dim,embedding)
        select tag || ':' || dims || ':' || lpad(i::text,3,'0'), 'incident', 'synthetic',
               '2026-12-02', tag, dims::text, dims,
               (array[1::real,(i%23)::real] || array_fill(0::real,array[dims-2]))::vector
        from generate_series(1,97) i;
        select array_agg(t.doc_id order by t.sim desc,t.doc_id collate "C") into expected
        from (select d.doc_id, 1-(d.embedding <=> q) as sim from public.memory_docs d
              where d.embed_provider=tag and d.dim=dims
              order by sim desc,d.doc_id collate "C" limit 50) t;
        select array_agg(r.doc_id order by r.score desc,r.doc_id collate "C") into actual
        from public.search_memory_docs_hybrid(q,array['nomatch'],100,null,null,tag,dims::text) r;
        if actual is distinct from expected then raise exception 'exact ranking mismatch for %',dims; end if;
        if (select count(*) from public.search_memory_docs(
            q,array['!!!','synthetic'],2,null,null,tag,dims::text)) <> 2 then
            raise exception 'legacy RPC dropped a null exclusion list or empty term';
        end if;
    end loop;
end;
$$;
rollback;
