-- A generated report and its indexing event share one transaction.
create table if not exists public.postmortem_reports (
    incident_id bigint primary key,
    report jsonb not null,
    created_at text not null
);
alter table public.postmortem_reports enable row level security;
revoke all on public.postmortem_reports from public, anon, authenticated;
grant select, insert, update on public.postmortem_reports to service_role;

create or replace function public.fj3_request_postmortem(p_incident_id bigint)
returns void language plpgsql security invoker set search_path = '' as $$
begin
    if p_incident_id is null or not exists (select 1 from public.alerts where id=p_incident_id) then
        raise exception 'incident not found';
    end if;
    insert into public.memory_event_outbox(doc_id, payload)
    values ('postmortem:' || p_incident_id,
            jsonb_build_object('event', 'postmortem.requested', 'incident_id', p_incident_id));
end;
$$;
revoke all on function public.fj3_request_postmortem(bigint) from public, anon, authenticated;
grant execute on function public.fj3_request_postmortem(bigint) to service_role;

create or replace function public.fj3_complete_postmortem_request(
    p_id bigint, p_token text, p_report jsonb, p_doc jsonb
) returns void language plpgsql security invoker set search_path = '' as $$
declare
    v_incident_id bigint := (p_report->>'incident_id')::bigint;
    v_doc_id text := 'postmortem:' || v_incident_id;
begin
    if v_incident_id is null or v_incident_id <= 0 or p_doc->>'doc_id' is distinct from v_doc_id
       or p_doc->>'kind' is distinct from 'postmortem' or coalesce(p_doc->>'text','') = ''
       or coalesce(p_doc->>'created_at','') = '' then
        raise exception 'invalid postmortem document';
    end if;
    update public.memory_event_outbox set payload=jsonb_build_object('event','postmortem','doc',p_doc),
        lease_until=0, lease_token=null, next_attempt=0
    where id=p_id and doc_id=v_doc_id and lease_token=p_token
      and lease_until>extract(epoch from clock_timestamp()) and payload->>'event'='postmortem.requested';
    if not found then raise exception 'Postmortem request lease expired'; end if;
    insert into public.postmortem_reports(incident_id, report, created_at)
    values (v_incident_id,p_report,p_doc->>'created_at')
    on conflict(incident_id) do update set report=excluded.report, created_at=excluded.created_at;
end;
$$;
revoke all on function public.fj3_complete_postmortem_request(bigint,text,jsonb,jsonb) from public, anon, authenticated;
grant execute on function public.fj3_complete_postmortem_request(bigint,text,jsonb,jsonb) to service_role;

create or replace function public.fj3_write_postmortem(p_report jsonb, p_doc jsonb)
returns void language plpgsql security invoker set search_path = '' as $$
declare
    v_incident_id bigint := (p_report->>'incident_id')::bigint;
    v_doc_id text := 'postmortem:' || v_incident_id;
begin
    if v_incident_id is null or v_incident_id <= 0 or
       p_doc->>'doc_id' is distinct from v_doc_id or
       p_doc->>'kind' is distinct from 'postmortem' or
       coalesce(p_doc->>'text', '') = '' or coalesce(p_doc->>'created_at', '') = '' then
        raise exception 'invalid postmortem document';
    end if;
    insert into public.postmortem_reports(incident_id, report, created_at)
    values (v_incident_id, p_report, p_doc->>'created_at')
    on conflict(incident_id) do update set report=excluded.report, created_at=excluded.created_at;
    insert into public.memory_event_outbox(doc_id, payload)
    values (v_doc_id, jsonb_build_object('event', 'postmortem', 'doc', p_doc));
end;
$$;
revoke all on function public.fj3_write_postmortem(jsonb, jsonb) from public, anon, authenticated;
grant execute on function public.fj3_write_postmortem(jsonb, jsonb) to service_role;
