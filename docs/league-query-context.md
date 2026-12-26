# POE2 리그·스탠다드 조회 기준

조회에는 리그, 모드, 표시 패치, 관측 시각과 근거가 필요하다. 같은 이름의 아이템은 원본 ID와 변형을 구분한다. 거래 가격과 빌드 표본은 확인한 리그와 모드에서 비교한다.

## 기본 조회

`python3 scripts/league_context.py --item '박쥐 우상'`은 기본적으로 신규 획득 근거를 확인한다. `--kind ORIGIN`은 출시 출처, `--kind POSSESSION`은 보유 근거를 조회한다. `--historical`을 지정하면 저장한 패치 당시 근거로 조회한다.

[1.0.1 근거](../data/league-context/poe2-1.0.1.json)는 거래가 가능한 일반 Conquerors of Wraeclast와 Standard를 다룬다. 시점은 2026년 12월 26일이다. 표시 패치 1.0.1과 원본 카탈로그 재검사에 사용한 CDN 1.0.1.2.2는 각각 기록한다. 하드코어, SSF, 비공개 리그의 정보가 필요한 조회는 별도의 근거가 필요하다. [공식 리그 출시 공지](https://pathofexile2.com/en/news/93)

| 조회 | 1.0.1 근거 |
| --- | --- |
| 박쥐 우상 신규 획득 | Conquerors of Wraeclast 사냥터 보상을 확인했다. 이 근거로 시즌을 우선 조회한다. |
| 박쥐 우상 현재 보유 | 두 리그의 보유와 이동 근거를 추가로 확인해야 한다. |
| Lordsworn 방어구 세트 획득 | 이 시즌의 도전과제 보상이다. 일반 거래 리그 두 곳 중 Conquerors of Wraeclast로 확정한다. |
| Enriched Crimson Amulet과 Enriched Bloodstone Amulet 출처 | Conquerors of Wraeclast 변경 사항에 등장하며 두 베이스 ID를 카탈로그에서 확인한다. |

## 업데이트 확인

[버전 감시](../.github/workflows/version-monitor.yml)가 CDN·GGG·PoB를 확인한 뒤 [Steamworks 뉴스 API](https://partner.steamgames.com/doc/webapi/ISteamNews)의 POE2 배급사 공지를 확인한다. API에서 배급사 공지를 읽을 수 없으면 Steam 앱의 공지 RSS를 확인한다. 마지막 확인·성공 시각과 가져온 공지 제목을 `data/league-news-status.json`에 기록한다. CDN 패치, 새 시즌·패치 공지, 연결 실패 또는 오래된 확인 시각이 조회에 영향을 주면 재검토 상태를 반환한다. 변경 내용을 검토하고 새 근거를 추가하면 기존 조회 시점을 유지할 수 있다.

공식 리그 목록 API는 `service:leagues` 권한이 필요하다. 공개 배급사 공지는 출시와 패치 변경을 확인하는 데 쓴다. 현재 모드 목록과 이동 완료 여부를 확정할 때는 해당 공지 또는 공식 리그 응답을 따로 연결한다. [GGG 개발자 문서](https://www.pathofexile.com/developer/docs/reference#leagues)

브라우저 서비스 검토 때 리그·모드 선택, 관측 패치, 근거, 마지막 확인 시각과 재검토 상태를 화면의 필수 항목으로 사용한다.
