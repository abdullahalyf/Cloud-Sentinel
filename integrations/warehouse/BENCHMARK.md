# Warehouse benchmark

Run `python -m integrations.warehouse.benchmark --spans 1000000` from the
repository root. On 2 December 2026, a Windows machine running Python 3.12
exported 1,000,000 synthetic SQLite spans into a new warehouse in **10.67 s**.
The DuckDB queries and report took **0.15 s**, for **10.82 s** total.
The timer excludes fixture generation. This was the initial export into an empty
directory. Incremental export and hosted database latency need separate timings.
