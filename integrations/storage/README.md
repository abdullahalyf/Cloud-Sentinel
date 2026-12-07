# Postmortem archive

Run `python -m integrations.storage archive --incident-id 42` to generate and archive an existing incident. No archive is made automatically. Each invocation writes Markdown and JSON into a new local revision under `data/postmortems/<incident-id>/<revision>/`. The CLI does not enqueue memory events.

When the shared store is configured for Supabase, create a **private** `postmortems` bucket first and use server-side credentials with storage access. Both files are uploaded under the same unique revision, and the result includes a signed Markdown URL valid for one hour by default; `--expires-in SECONDS` adjusts it. A signed URL grants temporary access to anyone holding it: share it only with intended recipients and request a new one after expiry. No URL is returned for local archives. If upload or signing fails, the CLI returns a non-zero exit code and retains the local files. Partial remote revisions may remain after a failure; retry creates a new revision.

Run `python -m pytest telemetry/tests/test_storage_archive.py -q` to test with a fake storage client. Credentials and generated reports must not be committed.

After both uploads and signing succeed, the CLI publishes the revision ID in
`incidents/<id>/latest.txt`. With `CS_API_TOKEN` configured, an authenticated
`GET /v1/incidents/<id>/postmortem` returns a fresh one-hour `archive_url` for
that Markdown revision. Reads never upload a report. The field is null on SQLite,
in an anonymous demo, before publication, or when private storage is unavailable.
Run the archive command once to publish a revision for incidents archived by
older CLI versions. Their original revision URLs keep their original expiry.
