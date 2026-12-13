# VESSEL · 개발과 검증

[설계](GAME_DESIGN.md) · [실행과 조작](../README.md) · [V4 경로와 최근 측정](CAMPAIGN_V4.md)

## 소스 구조

| 담당 | 파일과 동작 |
|---|---|
| 실행 | [main.py](../main.py)가 SDL 창, 입력, 폰트, 소리와 120Hz 업데이트를 관리한다. [game_menu.py](../game_menu.py)가 메뉴, 새 게임 백업과 재도전을 처리한다. |
| 레벨 | [Level](../levels/__init__.py)이 플레이어와 전투를 준비한다. [V4](../levels/campaign.py), [기본 테스트맵](../levels/sandbox.py), [튜토리얼](../levels/tutorial.py), [V2](../levels/legacy_v2.py)가 진행과 배치를 나눈다. |
| 월드 | [dock.py](../levels/dock.py)가 고정 지형과 장치, [stream.py](../levels/stream.py)가 스프라이트와 데이터 읽기, [encounters.py](../levels/encounters.py)가 전투원과 보스 활성화를 맡는다. |
| 이동과 시야 | [controls.py](../controls.py)와 [player.py](../player.py)가 입력과 이동을 처리한다. [world.py](../world.py)의 카메라는 물리 틱에서 갱신하고 [display.py](../display.py)는 계산된 위치를 그린다. |
| 캐릭터와 전투 | [characters.py](../characters.py)에 수치와 기술 ID가 있다. [combat.py](../combat.py), [vessel_skills.py](../vessel_skills.py), [gauntlet.py](../gauntlet.py), [boss.py](../boss.py)가 타격, 방어와 기술을 처리한다. |
| 화면과 소리 | [건선거 원화](../levels/drydock_art.py), [인벤토리](../inventory.py), [획득 설명](../levels/mechanics.py), [효과음](../combat_audio.py)을 각각 관리한다. |

[미니맵](../levels/minimap.py)은 [전체 지도](../levels/campaign.py)와 구역 발견 및 사슬 우물 가림 판정을 공유한다. 화면 오른쪽과 위쪽에서 16px씩 여백을 두고, 논리 화면 기준 222×132px 테두리 안에 주변 4,000×2,200px를 표시한다. 공간 색인과 구역별 보강 벽, 실제 문 좌표를 조회한다. 월드의 활성 목록과 저장 상태는 바꾸지 않는다.

[길 안내](../levels/wayfinding.py)는 진행 상태와 실제 발판 좌표를 이용한다. [문양과 키 표시](../levels/signals.py)는 문, 기술 사용 지점, M 지도의 기호를 연결한다. E는 실제 조작과 같은 `Dock.interaction_target` 판정으로 그린다. `View.retracted`는 접힌 발판과 제거한 중복 발판을 충돌, 화면 및 지도에서 함께 제외한다.

## 월드 데이터를 바꿀 때

[배치 원본](../assets/v4/world.json)을 수정했다면 `python levels/stream.py`로 `index.json`, `rules.json`과 `payload.bin`을 함께 생성한다. `python verify.py`는 임시 폴더에 다시 만든 결과를 저장소의 파일과 대조한다. 구역과 통로의 배치, 시작 시야와 중복 읽기 여부도 검사한다.

월드 좌표는 왼쪽 아래가 원점이며 1H는 145px이다. 스프라이트 시트의 잘라낼 영역은 왼쪽 위가 원점이다. [장치와 지형](ROOMS.md), [캐릭터 아틀라스](ANIMATIONS.md), [실제 배포 원화](VESSEL_Resources.md)를 함께 참조한다.

## 자동 검사

```powershell
python verify.py
python -m unittest discover -s tests
python tools/playthrough_v4.py
```

[자동 플레이](../tools/playthrough_v4.py)는 임시 저장 폴더에서 GAUNTLET 경로, SHADOW 경로, 전체 구역 경로를 각각 진행하고 저장을 다시 연다. 경로 하나만 확인하려면 `gauntlet`, `shadow` 또는 `all`을 인자로 붙인다. 전체 구역에서 렌더링도 확인하려면 `python tools/playthrough_v4.py --render all`을 사용한다. `python tools/benchmark_v4.py`는 별도의 성능 측정이다.

| 변경 범위 | 관련 검사 |
|---|---|
| 미니맵의 구역 발견, 보스 방 가림, 문과 이동 지점, 20구역 표시 범위와 화면 전환 | [test_minimap.py](../tests/test_minimap.py) |
| 같은 높이 급강하, 2단 점프, 다른 층 착지, 방향 전환, 견인과 일시정지 | [test_camera.py](../tests/test_camera.py) |
| 복귀 발판, 지도와 실제 벽 일치, 갈고리 실패 후 복귀, 장치 7곳과 기술 5종 표시 | [test_wayfinding.py](../tests/test_wayfinding.py) |
| 교체 알림음 제거, 평상시 문구 숨김, 기믹 설명 순서, 이어하기 | [test_quiet_gameplay.py](../tests/test_quiet_gameplay.py) |
| 구역 상태, 저장, 보너스, 잠금, 장치와 이동 경로 | [test_campaign_v4.py](../tests/test_campaign_v4.py) · [test_dock_routes.py](../tests/test_dock_routes.py) |
| 메뉴, 전체화면 전환, 인벤토리 입력 | [test_game_menu.py](../tests/test_game_menu.py) · [test_display.py](../tests/test_display.py) · [test_inventory.py](../tests/test_inventory.py) |
| 피해와 실드, 스태미나, 기술 | [test_combat.py](../tests/test_combat.py) · [test_stamina.py](../tests/test_stamina.py) · [test_vessel_skills.py](../tests/test_vessel_skills.py) |

## Windows 실행과 배포

```powershell
python main.py --windowed --smoke-test
python main.py --campaign --windowed --smoke-test
python tutorial.py --windowed --smoke-test
python tutorial.py --gauntlet-boss --windowed --smoke-test
python training.py --windowed --smoke-test
python vessel_v2.py --windowed --smoke-test
```

PyInstaller를 설치한 환경에서 `python -m PyInstaller VESSEL.spec`으로 빌드한다. [빌드 설정](../VESSEL.spec)은 `main.py`를 시작점으로 사용한다. 배포할 때는 `dist/VESSEL` 폴더 전체를 옮긴다. 바로가기는 해당 폴더의 `VESSEL.exe`를 대상으로 하고 시작 위치를 같은 폴더로 둔다. 창 모드로 열 때는 인수에 `--windowed`를 넣는다.

실행 설정은 `vessel_settings.json`에 기록되며 V4의 [진행 저장](SAVE_SYSTEM.md)과 독립적이다. 배포본을 교체할 때는 사용자 설정과 저장 파일을 유지한다.

기능을 바꾸면 [담당 문서](../README.md)와 관련 회귀 검사를 함께 갱신한다. 설계 의도와 현재 관측한 값, 이전 버전의 측정 범위를 구분한다.
