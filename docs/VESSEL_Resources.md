# VESSEL 7번 건선거 ｜ 게임 원화와 제작 기록

[미니맵](art-v4/minimap.png) · [갑판](art-v4/deck.png) · [기믹 설명](art-v4/ability.png) · [기관실 방전](art-v4/engine.png) · [상부 관제기](art-v4/crane.png) · [지도](art-v4/map.png)

## 현재 적용한 원화

기존 VESSEL의 청회색 안개와 선박 실루엣, 검은 철판에 황동을 댄 장식, 가느다란 하이라이트를 기준으로 새 그림을 제작했다. `VESSEL_7_Drydock_Resources_V4.zip`은 장치의 역할과 배치 참고용으로 사용했다. 플레이어와 일반 적의 기존 프레임을 사용하고, 장치와 발판은 게임의 충돌 좌표에 맞춰 그린다.

[PNG 10장](../assets/v4/art/) · [그림별 좌표와 배치](../levels/drydock_art.py) · [imagegen 프롬프트와 참고 자료](V4_ART_PROMPTS.json)

| 파일 | 적용 위치와 쓰임 |
|---|---|
| `deck.png`, `crane.png`, `engine.png` | 중부 갑판, 상부 크레인, 하부 기관실의 1672×941 원경. 카메라 위치에 맞춰 인접한 그림을 부드럽게 전환한다. |
| `hull.png` | 월드 좌표에 맞춰 반복하는 강철 선체 재질 |
| `structure.png` | 통과 발판, 해치, 상단 테두리와 철판 4종. 해치 안쪽은 세로문에도 사용한다. |
| `hardware.png` | 고리, 균열, 전극, 감지기, 누름쇠, 종, 잠금, 해제, 문 9종 |
| `fittings.png` | 기둥, 등불, 권양기, 밸브, 깃발, 화물 6종 |
| `core.png` | 관제기 9개 포즈. 대기, 준비, 버티기, 잡기, 견인, 돌진, 충전, 방전, 정지를 전투 상태에 맞춘다. |
| `fx.png` | TAIL, SHADOW, SHOCK, 관제기 전투에 쓰는 연기, 잔상, 방전, 섬광 등 9종 |
| `insignia.png` | 지도, 메뉴, 조사 대상과 저장 오류 등에 쓰는 문양 16종 |

투명 시트 6장에 그림 53개를 배치했다. 해치 일부를 쓰는 `armored`를 포함해 사각형 54개를 등록했다. 각 사각형은 왼쪽 위를 원점으로 한 픽셀 단위의 x, y, 폭, 높이다. 지도 지형과 글자는 실행 중에 그린다. 공용 시트는 처음 필요할 때 읽어 본편을 닫을 때까지 유지한다. 원경과 관제기 전용 시트는 화면을 벗어나면 해제한다.

시작 화면, 종, 지도, [복귀 발판](art-v4/recovery.png)과 [균열문](art-v4/gate.png)은 현재 게임을 SDL에서 그린 장면이다. 구도 확인을 위해 임시 세션에서 위치와 발견 구역을 지정했다. 기믹 설명, 기관실 방전과 관제기 전투 예시는 미니맵 추가 전의 기록이다. [실제 입력 경로 검증](CAMPAIGN_V4.md)

## 공통 리소스와 화면 표시

| 리소스 | 게임에서 쓰는 곳 |
|---|---|
| [캐릭터 아틀라스](ANIMATIONS.md), `melee_enemy.png`, `ranged_enemy.png` | 여섯 캐릭터, 캐릭터 보스, 근접 적과 원거리 적의 자세 |
| `assets/chain_monolith.png`, `assets/vessel_skills.png`, `combat_effects.png` | 솟아오르는 벽, 고유 기술과 전투 효과 |
| [UI 폴더](../assets/ui/), [ui_art.py](../ui_art.py) | 메뉴와 Tab 화면, 초상화, HP·실드·스태미나 게이지 |
| [지도와 본편](../levels/campaign.py) | 발견 지형, 구역 상태, 잠금과 이동 지점. 메뉴와 지도에서 직접 연 정보는 읽을 수 있다. |

플레이 화면에 적 이름, 구역 목표와 조작 문구를 상시 표시하지 않는다. 가까이서 조사할 수 있는 장치 위의 E, 해치의 청록색 불빛, 패링 신호와 공격 예고를 구분한다. `swap` 문양은 메인 메뉴의 테스트맵 항목에만 쓴다.

[기믹 설명](../levels/mechanics.py)은 캐릭터 획득 시 탐험 기술 한 가지, 첫 이동 지점 등록 시 빠른 이동 방법만 표시한다. 새로운 기믹이 겹치면 5초씩 차례로 보여 준다.

## 효과음

[실행 코드](../combat_audio.py)의 `CUES`가 [오디오 폴더](../assets/audio/)에서 불러오는 파일은 아래 9종이다. 모두 44.1kHz, 16비트 모노 WAV다.

| 소리 | 파일 |
|---|---|
| 기본 공격, 명중, 처치, 패링 성공 | `swing.wav`, `hit.wav`, `defeat.wav`, `parry.wav` |
| 해치, 발판 하강, 누름쇠, 저장, 전원 | `hatch.wav`, `drop.wav`, `plate.wav`, `save.wav`, `power.wav` |

`ready.wav`는 폴더에 남아 있지만 로드 목록에 없고 교체 가능 알림을 재생하지 않는다. [장치 효과음 제작 도구](../tools/sound_v4.py)는 두 번째 행의 다섯 파일을 만든다. [화면과 소리 검사](../tests/test_quiet_gameplay.py) · [원화 검증](../tests/test_drydock_art.py)
