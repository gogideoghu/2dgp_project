# VESSEL

Python과 pico2d로 개발하는 **2D 횡스크롤 액션 메트로배니아**. 고정된 방들을 탐험하고, DUMMY로 시작해 다른 다섯 캐릭터를 보스로 만나 해금한다. 해금한 캐릭터의 전투·이동·벽 파괴·은신 등의 능력을 활용해 새로운 경로와 보너스 구역에 접근한다. **로그라이크가 아니다.**

> **문서 범위:** 이 묶음은 사용자와 확정한 **게임 기획 규칙**과 과거 README에 기록된 **프로토타입 현황**을 구분해 정리한 것이다. MD 문서를 추가한다고 게임 코드가 자동 수정되지 않는다. 실제 구현 여부는 소스와 테스트로 확인한다.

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

프로젝트 루트에 실제 소스 파일이 있을 경우 다음 명령을 사용한다.

```powershell
python -m pip install -r requirements.txt
python main.py
python tutorial.py
```

간단 검증:

```powershell
python main.py --smoke-test
python tutorial.py --smoke-test
python -m unittest discover -q
```

테스트 명령과 현재 파일 이름은 과거 제공된 README를 기준으로 하며, 이 **문서 묶음 자체에 게임 코드는 포함되지 않는다.**

## 문서 유지 규칙

1. 변경 요청 없이 확정된 게임 규칙을 임의로 바꾸지 않는다.
2. 기능별 세부 규칙은 담당 문서 **한 곳**에서 수정한다. README에는 중복 복사하지 않는다.
3. `확정 기획`, `기존 문서에 기록된 구현`, `구현 필요`, `미확정`을 구분한다.
4. 변경 시 연결된 테스트·저장 데이터·튜토리얼 영향 범위를 함께 확인한다.
5. 문서 변경과 소스코드 변경은 구분해 보고한다.
