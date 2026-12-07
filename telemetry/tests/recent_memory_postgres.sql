-- Run against an isolated test database; all fixture changes roll back.
BEGIN;
DELETE FROM public.memory_docs;
INSERT INTO public.memory_docs (doc_id, kind, text, created_at, embed_provider, embed_model, dim, embedding)
SELECT fixture.*, 'test', 'test', 1, '[1]' FROM (VALUES
  ('older', 'verdict', 'test', '2026-12-01T10:00:00+02:00'),
  ('newer', 'verdict', 'test', '2026-12-01T09:00:00Z'),
  ('tie-b', 'verdict', 'test', '2026-12-01T04:00:00-05:00'),
  ('tie-a', 'verdict', 'test', '2026-12-01T09:00:00'),
  ('micro', 'verdict', 'test', '2026-12-01T09:00:00.000001Z'),
  ('invalid', 'verdict', 'test', 'not-a-timestamp')) AS fixture;
DO $$
DECLARE actual text[];
BEGIN
  SELECT array_agg(doc_id) INTO actual FROM public.list_recent_memory(20);
  IF actual IS DISTINCT FROM ARRAY['micro','newer','tie-a','tie-b','older','invalid'] THEN
    RAISE EXCEPTION 'unexpected recent order: %', actual;
  END IF;
  SELECT array_agg(doc_id) INTO actual FROM public.list_recent_memory(2);
  IF actual IS DISTINCT FROM ARRAY['micro','newer'] THEN
    RAISE EXCEPTION 'unexpected limited order: %', actual;
  END IF;
  IF has_function_privilege('anon', 'public.list_recent_memory(integer)', 'execute') OR
     has_function_privilege('authenticated', 'public.list_recent_memory(integer)', 'execute') OR
     NOT has_function_privilege('service_role', 'public.list_recent_memory(integer)', 'execute') THEN
    RAISE EXCEPTION 'unexpected RPC permissions';
  END IF;
END $$;
ROLLBACK;
