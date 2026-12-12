# Belgium Air Quality Pipeline -- documentation

ELT pipeline for Belgian air quality (IRCELINE + Open-Meteo → dbt/DuckDB → Streamlit), refreshed daily on GitHub Actions.

This directory is a wiki maintained by an LLM: linked markdown pages, nothing outside the
repository. The rules are in [`CLAUDE.md`](CLAUDE.md).

## Start here

This wiki grows as work touches new areas. So far:

1. [[daily-refresh]] -- how the live dashboard gets fresh data every day, and its traps
2. [[mcp-server]] -- how AI assistants query the data, and what not to change
3. [[metabase]] -- optional local BI, and why it reads a snapshot

---

## concepts


## architecture


## subsystems

- [[mcp-server]] -- tools for AI assistants over the published warehouse, and their traps

## decisions


## reference


## operations

- [[daily-refresh]] -- scheduled GitHub Actions run, release-asset publishing, dashboard download
- [[metabase]] -- optional local Metabase on a read-only warehouse snapshot, and why it never reads the live file

## history


---

## Using this wiki

```
/docs-sync     right after a deploy or release -- reads only what changed since verified_at
/docs-lint     integrity check (orphans, broken links, broken sources, stale, unverified)
/docs-query    ask the docs. If it is not there, the answer says so
/docs-status   commits not yet reflected, stale pages, recent work
```

Every page carries `verified_at`, the commit it was checked against. Change code, run
`/docs-sync`.
