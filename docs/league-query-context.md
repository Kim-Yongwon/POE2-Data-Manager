# League-aware query context

User requirement: league/Standard identification and update freshness are default lookup prerequisites, including future browser service. No browser service implementation authorized now.

Before lookup: identify item variant, explicit league, mode, patch, observation timestamp, source freshness, origin/acquisition/possession evidence. Infer candidates only from verified evidence; do not infer possession from origin or missing records. Preserve legacy variants and migration history. Ask only when ambiguity materially affects the answer; otherwise label assumptions and candidates.

Monitor official league announcements, patch notes, client CDN, and relevant external source revisions. Record last successful check, source revision, failures, and stale status. Invalidate affected rules and comparisons on changes; retain immutable historical snapshots. Separate detection from verified publication. Future browser service should expose league/mode selector, inferred context, freshness, evidence and ambiguity, and prevent silent cross-league price or build comparisons.

GitHub monitoring is distinct from paused ChatGPT scheduled tasks. No extra paid API or browser implementation authorized. Actual league data ingestion and monitoring remain pending.
