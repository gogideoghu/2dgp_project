# 기본 테스트맵 · 이동과 기술 검증

메뉴의 **기본 테스트맵** 또는 `python tutorial.py`로 연다. 시작부터 여섯 캐릭터를 보유한다. V4의 저장 파일과 구역 목표에는 영향을 주지 않는다. 별도의 [튜토리얼 레벨](TUTORIAL.md)은 `python training.py`로 실행한다.

## 배치

[테스트맵](../levels/sandbox.py)은 3,800×1,100px이다. x=1900에서 시작하며 높이가 다른 벽 네 개와 근접 적 네 명, 원거리 적 두 명을 배치했다. 바닥과 벽은 돌결을 공유하고 아치형 지하 시설이 배경에 보인다.

| x 좌표 | 시험 대상 | 동작 |
|---:|---|---|
| 375 | 금이 간 벽 | GAUNTLET K로 부순다. |
| 1460 | 감지선 | SHADOW I로 은신해 통과한다. |
| 2470 | 청록색 고리 | 점프 후 TAIL I로 연결한다. |
| 3520 | 전력 단자 | SHOCK K로 오른쪽 문을 연다. |

CHAIN은 J로 임시 벽을 세운 뒤 K로 적을 밀어 충돌을 확인한다. DUMMY는 기본 공격과 공중 추가 점프 후 급강하를 시험할 수 있다. [캐릭터별 기술](CHARACTERS.md)

## 조작과 재시작

Tab으로 교체 화면을 열고 W/S, ↑/↓, 1~6 또는 클릭으로 선택한다. 본편과 같은 지상·비전투 조건을 적용한다. Tab이나 Esc로 닫는다. 플레이 중 R은 적과 장치를 포함해 테스트맵을 다시 시작하고, Esc는 메인 메뉴로 돌아간다. [공통 조작](../README.md) · [카메라와 발판](MOVEMENT.md)

```powershell
python tutorial.py --windowed
python tutorial.py --windowed --gauntlet-boss
python tutorial.py --windowed --smoke-test
```

`--gauntlet-boss`를 붙이면 시작점 오른쪽 300px에 GAUNTLET 보스가 추가된다. [잡기와 방향 입력](skills/GAUNTLET.md)
