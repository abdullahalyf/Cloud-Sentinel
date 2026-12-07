-- Match SQLite's UTC interpretation and put malformed legacy values last.
CREATE OR REPLACE FUNCTION public.memory_parse_timestamp(p_value text)
RETURNS timestamptz
LANGUAGE plpgsql STABLE SECURITY INVOKER
SET search_path = pg_catalog, public
SET timezone = 'UTC'
AS $$
BEGIN
  IF p_value IS NULL OR p_value !~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}[T ][0-9]{2}:[0-9]{2}:[0-9]{2}(\.[0-9]{1,6})?(Z|[+-][0-9]{2}:[0-9]{2})?$'
     OR substring(p_value from 12 for 2)::integer > 23
     OR substring(p_value from 15 for 2)::integer > 59
     OR substring(p_value from 18 for 2)::integer > 59
     OR (substring(p_value from '.{6}$') ~ '^[+-]' AND
         (substring(right(p_value, 5) from 1 for 2)::integer > 15 OR right(p_value, 2)::integer > 59)) THEN
    RETURN NULL;
  END IF;
  RETURN p_value::timestamptz;
EXCEPTION WHEN data_exception THEN
  RETURN NULL;
END;
$$;

CREATE OR REPLACE FUNCTION public.list_recent_memory(p_limit integer DEFAULT 20)
RETURNS TABLE(doc_id text, kind text, agent_id text, pattern text, text text,
              fix text, outcome text, created_at text)
LANGUAGE sql STABLE SECURITY INVOKER
SET search_path = pg_catalog, public
AS $$
  SELECT d.doc_id, d.kind, d.agent_id, d.pattern, d.text, d.fix, d.outcome, d.created_at
  FROM public.memory_docs AS d
  ORDER BY public.memory_parse_timestamp(d.created_at) DESC NULLS LAST, d.doc_id COLLATE "C" ASC
  LIMIT greatest(p_limit, 0);
$$;

REVOKE ALL ON FUNCTION public.memory_parse_timestamp(text) FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.list_recent_memory(integer) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.memory_parse_timestamp(text) TO service_role;
GRANT EXECUTE ON FUNCTION public.list_recent_memory(integer) TO service_role;
