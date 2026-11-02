# vessel — 1단계

vessel은 Python과 pico2d로 만드는 2D 횡스크롤 메트로배니아 게임입니다.

## 개발 기준

- 입력은 `get_events()`로 수집하고 게임 상태만 변경합니다.
- 게임 루프는 `handle_events()`, `update()`, `draw()`의 역할을 분리합니다.
- 애니메이션은 스프라이트 시트의 action·frame 데이터를 관리하고 `clip_draw()` 또는 `clip_composite_draw()`로 출력합니다.
- 마우스 입력은 창 좌표를 pico2d 캔버스 좌표로 변환해 처리합니다.

## 실행 환경

```powershell
pip install -r requirements.txt
```

실행: `python main.py`

A/D로 이동하고 W로 점프합니다. A/D 동시 입력은 일반 이동을 멈춥니다.
Shift는 바라보는 방향으로 0.16초 대시합니다(재사용 간격 0.6초).
대시 중에는 방향을 고정하며 중력은 계속 적용됩니다. Escape 또는 창 닫기로 종료합니다.
S, Space, U, I, J, K는 예약 키입니다.

`settings.py`에서 화면, 바닥, 시작 위치, 이동·점프·대시 수치,
표시 높이와 충돌 박스를 조절합니다. 위치의 y는 발 높이입니다.
`dummy.png`의 위쪽 8개 포즈는 이동 시 초당 12프레임으로 반복하고,
아래쪽 8개 포즈는 대시 시간에 맞추어 재생합니다. 정지·점프는 첫 번째 포즈를 사용합니다.
프레임들은 같은 배율과 발 기준으로 표시하며 충돌 박스는 모션에 따라 바뀌지 않습니다.
이미지 원본은 수정하지 않았으며 배경도 원본 그대로 표시합니다.
`player.py`는 입력 상태와 물리·출력을, `main.py`는 게임 루프와 리소스 종료를 담당합니다.

검증: `python -m unittest -v` 및 `python main.py --smoke-test`.
전투, 장비, 적, 카메라 스크롤은 아직 구현하지 않았습니다.
