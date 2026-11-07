# Vessel 캐릭터 애니메이션

## 런타임 아틀라스

`dummy_atlas.png`, `chain_atlas.png`, `tail_atlas.png`, `gauntlet_atlas.png`, `shock_atlas.png`은
캐릭터별 정지·이동·동작·전투 시트를 하나로 패킹한 런타임 텍스처다. 시트 간에는 최소 64px
투명 여백을 확보해 인접 애니메이션 일부가 잘려 나오지 않는다. `characters.py`는
`atlas_manifest.json`을 읽어 기존 프레임 좌표를 아틀라스 좌표로 변환하며, `Player`는 캐릭터당
하나의 PNG만 로드한다.

GAUNTLET과 SHOCK은 제공된 정지·이동·동작·전투 시트로 추가된 캐릭터다. 두 캐릭터는 현재
기본 이동·점프·대시·벽 이동·기본 공격을 공유하고, 고유 공중 공격과 I/J/K 스킬은 예약 상태다.

- `dummy.png`: 마지막 세 첨부 이미지 중 이동 시트로 교체한 6프레임 걷기.
- `chain.png`, `tail.png`: 기존 투명 걷기 시트 유지.
- `dummy_idle.png`, `chain_idle.png`, `tail_idle.png`: 새 정지 자세. 인벤토리에도 사용.
- `dummy_actions.png`, `chain_actions.png`, `tail_actions.png`: 4열 × 3행 동작 시트.
- `sprite_frames.json`: 실제 출력 이미지에서 측정한 프레임 좌표 (pico2d 좌하단 기준).

동작 시트의 첫 행은 점프 준비·상승·하강·착지, 둘째 행은 벽 밀착 두 자세·급강하·벽점프,
셋째 행은 대시 4프레임이다. 왼쪽 방향은 좌우 반전한다. 벽 밀착은 첫 번째 벽 포즈 한 장으로
고정해 손이 벽에 맞도록 정렬한다.
점프 준비와 착지는 시각 효과이며 물리/입력에 지연을 추가하지 않는다.
각 시트의 기준 신장으로 동일 비율 확대/축소하고 프레임의 아래쪽을 발 좌표에 맞춘다.
포즈에 따른 표시 크기 변화는 충돌 박스에 영향을 주지 않는다.

배경 제거는 imagegen으로 각 첨부 이미지에 적용하고 RGBA 출력 그대로 저장했다.
사용 프롬프트: “Remove only the white background to true transparent alpha. Preserve all original
character poses, armor details, colors, silhouettes, relative positions, layout and aspect ratio.
Do not add or rearrange poses. No shadows or checkerboard. Remove any tiny isolated red annotation dot.”
원본 다운로드/클립보드 파일은 수정하지 않았다. 이미지 처리 결과는 원본과 해상도가 다르므로
원본 크기를 전제로 프레임 좌표를 계산하지 않는다.

실행: `python main.py` / 검사: `python -m unittest discover -v`, `python main.py --smoke-test`.
기존 대시점프, 같은 벽 반복 벽점프, 공중 S 두 번 급강하, tail 상승 공격,
chain 착지 광역 공격과 테스트 맵의 적은 유지된다.

## 전투 시트

`dummy_combat.png`, `chain_combat.png`, `tail_combat.png`은 기본 공격의 6프레임과
피격·쓰러짐·사망 포즈를 제공한다. `melee_enemy.png`과 `ranged_enemy.png`은 각각
대기·추적·공격 예고·공격·회복·피격·사망 포즈에 사용한다. `combat_effects.png`은
명중, 급강하 착지, 패링, 원거리 발사 효과에 사용한다. 모든 전투 시트는 알파 투명 PNG이며,
표시 프레임이 바뀌어도 기존 충돌 상자와 피해 판정은 변경하지 않는다.

`tail_air_combat.png`은 공중 U 공격 중의 채찍 연속 공격 포즈를, `chain_air_combat.png`은
공중 U 공격의 급강하·착지 폭발·회복 포즈를 제공한다. tail은 일반 공중 공격의 진행 시간에,
chain은 `slam`과 `slam_recovery` 상태에 맞춰 사용한다.

플레이어 기본 공격은 시트의 처음 3장(시작·휘두름·타격)까지만 재생한다. 타격 시점이 끝나면
즉시 기존 이동 또는 공중 포즈로 돌아가며, 시트에 포함된 복귀·후딜 포즈는 사용하지 않는다.
단, chain 공중 급강하는 의도된 긴 착지 후딜이 있으므로 `slam_recovery` 0.35초 동안 전용
회복 포즈를 재생한다.

긴 무기·이펙트가 포함된 전투 프레임은 이미지 전체의 중심이 아니라 몸 기준 앵커로 출력한다.
따라서 tail의 사슬·광선 기본 공격은 몸과 충돌 위치가 뒤로 밀리지 않으면서도, 타격 이펙트가
프레임 끝에서 잘리지 않는다.

전투 화면에는 공격·피격 판정용 디버그 사각형을 출력하지 않는다. 실제 사망과 적 공격 포즈만
각각의 스프라이트 시트에서 출력한다.

사망 포즈는 시트의 하단 누운 몸 영역만 크롭한다. 이로써 투명 처리 후 빈 상단 영역에 남아 있던
작은 고립 픽셀이나 인접 이미지 조각이 화면에 보이지 않는다.

## tail 갈고리 스킬 시트

`tail_grapple_cast.png`은 tail의 I 스킬 시전과 견인 포즈 6장(윗줄 시전, 아랫줄 견인)이며,
`tail_grapple_hook.png`은 비행 중과 부착 후의 갈고리 2장이다. 두 파일 모두 투명 PNG로
처리되어 있다. 갈고리는 적 또는 벽에 붙으면 플레이어와 연결선을 표시하고, 판정·충돌 상자는
기존 플레이어 상자와 독립적으로 유지한다.
비행 중에는 tail의 시전 손 위치에서 수평 직선으로 사슬·갈고리 스프라이트가 전진한다. 시작점과
갈고리 높이는 매 프레임 플레이어를 따라가므로 공중 시전 중에도 캐릭터와 사슬이 분리되지 않는다.
적 명중 시 피해와 0.55초 경직을 준 뒤 적 또는 벽의 부착 지점으로 플레이어를 견인한다.
