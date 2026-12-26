# Skill reference candidate review - 2026-12-26

Historical snapshot evidence, not a production certification or a resolved link. Source: CDN run #74, https://github.com/Kim-Yongwon/POE2-Data-Manager/actions/runs/51929427208, optional-gem-equipment-catalog. The audit JSON and SQLite copy were read locally; SELECTs used source_rows.raw_json and reference_candidates. Row indices are snapshot-specific.

## Five forward-only candidates

ActiveSkills forward row -> GrantedEffects row -> reverse ActiveSkills row. These directed references do not establish identity.

17 blade_flurry_cooldown -> 759 WhirlingBladesPlayer -> 1360 whirling_blades: a weapon dive versus a knife volley.

109 trap_ground_fire -> 720 FireTrapPlayer -> 1317 fire_trap: a trap and burning ground versus an empty description.

157 barrage -> 76 BarragePlayer -> 158 empower_barrage: repeated ranged attacks versus empowering the next attack.

165 glacial_cascade -> 206 GlacialCascadePlayer -> 599 glacial_cascade_attack: icicle bursts versus a quarterstaff fissure.

470 player_glacial_cascade -> 206 GlacialCascadePlayer -> 599 glacial_cascade_attack: icicle bursts with knockback versus a quarterstaff fissure.

## Gem and item paths

Row indices: BaseItemTypes <- SkillGems -> GemEffects -> GrantedEffects. These are candidate references, not proof of current in-game use.

Barrage: 547 <- 95 -> 97 -> 76.

Glacial Cascade: 3870 <- 246 -> 246 -> 206.

Whirling Blades: 5810 <- 1404 -> 1406 -> 759.

The SkillGems and GemEffects raw values agree with these row numbers. This does not reconcile the differing ActiveSkills rows.

No direct GemEffects.GrantedEffect candidate to 720 was found in this snapshot; other paths were not ruled out.

## Disposition and limits

Keep all five as candidates. The same display name is insufficient to merge rows or promote a link.

The remaining unresolved rows, source purpose and current in-game behavior were not validated. No generated data or code was changed.

Next: establish source version and purpose, then validate any proposed mapping against authoritative evidence before changing generation or data. No regression suite was run for this documentation-only review.


## Fire Trap additional-effect follow-up

In the read-only optional catalogue from CDN run #74, the sampled patch URL was https://patch-poe2.poecdn.com/1.0.1.2.2/. This is a CDN build path, not a verified in-game patch name. Row indices below apply only to this snapshot.

BaseItemTypes 5775 is Fire Trap (Metadata/Items/Gems/SkillGemFireTrap). SkillGems 1369 has BaseItemType 5775, GemEffects [1371], and RegisterPrimaryGrantedEffect and RegisterSecondaryGrantedEffect both true. GemEffects 1371 has Id FireTrap, GrantedEffect 719 and AdditionalGrantedEffects [720]. GrantedEffects 719 is FireTrapThrowPlayer, with ActiveSkill 1316 fire_trap_throw; 720 is FireTrapPlayer, with ActiveSkill 1317 fire_trap.

The earlier absence claim was specifically about GemEffects.GrantedEffect in reference_candidates, not the whole gem path. The separate granted_skill_dependency table records GemEffects 1371 / AdditionalGrantedEffects / ordinal 0 -> GrantedEffects 720 FireTrapPlayer as AMBIGUOUS_CANDIDATE. The client-cdn workflow audits this field separately and cautions that integer overlap does not establish foreign-key semantics.

These raw values and candidate audit support an additional-effect path for investigation, not proof of actual acquisition, runtime registration, present-day validity, or identity of ActiveSkills 109 and 1317. Keep all five candidates unmerged. No catalogue or code was changed; this follow-up is documentation only.
