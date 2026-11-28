# VESSEL

Python과 pico2d로 개발하는 **2D 횡스크롤 액션 메트로배니아**. 고정된 방들을 탐험하고, DUMMY로 시작해 다른 다섯 캐릭터를 보스로 만나 해금한다. 해금한 캐릭터의 전투·이동·벽 파괴·은신 등의 능력을 활용해 새로운 경로와 보너스 구역에 접근한다. **로그라이크가 아니다.**

프로젝트 폴더에서 `python main.py`를 실행하면 **메인 메뉴**가 열린다. 처음에는 **새 게임 → 빈 슬롯**을, 이어 할 때는 **불러오기 → 저장한 슬롯**을 선택한다. 메뉴에서 `W/S` 또는 `↑/↓`로 이동하고 `Enter`로 확인한다. 마우스로도 선택할 수 있다. 플레이 중 `Esc`를 누르면 일시정지 메뉴가 열리며, 지도나 인벤토리를 보고 있으면 그 화면부터 닫힌다. `--slot 2`를 붙이면 슬롯 선택 시 두 번째 슬롯을 우선한다.

기지 잔해에서 외곽 통로를 지나 중앙 허브로 이동한 뒤 다섯 보스 구역을 탐험한다. `E`로 출입구와 단말을 사용하고 `M`으로 현재 위치를 확인한다. 오른쪽 위 미니맵과 전체 지도에는 바닥, 발판, 사다리, 문이 표시된다. 금색 핀 끝은 내 발 위치, 붉은 점은 살아 있는 적, 초록색 표식은 열린 출입구다. 미니맵의 네 모서리 표시는 현재 화면 범위다. 개발용 테스트 맵은 `python tutorial.py`, DUMMY 튜토리얼은 `python training.py`로 실행한다.

## 문서 목차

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
| [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md) | 과거 구현 기록·작업 계획·최소 검증 |
| [AGENTS.md](AGENTS.md) | AI 코딩 보조 도구에 전달할 문서 읽기 지침 |

**세부 규칙의 원본 문서:** 체력·실드는 `HEALTH.md`, 방 상태는 `ROOMS.md`, 저장·사망은 `SAVE_SYSTEM.md`, 순간이동·부활 좌표는 `WAYPOINTS.md`. 다른 문서에는 가급적 요약과 링크만 둔다.

## 기존 프로토타입 실행

프로젝트 루트에서 다음 명령으로 실행한다.

```powershell
python -m pip install -r requirements.txt
python main.py
python tutorial.py
```

세 모드의 기본값은 전체화면이다. `F11`로 창 모드와 전체화면을 전환할 수 있고, 본편은 선택한 화면 모드를 다음 실행에도 적용한다. 이번 실행을 창으로 시작하려면 `--windowed`를 붙인다. 게임은 1280×720 좌표계를 사용하며, 화면 비율이 다르면 남는 공간에 검은 여백을 둔다.

실행 검증은 아래 명령을 사용한다.

```powershell
python main.py --smoke-test
python tutorial.py --smoke-test
python -m unittest discover -q
```

## 문서 유지 규칙

1. 변경 요청 없이 확정된 게임 규칙을 임의로 바꾸지 않는다.
2. 기능별 세부 규칙은 담당 문서 **한 곳**에서 수정한다. README에는 중복 복사하지 않는다.
3. `확정 기획`, `기존 문서에 기록된 구현`, `구현 필요`, `미확정`을 구분한다.
4. 변경 시 연결된 테스트·저장 데이터·튜토리얼 영향 범위를 함께 확인한다.
5. 문서 변경과 소스코드 변경은 구분해 보고한다.
