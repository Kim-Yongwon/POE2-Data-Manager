# Universal build analysis evidence contract

Applies to all classes, ascendancies, skills and user profiles. Keep character observations separate from shared patch data.

## Evidence layers
- OBSERVED: recorded character configuration, tooltip or controlled test, with patch and conditions.
- POPULATION: leaderboard adoption with cohort, sample size, timestamp, patch, selection filters and missing-data notes. Adoption is not causal evidence.
- REFERENCE_CANDIDATE: raw identifiers and lexical semantic hints; not executable mechanics.
- RULE_CANDIDATE: proposed mechanics with pinned source and explicit assumptions.
- VERIFIED_RULE: scoped rule with reproducible evidence, patch and test cases; conflicts block certification.

## Comparison output
For each proposed build change record baseline and alternative, changed inputs, unchanged assumptions, affected skills and weapon sets, applicable conditions, dependencies, opportunity cost, metrics, rule evidence and unresolved effects. Do not substitute missing inputs with zero or treat missing evidence as proof of no effect. Separate tooltip, sustained, burst, and encounter-dependent metrics. Do not infer causation from popularity. Report conditional tradeoffs rather than universal rankings.

## Coverage
Attack, spell, minion, damage over time, defence and resources must have separate test coverage. A passing synthetic fixture is not game validation. Preserve raw patch data and distinguish public availability from raw presence. No user-specific hardcoding in shared rules.

## Current status
Design contract only; no leaderboard ingestion, causal inference or certified universal simulator is implemented by this document.
