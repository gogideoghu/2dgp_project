# pico2d 게임 프로젝트

이 저장소는 Python과 pico2d로 만드는 2D 게임 프로젝트의 새 작업 공간입니다.

## 개발 기준

- 입력은 `get_events()`로 수집하고 게임 상태만 변경합니다.
- 게임 루프는 `handle_events()`, `update()`, `draw()`의 역할을 분리합니다.
- 애니메이션은 스프라이트 시트의 action·frame 데이터를 관리하고 `clip_draw()` 또는 `clip_composite_draw()`로 출력합니다.
- 마우스 입력은 창 좌표를 pico2d 캔버스 좌표로 변환해 처리합니다.

## 실행 환경

```powershell
pip install -r requirements.txt
```

새 게임의 기획과 구현 파일은 이후 작업에서 이 폴더에 추가합니다.
