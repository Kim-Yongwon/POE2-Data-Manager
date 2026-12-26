# POE2 데이터베이스 진행 기록

## 검증 완료

| 작업 | 확인 결과 | 근거 |
| --- | --- | --- |
| CDN 수집과 참조 검사 | 스킬 1,431개 중 1,203개에서 역방향 후보 확인. 양방향 비교 76건 중 57건 일치, 19건은 다른 스킬 행을 참조. SQLite 무결성 검사 통과 | [CDN 73회차](https://github.com/Kim-Yongwon/POE2-Data-Manager/actions/runs/51862415825), [후속 감사 32회차](https://github.com/Kim-Yongwon/POE2-Data-Manager/actions/runs/51862902993), 커밋 `ecc13c9` |
| 공격 속도 툴팁 | 검 베기와 피 묻은 칼날의 빠른 공격 1 장착 전후 수치 4건을 검산. 검 베기는 과거 패시브 가정과 화면 반올림 범위에서 계산 후보와 일치 가능 | [전투 회귀 검사 19회차](https://github.com/Kim-Yongwon/POE2-Data-Manager/actions/runs/51861819782), [관측 자료](../data/evidence/in-game/2026-12-25-attack-speed-baseline.json), 커밋 `53b6598` |
| 원본 변경 감시 | GGG 패시브 트리와 PoB 커밋 변경을 기록하는 예약 실행 확인 | [버전 감시 3회차](https://github.com/Kim-Yongwon/POE2-Data-Manager/actions/runs/51861063409), [저장한 원본 버전](../data/upstream-versions.json) |

## 진행 순서

| 순서 | 작업 | 상태 | 남은 확인 |
| --- | --- | --- | --- |
| 1 | 캐릭터 기준값 확정 | 완료 · 캡처 기준 | 일반 노드 76개·능력치 17개·전직 노드 4개·세트 I 무기 숙련과 장비 10부위·스킬 7개를 기록. [전투 회귀 검사 20회차](https://github.com/Kim-Yongwon/POE2-Data-Manager/actions/runs/51865550635) 통과 |
| 2 | 스킬·아이템 연결 | 완료 · 후보 분류 | 19개 상이 참조와 228개 역방향 미연결 스킬을 분류하고, 관측한 3개 스킬과 장비 부여 후보를 대조. [CDN 74회차](https://github.com/Kim-Yongwon/POE2-Data-Manager/actions/runs/51866274861) 통과 |
| 3 | 업데이트·버전 보존 | 완료 · 버전 감시와 검증 기록 | [감시 4회차](https://github.com/Kim-Yongwon/POE2-Data-Manager/actions/runs/51867543231)가 CDN 1.0.1.2.2를 감지해 [CDN 76회차](https://github.com/Kim-Yongwon/POE2-Data-Manager/actions/runs/51867568532)를 자동 요청했고 검증 기록을 Git에 보존 |
| 4 | 전투와 아이템 상성 검증 | 툴팁 검산 완료 · 실전 계측 대기 | [전투 회귀 검사 21회차](https://github.com/Kim-Yongwon/POE2-Data-Manager/actions/runs/51868629365) 통과. 패시브 공속 13%와 쌍수 조건 17%, 발동 조건 예제 8건을 확인. 실제 타격·폭파·출혈·격노 중첩은 관측 필요 |
| 5 | 장비·제작 비교 | 완료 · 표시 수치와 일반 옵션 후보 | 두 무기의 표시 피해 DPS와 혼백 가시등의 일반 옵션 후보 6건을 대조했다. [CDN 77회차](https://github.com/Kim-Yongwon/POE2-Data-Manager/actions/runs/51870336834)와 [전투 회귀 22회차](https://github.com/Kim-Yongwon/POE2-Data-Manager/actions/runs/51870336838) 통과 |
| 6 | 패시브·빌드 분석 | 경로·공개 표본 검증 완료 · 주간 비교 대기 | [CDN 78회차](https://github.com/Kim-Yongwon/POE2-Data-Manager/actions/runs/51928391156)에서 실제 할당 76개 기준 경로 8개와 조합 3개를 확인. 두 스냅샷을 저장했고 90–97레벨의 표본을 세 시점에서 다시 확인. 같은 패치 판정은 대기 |
| 7 | 다른 빌드로 확장 | 완료 · 원본 참조 범위 | [빌드 참조 검사 1회차](https://github.com/Kim-Yongwon/POE2-Data-Manager/actions/runs/51931182803)에서 Git 보존본 두 개 복원과 실제 스킬 참조 7건 확인 |
| 8 | 조회의 리그·스탠다드 판별 | 완료 · 일반 거래 리그 조회 | [CDN 79회차](https://github.com/Kim-Yongwon/POE2-Data-Manager/actions/runs/51929427208)에서 실제 ID 3개와 조회 5건 검증 |
| 별도 | 브라우저 서비스 | 별도 논의 | 조회 화면의 범위 결정 |

## 캐릭터 기준값 검증

- [패시브](../data/evidence/in-game/2026-12-26-passive-snapshot.json)는 캡처 두 장을 GGG 그래프 `1a72b08` 좌표에 맞췄다. 12월 23일 기록의 72개와 한손 무기 피해·상태 이상 분기 4개를 확인했다. 76개 일반 노드, 전직 노드 4개, 세트 I 숙련 모두 보관한 그래프에서 클래스 시작점에 연결됐다.
- [장비와 스킬](../data/evidence/in-game/2026-12-25-loadout.json)에서는 혼백 가시등의 근접 스킬 +2와 적의 관절의 +1이 검 베기 14→17레벨과 일치했다. 장비 방어도 272, 회피 455, 수호 283도 12월 25일 비교 기록과 일치했다. 두 캡처 날짜는 각각 보존한다.
- 주얼의 이름, 다른 스킬의 보조젬 전체 구성과 실전 태세·격노 상태를 확인해야 할 때 새 근거를 추가한다. 캡처에 나타난 정보와 공식 버전의 동치 여부는 스냅샷에 기록했다.
- 재실행할 검사는 `python3 scripts/verify_character_snapshot.py`이다. 패시브 캡처 지문, GGG 그래프 해시와 체결된 장비 기록이 같으면 이 단계의 좌표 추정과 장비 판독을 반복할 필요가 없다.

## 스킬과 장비 참조 검증

- 이전 카탈로그의 역방향 연결이 없는 228건 중 160건은 정방향 원본값이 비어 있고, 63건은 원본값은 있으나 연결 대상을 찾지 못했으며, 5건은 정방향 후보가 있다.
- 정방향과 역방향에서 가리키는 스킬 행이 다른 19건 중 14건은 같은 표시명, 4건은 다른 표시명, 1건은 한쪽 표시명이 비어 있다. 양쪽 행을 산출물에 보존한다.
- 쌍수 검 베기, 피 묻은 칼날, 모래의 공성전의 플레이어용 효과를 [캡처 대조 자료](../data/evidence/in-game/2026-12-25-skill-reference-cases.json)에 기록했다. 커틀라스의 흘려보내기 표기 속성과 모래의 공성전 부여 모드의 후보를 구조적으로 확인했다. 부여 스킬의 전투 효과와 발동 시점은 4단계 검증 범위다.
- 검증한 카탈로그에서 `scripts/audit_skill_references.py`를 실행하면 `skill-reference-coverage-audit.json`에 남는다. 두 번 실행해도 같은 결과가 생성되는 것을 확인했다.

## 버전 변경 감시와 보존

- 기존 6시간 감시에 공식 CDN 패치 번호를 추가했다. 세 원본의 동일한 조합은 같은 체크섬을 사용하고, 변경된 조합은 `archive/upstream/`에 기록한다.
- CDN 검증과 GGG 패시브 보존을 필요한 경우 각각 요청한다. 동일 조합의 기존 요청 결과 또는 보존 기록을 확인하고, 요청한 패치가 달라졌으면 해당 실행에서 식별한다. [GitHub Actions 실행 규칙](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/trigger-a-workflow)
- 자동 요청으로 통과한 CDN 검증의 버전, 데이터 검사 지문, 실행 번호와 산출물 ID를 `archive/upstream-validation/`에 보존한다. 2026년 12월 26일 검증 카탈로그 본문은 별도 Git 브랜치의 보존 기록에서 복구할 수 있다. 8단계는 공지 확인과 아이템 조회를 연결했다.
- 로컬에서 패치 응답, 버전 기록의 반복 실행, 기존 요청 재사용, 다른 패치의 결과 보존 차단과 워크플로우 구문을 확인했다.

## 전투 계산과 아이템 발동 조건

- [12월 26일 패시브](../data/evidence/in-game/2026-12-26-passive-snapshot.json)에서 기본 공속 증가 13%와 쌍수 조건 공속 증가 17%를 추출했다. 이 할당이 12월 25일 비교 때도 적용됐다는 가정에서 검 베기의 두 표시 수치는 반올림 범위에서 계산 후보와 일치했다.
- [발동 조건 자료](../data/evidence/in-game/2026-12-25-combat-interactions.json)에 흘려보내기 대상, 격분 충전 소모, 격노 획득, 준비 태세의 무기 효과를 기록했다. 조건을 충족·미충족·미관측으로 나누는 예제 8건을 검산했다. 중첩량과 실제 전투 피해를 계산하려면 계측 자료가 필요하다.

## 재개 위치

4단계의 툴팁 검산은 커밋 `49d05c9`와 [전투 회귀 검사 21회차](https://github.com/Kim-Yongwon/POE2-Data-Manager/actions/runs/51868629365)를 재사용한다. 가용 자료에 실제 발동과 타격 간격을 계측할 전투 영상이 없어 실전 검증을 대기한다.

2026-12-27 실전 관측 기록 — 사용자가 흘려보내기(우클릭)와 피 묻은 칼날(E) 연계 시험 중 선혈의 폭발을 직접 확인했다. 폭발의 시각적 확인은 완료했다. [스킬 설명](https://poe2db.tw/kr/Bloodied_Blade)에 따르면 흘려보내기 디버프 소모와 격분 충전 소모는 각각 폭발을 일으킬 수 있다. 이번 관측에서 명중 당시의 격분 충전 수와 디버프 소모 여부는 확인되지 않았다. 조건별 폭발 횟수와 출혈 피해는 정밀 계측 대상으로 남긴다.

2026-12-27 피격 관측 1회 — 일시정지 화면(image(20261226-153850).webp)의 격노는 10/63이다. 최대치 63은 [기존 캐릭터 기록](../data/evidence/in-game/2026-12-25-attack-speed-baseline.json)과 일치한다. 사용자가 두 적에게 동시에 맞았을 가능성을 알렸다. 피격 직전 격노, 실제 명중 횟수와 치명타 여부가 미확인이라 1회당 획득량은 보류한다.

2026-12-27 후속 관측 — 사용자가 적 한 마리에게 맞은 뒤 격노 10을 다시 확인했고, 한 대 더 맞은 뒤 50/63을 보고했다. 두 표시값의 차이는 +40이다. 직전 격노가 10으로 유지되고 추가 명중이나 다른 격노 변화가 없었다면, 피격 시 총 +10에 가시털멧돼지의 치명타 피격 +30이 더해졌다는 가설과 일치한다. 치명타 여부와 실제 명중 횟수는 미확인이다. 사용자가 제공한 패시브 검색 화면(image(20261226-154204).webp)과 기존 할당 목록에서 복수의 광분(54937) 미투자를 확인했다. 화면상 일반 잔여 4점, 무기 세트 I·II·III 각 28(28), 격노 0/63이다.

2026-12-27 격노 검산 — [12월 26일 할당 목록](../data/evidence/in-game/2026-12-26-passive-snapshot.json)의 노드 ID를 [보존한 GGG 그래프](../archive/passives/1a72b08b75823aae3110523a81f164a99511e7e7/15384912a426df9334e0af84012777db18ad201077a9f78e1d34caae4378a0ee/passives.sqlite) 및 [장비 기록](../data/evidence/in-game/2026-12-25-loadout.json)과 대조했다. 가시털멧돼지 +5, 고통 무시(7341) +3, 바로 연결된 Rage when Hit(56342) +2로 피격당 예상 격노는 10이다. 기본 최대치 30에 갑옷 19, 전투의 무아지경(37276) 8, 소형 노드(16347, 52373, 52556) 각 2를 더하면 63이다. 두 수치는 관측과 일치한다. 동일한 패시브 검색과 일반 피격 재현은 생략한다.

다음 격노 검증은 치명타 여부를 독립적으로 식별할 수 있을 때 최대치에 걸리지 않는 조건에서 한 번의 명중으로 +40이 되는지 확인하는 것이다. 이어서 검 베기의 태세별 타격 간격과 태세 전환 직후 공격 속도를 비교한다. 기존 캡처는 장비·패시브 기준값과 툴팁 비교에 재사용한다.

3단계의 [검증 보존 기록](../archive/upstream-validation/89b9bb7ea3dab303af0cd3f8f3ca84ee74e147bda7ad70ac7334f9b4c8d88a38.json)은 커밋 `d4396ad`에 있다. 42개 검사 지문, 무결성 결과와 카탈로그 산출물 ID를 보존했다. 후속 감사에서 실행 제목 대신 워크플로 경로로 대상을 확인하는 변경은 커밋 `0e00f66`에 있다.

각 단계에서 검증 결과와 재개 위치를 함께 커밋한다. 원본 버전, 입력 자료 또는 검증 코드가 바뀌면 영향받는 검사를 다시 실행한다. 실패한 접근은 실패 원인과 다음 접근을 함께 기록한다.

## 실전 계측 없이 진행할 작업

5단계 장비·제작 비교와 6단계 패시브 경로 비용은 완료했다. 조회의 리그 기준, poe.ninja 공개 표본의 비교 가능성, 카탈로그 장기 보존과 다른 빌드의 데이터 연결을 차례로 점검한다.

장비 비교는 관측한 옵션과 표시 수치를 기준으로 한다. 제작 후보의 적용 여부는 실제 아이템 레벨, 접두·접미 자리와 이미 붙은 옵션군을 확인해 판단한다. 각 변경의 검증 결과와 다음 재개 위치를 같은 파일에 기록한다.

## 장비·제작 비교

- 12월 25일 장비 기록에서 극락의 물리 DPS 138.6, 혼백 가시등의 물리 DPS 194.7과 표시 원소 피해 포함 DPS 250.8을 계산했다. 극락의 모래의 공성전과 혼백 가시등의 근접 스킬 +2·흘려보내기는 각각 장비에 연결해 표시한다.
- 공식 CDN `1.0.1.2.2` 카탈로그와 PoB `cce19dd`의 커틀라스 태그를 대조했다. 혼백 가시등의 표시 옵션 6줄은 일반 접두 3개·접미 3개 후보와 일치했고, 냉기·번개 피해에서 양손 후보의 첫 일치 가중치는 0이었다. [PoB 모드 원본](https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2/blob/cce19dded62c037ef570ebbcb7080dc18adb83cb/src/Data/ModItem.lua)
- 일반 옵션으로 해석한 후보의 최소 아이템 레벨은 46이다. 툴팁의 요구 레벨은 45이고 실제 아이템 레벨과 빈 자리는 미관측 상태로 유지한다. 제작 확률은 전체 후보군과 재화 규칙을 확인한 뒤 계산한다.
- [커틀라스 대조 자료](../data/evidence/in-game/2026-12-25-cutlass-crafting.json)와 CDN 77회차의 `equipment-crafting-audit.json`을 재사용한다. 장비 검사의 코드 커밋은 `df27a24`이다.

## 패시브 경로 계산

- [일반 포인트 경로 입력](../data/evidence/in-game/2026-12-26-passive-route-targets.json)은 12월 26일 듀얼리스트 할당과 일반 포인트 6개를 사용한다. 할당 76개 중 경로에 연결된 노드 75개를 사용하고, 연결이 하나인 기존 주얼 소켓은 유지한 상태로 계산한다.
- 공식 클래스별 표기 교체 매핑 223개를 추가했다. 듀얼리스트의 Exposed Wounds 경로에 실제로 연결된 세 노드는 이 클래스의 표시와 효과를 사용한다. 스냅샷의 GGG 원본 커밋과 실행 카탈로그의 커밋이 달라지면 경로 재검토 상태를 남긴다.
- 로컬 카탈로그에서 단일 목표 8개, 두 목표 조합 3개를 확인했다. Redblade Discipline은 2점, Blood of Rage는 5점이다. Saqawal’s Hide와 Saqawal’s Talon은 공통 노드 두 개를 쓰는 4점 경로가 나왔다. 경로는 보관 그래프에서 계산한 일반 포인트 후보이며 전직·무기 세트 포인트에는 적용하지 않는다.
- [CDN 78회차](https://github.com/Kim-Yongwon/POE2-Data-Manager/actions/runs/51928391156)가 커밋 `ddc7c99`에서 시작점 6개의 기존 회귀 검사와 캐릭터 경로 검사를 통과했다. [경로 산출물](../archive/passive-routes/2026-12-26-1a72b08.json)은 GitHub 산출물 `17904636138`과 로컬 결과가 같은 것을 확인해 Git에 보존했다. 이어지는 8단계에서 공식 리그 근거와 조회 전 확인을 연결했다.

## 조회의 리그·스탠다드 판별

- [1.0.1 조회 근거](../data/league-context/poe2-1.0.1.json)의 공식 패치 자료를 기준으로 게임 카탈로그 아이템 ID 3개와 일반 거래 리그 두 곳을 연결했다. 박쥐 우상은 Conquerors of Wraeclast 획득 근거를 확인했고, 보유 가능 리그는 증거를 대기한다. 도전과제 보상 Lordsworn은 획득 리그를 확정한다.
- 로컬에서 실제 카탈로그의 아이템 ID 3건과 조회 결과 5건을 검사했다. 현재 조회는 CDN 변경과 배급사 공지 확인 상태를 먼저 읽는다. [조회 기준](league-query-context.md)에 표시 패치, 모드, 관측 시각과 보유 근거 기준을 기록했다.
- [CDN 79회차](https://github.com/Kim-Yongwon/POE2-Data-Manager/actions/runs/51929427208)의 통합 산출물 `17905146465`에서 [리그 조회 결과](../archive/league-context/poe2-1.0.1-51929427208.json)가 로컬 결과와 같았다. [버전 감시 6회차](https://github.com/Kim-Yongwon/POE2-Data-Manager/actions/runs/51929427156)와 [7회차](https://github.com/Kim-Yongwon/POE2-Data-Manager/actions/runs/51929955725)는 CDN이 그대로인 상태에서 공지 확인 실패를 저장하고 현재 조회를 재검토로 표시했다. [버전 감시 8회차](https://github.com/Kim-Yongwon/POE2-Data-Manager/actions/runs/51930396050)는 Steam 배급사 공지 RSS를 읽었고 박쥐 우상 사전 조회에서 Conquerors of Wraeclast 획득 근거를 반환했다.

## 공개 빌드 표본

- [poe.ninja 표본 기록](../data/evidence/build-cohorts/2026-12-26-master-at-arms-dual-sword.json)은 Conquerors of Wraeclast에서 마스터 앳 암즈, Dual Sword, 주 스킬 Physical 태그, Rage III를 적용했다. 최신 표본은 1,073명에 표시 레벨 90–99, Week 1은 900명에 표시 레벨 85–97이다.
- 최신 공개 비율은 거인의 피 86%, Eviscerate 90%, Sword Slash 30%다. 페이지에 표시된 반올림 비율을 보존한다. 같은 화면에서 희귀 양손검을 쓰는 프로필도 86%로 표시됐다. 공개 히트맵은 Heavy Blade 45.01%와 Iron Reflexes 43.06%를 표시했다. 제공 화면의 레벨 범위와 패치 근거가 맞을 때 주간 증감률을 계산한다.
- [poe.ninja API 문서](https://poe.ninja/docs/api)는 외부 사용을 경제 조회 API에 제공한다. 빌드 분석은 공개 화면에서 확인한 수치를 보존하며, 캐릭터 단위 투자 경로와 집계 자동화는 사용할 수 있는 데이터 제공 범위를 확인한 뒤 이어간다.

- [공개 빌드 표본 1회차](https://github.com/Kim-Yongwon/POE2-Data-Manager/actions/runs/51930396029)가 레벨 범위 차이와 패치 미확인 상태를 보고했다. [공개 빌드 표본 2회차](https://github.com/Kim-Yongwon/POE2-Data-Manager/actions/runs/51931767529)가 146명 보조 표본과 사용자 캡처의 Heavy Blade 배정을 함께 검사했다. [최종 비교 결과](../archive/build-cohorts/2026-12-26-master-at-arms-dual-sword.json)는 GitHub 산출물 `17905861121`과 일치한다.

## 전체 카탈로그 보존

- [보존 워크플로](../.github/workflows/catalogue-archive.yml)는 검증된 CDN 실행에서 스킬·장비·제작 SQLite와 패시브 근거 SQLite를 받아 무결성, 외래 키, 압축 복원 해시를 확인한다. 별도 Git 브랜치 `catalogue-archive`의 실행별 폴더에 데이터베이스 두 개, 원본 버전, 패치 검사와 전체 검증 결과를 저장한다.
- [보존 1회차](https://github.com/Kim-Yongwon/POE2-Data-Manager/actions/runs/51930797234)는 CDN 79회차 산출물을 재사용했다. [보존 manifest](https://github.com/Kim-Yongwon/POE2-Data-Manager/blob/catalogue-archive/runs/51929427208/manifest.json)에 두 SQLite와 원본·압축본 체크섬을 저장했다. 스킬·장비·제작 DB 원본 행 226,296개, 패시브 DB 10,953개이며 압축본 두 개는 약 26.3 MiB다.

## 다른 빌드 참조 범위

- [참조 검사 자료](../data/evidence/build-scope/cdn-1.0.1.2.2.json)는 쌍수 검 대조 사례와 Spark, Essence Drain, Skeletal Arsonist, Falling Thunder, Raise Shield, Rake를 다룬다. 스킬 ID를 구분한 뒤 효과, 무기 제한, 타입, 스탯 세트와 원본 자원 행을 연결한다.
- 로컬에서 7개가 통과했다. Essence Drain의 타격과 지속 피해 스탯 세트, Falling Thunder의 근접과 투사체 스탯 세트가 각각 연결됐다. 실제 피해와 타격 간격, 자원 사용량 및 중첩량은 게임 계측과 연결해야 한다.
- [빌드 참조 검사 1회차](https://github.com/Kim-Yongwon/POE2-Data-Manager/actions/runs/51931182803)가 `catalogue-archive`에서 압축본 해시와 SQLite 복원 해시를 모두 확인했다. [검증한 빌드 참조 결과](../archive/build-scope/cdn-1.0.1.2.2-51929427208.json)는 산출물 `17905955772`와 일치한다.

## 작업 재개 체크포인트

- 공개 최신 표본에서 거인의 피를 제외한 보조 표본은 146명이며 표시 레벨은 90–98이다. 이 그룹에서 희귀 한손검은 71%, 검 베기는 45%로 표시됐다. Heavy Blade 채택률은 41.78%이며 12월 26일 사용자 캡처의 일반 노드 ID 27290에 이미 배정돼 있다. 표본 필터, 공개 URL, 일반 노드 툴팁과 캡처 연결은 [표본 파일](../data/evidence/build-cohorts/2026-12-26-master-at-arms-dual-sword.json)에 있다.
- 다음 주간 비교에는 같은 리그, 패치, 레벨 범위 및 무기 세트 기준을 확인할 수 있는 빌드 자료가 필요하다. 확인한 일반 노드 채택률은 해당 공개 표본에 한정한다. 실제 투자 순서와 나머지 일반 노드를 검증할 때 이 표본과 6포인트 경로 기록을 재사용한다.
- 인게임 계측은 4단계의 재현 지점에서 이어간다. 브라우저 서비스의 확인 항목은 [조회 기준](league-query-context.md)에 있다.

## 레벨을 맞춘 공개 표본

- [90–97레벨 표본 입력](../data/evidence/build-cohorts/2026-12-26-master-at-arms-level-90-97.json)은 Conquerors of Wraeclast 일반 거래, 마스터 앳 암즈, Dual Sword, 물리, Rage III에 거인의 피 제외를 적용했다. 세 URL에 레벨 하한 90과 상한 97을 명시했다. Week 1은 197명, Week 2는 155명, 12월 26일 조회 시 최신 표본은 140명이다.
- 검 베기는 35% → 41% → 48%, Heavy Blade는 44.67% → 38.06% → 40.71%였다. 패시브 툴팁과 12월 26일 캐릭터 캡처의 ID 27290을 대조했고, 사용자가 이미 배정한 노드다. 장비 비율은 프로필 단위로 기록했다.
- 공개 Time machine에서 스냅샷 이름을 확인했다. 정확한 표본 시각과 적용 패치에 대한 근거는 대기한다. 보고서는 동일 필터의 표시값 차이를 기록하고, 각 표본의 패치 근거가 일치할 때 시점 간 증감률을 확정한다. Week 2와 최신은 별도 시점이며 한 주 간격이라고 가정하지 않는다. 기존 12월 26일 표본과 검증 결과는 그대로 재현된다.
- [공개 빌드 표본 3회차](https://github.com/Kim-Yongwon/POE2-Data-Manager/actions/runs/51933662034)가 커밋 `47a895d`에서 새 표본과 기존 표본을 통과했다. [검증 결과](../archive/build-cohorts/2026-12-26-master-at-arms-level-90-97.json)는 산출물 `17906133108`과 일치한다. 공개 프로필 두 건의 무기 세트 대조는 아래에 보존했다.

## 공개 캐릭터의 무기 세트 대조

- [공개 프로필 두 건의 대조 입력](../data/evidence/build-profiles/2026-12-26-public-dual-sword.json)은 90–97 표본에서 표시 스킬이 검 베기와 피 묻은 칼날인 96레벨 캐릭터를 각각 골랐다. 공개 Build Planner와 PoB 내보내기의 원본 해시와 검증에 필요한 장비 베이스·노드·세트 정보를 보존한다.
- 검 베기 표본은 세트 I·III에 한손검 두 자루, 세트 II에 양손검을 쓴다. 격노 III가 연결된 검 베기 그룹은 세트 II 양손검이다. 피 묻은 칼날 표본은 세트 I에 한손검 두 자루, 세트 II에 양손검, 세트 III에 한손검·방패를 쓴다. 양쪽 모두 공개 표본의 쌍수 필터를 통과한 실제 예다.
- Build Planner에서 나온 세트 숫자 1·2·3은 이 두 파일의 PoB 세트별 노드와 정확히 대응했다. 공식 형식의 0–2 인덱스는 문서 근거로 유지하며, 공개 내보내기의 번호는 파일별 대조 근거로 기록한다. 전체 노드 목록은 목걸이 주입 노드와 클래스 시작점의 차이를 확인했다. [공식 Build Planner 형식](https://www.pathofexile.com/developer/docs/game#build-planner)
- 두 표본에서 Saqawal’s Hide와 Saqawal’s Talon은 세트 지정 없이 기록됐다. 사용자 캡처 기준 4점 경로가 이미 계산돼 있다. 프로필 시점의 게임 패치와 실제 성장 중 배정 순서는 확인 자료를 대기한다.
- [보존본 빌드 참조 검사 2회차](https://github.com/Kim-Yongwon/POE2-Data-Manager/actions/runs/51961601985)가 커밋 `035fd32`에서 두 프로필의 무기 베이스, 세트별 패시브 ID, 목걸이 주입 및 클래스 시작점 차이를 검증했다. [프로필 검증 결과](../archive/build-profiles/2026-12-26-public-dual-sword.json)는 산출물 `17917028983`과 일치한다. 다음 재개 근거는 스냅샷별 패치 표기와 성장 중 패시브 변경 기록이다.

## 2026-12-27 검 베기 네 탭 대조

[66레벨 관측값](../data/evidence/in-game/2026-12-27-sword-slash.json)은 모두 진노의 허리띠, 세트 I, 격노 0 기준이다. 25일 장비와 26일 노드 기록은 격노 가설의 출처로만 재사용한다.

저장소 루트에서 `python3 scripts/verify_sword_slash.py`와 `python3 scripts/test_sword_slash.py -v`를 실행한다. 양손의 피해 범위 중간값에 각각 치명타 기대 배율을 곱하고 두 결과를 평균한다. 게임에 표시된 평균 피해와 초당 공격 횟수로 DPS를 별도 검산한다.

| 탭 | 계산한 명중당 피해 | 게임 표시 | 표시값으로 검산한 DPS |
|---|---:|---:|---:|
| 타격 | 1720.58984 | 1720.59 | 5178.98 |
| 충격파 | 3377.27063 | 3377.27 | 미표시 |
| 피의 파장 | 2235.71453 | 2235.72 | 6729.52 |
| 모래 원반 | 492.64609 | 492.65 | 1482.88 |

피의 파장은 소수 둘째 자리에서 0.01 차이가 남는다. 원인은 미확정이다. 출혈, 원반 접촉 횟수와 타격 피해는 합산하지 않는다. 장비만으로 실제 DPS를 예측한 결과는 아니다.

다음 실측은 동일 장비와 격노에서 태세 전환 전후의 연속 공격 시작 프레임이다. timing_samples 각 항목에 event="attack_start", fps, starts(오름차순 프레임 번호), switch_index(전환 후 첫 공격의 0부터 시작하는 인덱스), 이전·이후 태세와 관측 출처를 남긴다. 각 구간 최소 3회씩 확보한다. 전환을 가로지르는 간격을 따로 계산한다. 원반 적중은 공격 시작으로 세지 않는다. 격노 10→50은 단독 치명타 확인 전까지 가설로 둔다. 17시 43분 패시브 부분 캡처는 별도 대조 대기 상태다.

## 2026-12-27 격노 실측 완료 및 재개 지점

한국 시간 00시 40분에 보고된 단일 적 피격 실험에서 10 → 50/63으로 +40을 관측했다. 이 실험은 완료했으며 반복 측정 대상에서 제외한다. 일반 피격 +10과 치명타 추가 +30의 합에 부합한다. 치명타 표시와 단일 명중 여부는 별도로 확인되지 않아 원인 판정은 유보한다. 다음 실측은 태세 전환 전후 공격 시작 간격이다.
