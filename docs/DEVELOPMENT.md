# DEVELOPMENT — 레벨 구성과 검증

## 실행 구조

`main.py`가 SDL 창과 입력, 폰트, 오디오, 120Hz 업데이트를 관리한다. `game_menu.py`는 본편과 개발 레벨, V2 중 선택한 항목을 열고, 인벤토리가 열린 동안에는 시뮬레이션을 멈춘다. 개발 레벨은 R로 초기화한다. 본편은 사망 후 R로 저장된 진행을 복원한다. 경계를 넘을 때는 현재 세션을 유지한다.

`levels/__init__.py`의 `Level`은 공통 플레이어와 전투를 준비한다. `levels/tutorial.py`는 튜토리얼 도면, 함정, 출구와 CHAIN 해금을, `levels/sandbox.py`는 기본 테스트맵의 벽, 적과 능력 시험 장치를 담당한다. 공통 충돌과 카메라는 `world.py`에 있다.

## 프로토타입 기능과 검증 범위

- A/D 이동·점프·2단점프·벽점프·벽 미끄러짐·대시·급강하.
- 가로/세로 카메라, AABB 충돌, 단일 테스트 맵.
- 기본 공격·패링·피격·대시 무적, 근접/원거리 적과 투사체.
- TAIL 갈고리 및 공중 공격, CHAIN 착지 광역 공격.
- 여섯 캐릭터 아틀라스와 테스트 맵에서의 교체.
- 별도 DUMMY 튜토리얼, CHAIN 보스, 함정.
- 실드 회복과 교체는 `Combat.is_out_of_combat()`에서 4초 경과와 적 타게팅 여부를 함께 확인한다. 튜토리얼 함정도 공통 피해 경로를 사용한다.
- `test_display.py`는 SDL 가상 화면에서 전체화면 왕복 전환과 16:9·4:3 출력의 인벤토리 클릭을 검증한다. 스태미나 HUD와 발밑 게이지의 부분 회복 표시는 `test_stamina.py`에서 검증한다.
- `tests/test_camera.py`는 같은 높이의 급강하, 2단 점프 중 하강 전환, 아래층 착지, 높은 발판, 방향 전환, 견인, 일시정지와 위치 재설정을 확인한다.
- `tests/test_quiet_gameplay.py`는 교체 알림음, 일반 플레이의 글자 출력, 기믹 설명 순서와 중복 방지, 지도·인벤토리 일시정지, 조사 거리 및 V2 이어하기를 검사한다.

## 검증

```powershell
python verify.py
python -m unittest discover -s tests
python tools/playthrough_v4.py
python tools/playthrough_v4.py --render all
python tools/benchmark_v4.py
python main.py --campaign --windowed --smoke-test
python main.py --smoke-test
python training.py --smoke-test
python tutorial.py --smoke-test
```

`assets/v4/world.json`을 편집하면 `python levels/stream.py`로 index, rules, payload를 함께 다시 만든다. `verify.py`는 임시 폴더에 재생성한 결과와 Git에 등록한 파일을 비교한다. 자동 플레이와 지점 순회 측정은 개별 임시 세이브를 사용한다. [V4 검증 범위](CAMPAIGN_V4.md)를 참고한다.

`tests/test_game_menu.py`는 SDL 키보드와 마우스 이벤트로 두 레벨의 진입·복귀와 인벤토리 닫기를 확인한다. `tests/test_tutorial.py`는 출발 위치, 함정, 일반 적 처치에 따른 문 개방, CHAIN 해금·완료 조건을 검증한다. 기본 테스트맵에서 GAUNTLET 보스 동작을 확인할 때는 `python tutorial.py --gauntlet-boss`를 사용한다.

아틀라스와 모션 검증 도구 및 제작 방식은 [ANIMATIONS.md](ANIMATIONS.md)에 있다.

## 문서 변경 절차

1. 사용자가 게임 규칙 변경을 확정한 경우 **담당 문서**부터 수정한다.
2. 변경된 규칙과 연결되는 문서를 링크·요약 수준에서 동기화한다.
3. 실제 구현 변경과 문서 변경을 구분한다.
4. 변경된 동작에 한해 최소 회귀 테스트 실행 여부를 기록한다.
5. 미확정 규칙은 `[미확정]`으로 남겨 임의 결정을 금지한다.
