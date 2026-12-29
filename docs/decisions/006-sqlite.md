# SQLite for policies

**Decision and reason.** One small service writes, volumes are tiny, and it needs no server. Uniqueness and transactions prevent double payment.

**Under load.** With one connection per request, 10 callers waited up to 1.7 seconds: each quote flushed the disk, and SQLite makes waiting writers sleep and retry. Now each thread keeps its connection and writers queue in the service. A purchase is flushed to disk before it is confirmed. A quote is not, so a power cut may lose the last few quotes.

**Downside.** A second API machine would need PostgreSQL.
