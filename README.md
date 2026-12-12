# VESSEL

Python과 pico2d로 만든 2D 횡스크롤 액션 게임이다. 메인 메뉴의 첫 항목에서 V4 본편을 시작하거나 이어서 플레이한다.

| 레벨 | 플레이 내용 |
| --- | --- |
| 본편 · 7번 건선거 | 17명과 CHAIN을 상대하는 도입부에서 시작한다. 한 척의 폐선에 연결된 20개 구역에서 능력을 모아 관제기를 정지한다. |
| VESSEL 월드 V2 | 기존 방 단위 캠페인과 저장 파일을 유지한다. |
| 튜토리얼 레벨 | DUMMY로 점프·벽타기·대시·전투를 익힌다. 일반 적 8명을 처치해 파란 문을 열고 CHAIN 보스 처치 후 출구에 도달하면 완료된다. |
| 기본 테스트맵 | 여섯 캐릭터를 교체하며 이동, 전투, 고유 능력을 시험한다. 근접 적 4명, 원거리 적 2명과 능력별 장치가 있다. |

## 실행

프로젝트 폴더에서 다음 명령을 실행한다. 처음 설치할 때는 `python -m pip install -r requirements.txt`로 pico2d를 설치한다.

```powershell
python main.py
```

메뉴는 `W/S` 또는 `↑/↓`로 이동하고 `Enter`나 마우스 왼쪽 클릭으로 선택한다. V4에서는 사망 후 `R`로 마지막 저장 지점에서 다시 시도한다. 개발 레벨에서는 `R`로 처음부터 다시 시작한다. `Esc`는 메인 메뉴로 돌아간다. 인벤토리가 열려 있으면 `Esc`로 먼저 닫는다. 메인 메뉴에서 `Esc`를 누르면 종료한다. 기본 실행은 처음에 전체화면으로 시작한다. 설치 시 만든 V4 바탕화면 바로가기는 창 모드로 열린다. `F11`로 선택한 화면 모드는 다음 실행에도 적용된다. 이번 실행을 창으로 시작하려면 `--windowed`를 붙인다.

본편만 바로 열려면 `python main.py --campaign --windowed`를 실행한다. 이동은 A/D, 점프는 W, 회색 발판 하강은 S, 대시는 Shift, 공격은 U, 패링은 Space, 기술은 I/J/K다. E로 조사하고 Tab으로 캐릭터를 교체한다. M으로 발견한 지도와 이동 지점을 본다. 첫 항목에서 N을 누르면 기존 저장을 백업하고 새 게임을 시작할 수 있다.

[본편 진행과 검증 결과](docs/CAMPAIGN_V4.md) · [전체 월드](docs/VESSEL_World.png) · [도입부](docs/VESSEL_Opening.png) · [아트 및 사운드 목록](docs/VESSEL_Resources.md)

튜토리얼을 바로 열 때는 `python training.py`, 기본 테스트맵은 `python tutorial.py`를 사용한다. 두 레벨의 진행은 해당 플레이 세션 동안 유지된다.

## 프로젝트 구조

| 경로 | 역할 |
| --- | --- |
| `main.py`, `game_menu.py` | 공통 실행 루프, 메뉴 선택, 레벨 재시작과 복귀 |
| `levels/campaign.py`, `levels/dock.py`, `levels/encounters.py` | 본편 진행·지도·저장, 고정 지형과 장치, 적과 보스 |
| `levels/stream.py`, `assets/v4/` | 공간 인덱스 빌드, 데이터와 화면 가시성 처리 |
| `levels/tutorial.py`, `levels/sandbox.py` | 각 레벨의 지형, 시작 위치, 적과 진행 조건 |
| `world.py`, `terrain_render.py` | 공통 충돌, 카메라와 지형 출력 |
| `player.py`, `controls.py`, `combat.py` | 이동, 입력, 전투 |
| `assets/`, `tools/` | 게임 리소스와 원본 제작 도구 |
| `tests/` | 회귀 테스트. 프로젝트 폴더에서 `python -m unittest discover -q`로 실행 |

## 문서 목차

V4의 실제 진행 순서와 검증 범위는 [본편 문서](docs/CAMPAIGN_V4.md)를 따른다. 각 기능 문서에서 이전 설계와의 차이를 확인할 수 있다.

| 파일 | 담당 내용 |
| --- | --- |
| [docs/GAME_DESIGN.md](docs/GAME_DESIGN.md) | 장르·핵심 진행·확정 사항의 기준 요약 |
| [docs/CHARACTERS.md](docs/CHARACTERS.md) | 캐릭터 획득·교체·능력과 기본 스탯 |
| [docs/MOVEMENT.md](docs/MOVEMENT.md) | 공통 이동·충돌·카메라 |
| [docs/COMBAT.md](docs/COMBAT.md) | 공격·패링·스킬·적·보스의 공통 규칙 |
| [docs/skills/CHAIN.md](docs/skills/CHAIN.md) | CHAIN I/J/K 스킬·내려찍기 연계 |
| [docs/HEALTH.md](docs/HEALTH.md) | 공통 HP 50·실드·피해·비전투·회복 |
| [docs/STAMINA.md](docs/STAMINA.md) | 스태미나 소비·회복·UI·교체 연동 |
| [docs/ROOMS.md](docs/ROOMS.md) | 고정 방 구조·클리어 상태·문·보너스 구역 |
| [docs/SAVE_SYSTEM.md](docs/SAVE_SYSTEM.md) | 자동 저장·사망·상태 보존·복원 |
| [docs/WAYPOINTS.md](docs/WAYPOINTS.md) | 웨이포인트 해금·순간이동·부활 위치 |
| [docs/TUTORIAL.md](docs/TUTORIAL.md) | 튜토리얼 진행·CHAIN 보스·함정 |
| [docs/ANIMATIONS.md](docs/ANIMATIONS.md) | 아틀라스·프레임·리소스 검증 |
| [docs/TEST_MAP.md](docs/TEST_MAP.md) | 기존 통합 테스트 맵·조작 |
| [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md) | 레벨 추가 위치와 실행 검증 |
| [AGENTS.md](AGENTS.md) | AI 코딩 보조 도구에 전달할 문서 읽기 지침 |

**세부 규칙의 원본 문서:** 체력·실드는 `HEALTH.md`, 방 상태는 `ROOMS.md`, 저장·사망은 `SAVE_SYSTEM.md`, 순간이동·부활 좌표는 `WAYPOINTS.md`. 다른 문서에는 가급적 요약과 링크만 둔다.

## 문서 유지 규칙

1. 변경 요청 없이 확정된 게임 규칙을 임의로 바꾸지 않는다.
2. 기능별 세부 규칙은 담당 문서 **한 곳**에서 수정한다. README에는 중복 복사하지 않는다.
3. `확정 기획`, `기존 문서에 기록된 구현`, `구현 필요`, `미확정`을 구분한다.
4. 변경 시 연결된 테스트·저장 데이터·튜토리얼 영향 범위를 함께 확인한다.
5. 문서 변경과 소스코드 변경은 구분해 보고한다.

## VESSEL 월드 V2

`python vessel_v2.py`로 이전 캠페인을 시작한다. M은 월드맵, E는 인접 출입구, Tab은 캐릭터 교체다. 진행 기록은 %LOCALAPPDATA%\VESSEL\campaign-v2.json에 저장한다. Windows 배포본은 PyInstaller가 설치된 환경에서 `python -m PyInstaller VESSEL.spec`으로 빌드한다. 생성된 `dist/VESSEL` 폴더 전체를 함께 배포한다. 실행 파일은 네 가지 메뉴 항목을 모두 제공한다.
