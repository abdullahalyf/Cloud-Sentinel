-- Resolve pgvector whether it was installed in extensions (Supabase) or public
-- (a local PostgreSQL test instance), then pin each invoker function's path.
set local search_path = pg_catalog, extensions, public;
alter function public.search_memory_docs(vector,text[],integer,text,text[],text,text)
    set search_path = pg_catalog, extensions, public;
alter function public.search_memory_docs_hybrid(vector,text[],integer,text,text[],text,text)
    set search_path = pg_catalog, extensions, public;
alter function public.replace_memory_chunks(text,jsonb)
    set search_path = pg_catalog, extensions, public;
