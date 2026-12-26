# Synthetic modifier engine review (2026-12-26)

Scope: Manual experiments in Python 3.15.3 IDLE on a locally extracted copy of scripts/modifier_engine.py from the backup source snapshot. Its built-in scope fixtures passed. No source code or catalog data was changed.

## Arithmetic
Base 100; synthetic modifiers: flat +20, increased 30%, reduced 10%, more 50%, less 20%.
fixture=True: expected (100+20) x 1.2 x 1.5 x 0.8 = 172.8. Actual Decimal('172.800'); all five applied, none excluded; certified_game_prediction=False.
fixture=False: actual 100; all five synthetic modifiers excluded for verification; certified_game_prediction=False.

## Scope and verification
Base 100; synthetic flat modifiers: skill_id s +10, weapon_set 2 +20, requires rage +30; plus default unverified flat +40.
skill s, set 1, no conditions, fixture=True: 110. Applied skill; excluded set (weapon_set), cond (condition), unknown (verification).
skill x, set 2, rage, fixture=True: 150. Applied set and cond; excluded skill (skill) and unknown (verification). Both results have certified_game_prediction=False.

## Existing regression
GitHub Actions Observed combat regression #25, manually run on main, succeeded. Existing verify steps passed. GitHub reported a Node.js 20 deprecation warning.
This was a re-run of existing regression, not an automated run of the new manual cases above.

These synthetic results test the implementation against selected expectations, not actual game accuracy or complete coverage. The backup remains intact; actual combat validation is separate.
