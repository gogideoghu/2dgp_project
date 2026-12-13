# VESSEL · 7번 건선거

폐선의 아래층으로 내려갔다가 새 능력으로 출발점 위의 길을 여는 2D 횡스크롤 액션 메트로배니아다. V4 본편에서는 DUMMY로 시작해 벽 생성과 갈고리를 얻고, 강타와 은신 중 원하는 경로로 기관실에 들어간다. 전력을 복구하고 상부 관제기를 정지하면 엔딩에 도달한다.

[전체 월드 도면](docs/VESSEL_World.png) · [도입부 도면](docs/VESSEL_Opening.png) · [20개 구역별 목표와 적](docs/ROOMS.md) · [캐릭터와 기술](docs/CHARACTERS.md) · [진행 공략](docs/CAMPAIGN_V4.md)

## 실행

설치한 PC에서는 바탕화면의 **VESSEL 월드 V4**를 더블클릭하면 창 모드로 열린다. 소스에서 실행하려면 프로젝트 루트에서 다음 명령을 사용한다. 패키지 설치는 처음 한 번만 필요하다.

```powershell
python -m pip install -r requirements.txt
python main.py --windowed
```

메뉴에서 W/S 또는 ↑/↓로 이동하고 Enter, Space 또는 왼쪽 클릭으로 선택한다. 첫 항목은 저장 유무에 따라 새 게임 또는 이어하기로 열린다. 기존 진행을 남기고 처음부터 시작하려면 첫 항목에서 N을 누른 뒤 Enter로 백업을 확정한다. Esc로 취소할 수 있다. [저장과 재도전](docs/SAVE_SYSTEM.md)

| 메뉴 순서 | 바로 실행 | 범위 |
|---|---|---|
| 1. 본편 · 7번 건선거 | `python main.py --campaign --windowed` | 고정된 한 월드에 20개 구역과 통로 25개. 도입부에서 일반 적 17명과 CHAIN을 상대한다. |
| 2. [기본 테스트맵](docs/TEST_MAP.md) | `python tutorial.py --windowed` | 여섯 캐릭터와 능력별 장치를 처음부터 시험한다. |
| 3. [튜토리얼 레벨](docs/TUTORIAL.md) | `python training.py --windowed` | 일반 적 8명과 CHAIN을 쓰러뜨리고 파란 문을 통과한다. |
| 4. VESSEL 월드 V2 | `python vessel_v2.py` | 방 단위 캠페인. M으로 지도를 열고 E로 가까운 출입구를 이용한다. V4와 별도로 `campaign-v2.json`에 저장한다. |

## 본편 조작

| 입력 | 동작 |
|---|---|
| A / D 또는 ← / → | 좌우 이동 |
| W 또는 ↑ | 점프, 공중 추가 점프, 벽점프 |
| S 또는 ↓ | 회색 발판과 해치 위에서 한 층 내려가기. 공중에서 새로 누르면 급강하 |
| Shift / U / Space | 대시 / 기본 공격 / 패링 |
| I / J / K | 장착한 캐릭터의 세 가지 기술 |
| E | 종·화물표·손잡이 등 위에 E가 보일 때 조사 |
| Tab | 캐릭터와 기술 확인. 지상에서 전투를 벗어난 뒤 보유 목록에서 교체 |
| M | 지도 열기와 닫기. ← / →로 등록된 목적지를 고르고 Enter로 빠른 이동 |
| R | 본편 사망 후 재도전. 테스트맵과 튜토리얼에서는 레벨 재시작 |
| Esc | 열려 있는 지도나 인벤토리 닫기, 플레이 중 메뉴 복귀, 메인 메뉴에서 종료 |
| F11 | 전체화면과 창 모드 전환. `--windowed`로 시작하면 저장된 설정에 관계없이 창으로 열린다. |

금빛 화살표는 진행 방향을 가리킨다. 아래로 향한 두 겹의 화살표는 발판에서 S 또는 ↓를 누르는 자리다. 문이 막히면 문과 같은 문양의 바닥 표식을 찾는다. [기술을 쓰는 위치](docs/art-v4/gate.png)에서 캐릭터 초상화와 키를 확인할 수 있다. [M 지도](docs/art-v4/map.png) 하단에 문양별 캐릭터와 키가 나온다.

같은 발판으로 돌아오는 일반 점프와 급강하에서는 카메라가 위아래로 움직이지 않는다. 오른쪽 위 [미니맵](docs/art-v4/minimap.png)에서 내 위치와 주변 발판, 문, 빠른 이동 지점을 확인할 수 있다. [지도 읽는 법](docs/WAYPOINTS.md) 교체 가능 알림음은 없으며, 새 탐험 기술과 첫 빠른 이동은 얻을 때 한 번씩 설명한다.

## 문서 안내

| 주제 | 문서 |
|---|---|
| 전체 흐름 | [게임 설계](docs/GAME_DESIGN.md) · [V4 진행과 Windows 검증 결과](docs/CAMPAIGN_V4.md) |
| 맵 제작 | [구역과 통로](docs/ROOMS.md) · [빠른 이동과 부활 좌표](docs/WAYPOINTS.md) · [저장 범위](docs/SAVE_SYSTEM.md) · [배치 원본](assets/v4/world.json) |
| 캐릭터와 전투 | [해금과 수치](docs/CHARACTERS.md) · [이동과 카메라](docs/MOVEMENT.md) · [전투와 보스](docs/COMBAT.md) · [CHAIN](docs/skills/CHAIN.md) · [GAUNTLET](docs/skills/GAUNTLET.md) |
| 생존과 자원 | [HP와 실드](docs/HEALTH.md) · [스태미나](docs/STAMINA.md) |
| 제작과 개발 | [원화와 효과음](docs/VESSEL_Resources.md) · [아틀라스와 모션](docs/ANIMATIONS.md) · [소스 구조·테스트·Windows 빌드](docs/DEVELOPMENT.md) · [작업 지침](AGENTS.md) |
