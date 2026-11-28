# ANIMATIONS — 캐릭터 아틀라스 및 리소스

캐릭터별 런타임 아틀라스는 프로젝트 루트에, 원본과 배치 정보는 `tools/atlas_sources/`에 있다.

추가 스킬 11종은 각 캐릭터 아틀라스의 전투 포즈와 `motion.py`의 전용 키프레임을 사용한다. `assets/vessel_skills.png`는 스킬당 192×192 투명 프레임 여섯 장으로 구성된 이펙트 시트다. 원화는 `assets/painted_effects.png`에 있다. 마지막 칸은 방 이동 포털이며, 앞의 11칸은 동작별 회전·이동·잔광이 붙는 애니메이션으로 패킹한다. 재생성 도구는 `tools/build_vessel_effects.py`이며 제작 시 pygame을 사용한다.

무기고 배경과 UI용 철제 패널·선택 테두리·HUD 플레이트·구분선은 `assets/ui/`에 있다. 캐릭터 초상화는 여섯 게임 아틀라스의 대기 자세에서 추출했다. `ui_art.py`는 패널의 모서리 비율을 유지해 교체 화면, 지도, 플레이 HUD와 이동 안내에 그린다.

## 1. 공통 캐릭터 아틀라스 규격

| 항목 | 규격 |
| --- | --- |
| 최종 파일 | 캐릭터별 완성 `*_atlas.png` 1장 |
| 이미지 | 기본 `4096×3072`, CHAIN·GAUNTLET `4096×3584` RGBA PNG |
| 그리드 | 8열, 기본 6행. CHAIN은 51셀, GAUNTLET은 55셀 사용 |
| 단일 셀 | `512×512` |
| 투명 여백 | 셀 내부 **최소 32px** (기존 공통 규격 문장 기준) |
| 원본 배치 기준 높이 | 128 설계 단위 |
| 텍스처의 기준 높이 | 프레임별 `frame_reference_heights`. 여섯 캐릭터의 정지 자세는 모두 350px |
| 발 기준점 | 셀 좌하단 기준 `(256, 128)` |
| 갈고리 회전 기준점 | 셀 중앙 `(256, 256)` |
| 캐릭터 출력 범위 | 셀 안에서 원화가 있는 영역과 가장자리 2px |

- 공격·대시·공중 공격·사망도 동일한 셀·발 기준점을 사용한다.
- 자세가 낮아지거나 무기·이펙트가 길어지는 것은 원래 비율을 유지한다. 모든 동작을 512px로 억지 확대하지 않는다.
- 빌드할 때 원본 그림을 셀 안의 발 기준점 주위로 확대 배치한다. 갈고리는 셀 중앙을 기준으로 한다. 원본에 있는 디테일과 투명 여백을 고려해 자세마다 배율을 정한다.
- `recipe.json`의 `bounds`는 128 기준 설계 좌표이고, 빌드된 매니페스트의 `content_bounds`는 텍스처 픽셀이다. 게임 화면, 보스, 인벤토리, 갈고리는 표시 높이를 해당 프레임의 기준 높이로 나눠 크기를 계산한다. 매니페스트에 프레임별 높이가 없는 기존 아틀라스는 128을 사용한다.
- 원본 시트는 빌드/편집에만 사용하고 런타임에는 완성 아틀라스만 로드한다.
- `4096×3072×4byte`의 비압축 RGBA 데이터는 캐릭터당 약 **48MiB**다. PNG 압축 파일 크기와 다르며, 여섯 캐릭터를 모두 동시에 GPU에 보관한다고 가정하지 않는다.

**기존 문서 간 불일치 정리:** 이전 README에는 다른 문단에서 '64px 투명 테두리'도 기록되어 있었다. 이 문서에서는 아틀라스 **공통 규격 섹션에 명시된 최소 32px**을 기준으로 통일한다. 실제 아틀라스·검증 스크립트와 일치하는지 확인 후 변경해야 하며, 64px을 추가 의무사항으로 중복 정의하지 않는다.

## 2. 동작별 리소스 주의사항

- 원화 위에 더하는 변형의 강도는 `motion.LAYER_STRENGTH`에서 조정한다. 골반과 어깨의 앞뒤 이동에는 키프레임 값의 45%, 상하 움직임에는 75%, 무기를 내미는 거리에는 55%, 회전각에는 60%를 적용한다.
- `characters.py`가 기준 원화를 고르고 `motion.py`가 동작 시간에 맞춰 골반 이동, 몸을 낮추는 정도, 어깨 기울기, 무기를 내미는 거리와 회전각을 보간한다. `sprite_motion.py`는 원본 해상도 텍스처를 입힌 삼각형을 SDL로 그린다. 플레이어·캐릭터 보스·일반 적이 같은 렌더러를 쓴다.
- 대기 호흡과 착지는 원화의 높이를 고정하고 앞뒤로만 무게를 옮긴다. 무기 끝도 같은 높이를 유지한다. 보행은 반복하며, 벽을 짚는 쪽과 갈고리를 쏘는 손은 접촉 지점에 고정한다. 사망 동작은 마지막 자세에서 멈춘다.
- 지상 기본 공격은 입력이 받아들여졌을 때 다음 표의 순서로 진행한다. 각 입력의 준비 시간은 0.10초, 전체 시간은 0.22초다. 같은 입력으로 같은 적을 한 번 타격한다.

| 캐릭터 | 지상 기본 공격 순서 |
| --- | --- |
| DUMMY | 장검 내려베기 → 찌르기 → 올려베기 |
| CHAIN | 메이스 휘두르기 → 자루로 밀어치기 → 올려치기 |
| TAIL | 채찍 휘두르기 → 되감기 → 앞으로 뻗기 |
| GAUNTLET | 앞손 → 반대손 |
| SHOCK | 정면 찌르기 → 자세를 낮춘 돌진 찌르기 → 창 들어올리기 |
| SHADOW | 베기 → 되베기 → 교차 베기 |

- `Character.combat_pose()`가 이동 포즈 위에 표시할 전투 프레임을 선택한다. 여섯 캐릭터 모두 피격 시 전투 6~8번, 사망 시 9~11번을 순서대로 표시한다. 마지막 사망 자세를 유지한다.
- DUMMY의 장검 세 동작과 CHAIN의 밀어치기는 제공된 VESSEL 원본 시트에서 각각 준비·전개·타격 원화를 가져왔다.
- TAIL은 공중 기본 공격 0.22초 동안 공중 0~4번을 재생한다. 지상에서는 채찍 궤적에 맞춰 준비·되감기·타격 원화를 조합한다. 전투 1번의 왼쪽 무기 조각은 소스 범위를 좁혀 제거했고, 8번의 왼쪽 위 조각은 가져올 때 `exclude_rect`로 지운다. 이 사각형은 잘라낸 원본의 왼쪽 위를 기준으로 한다.
- 전체화면 확대 시 모든 캐릭터 아틀라스에 선형 필터를 적용한다. 근접·원거리 일반 적은 HP가 0이 되면 즉시 처치로 집계되며, 0.48초 동안 무릎을 꿇고 쓰러지는 두 포즈를 표시한다.

- DUMMY·CHAIN·TAIL: 전투 프레임에서 이전 행 이미지가 섞이지 않도록 소스 범위를 검증한다.
- TAIL: 갈고리 견인 중 이동 자세를 유지한다. 갈고리 중심 회전은 `(256, 256)` 기준.
- 원거리 적: 탄환은 발사 포즈의 총구에서 시작한다. 시트에 포함된 발사 섬광을 별도 이펙트로 중복 출력하지 않는다.
- SHOCK의 점프·낙하·벽타기·벽점프·착지·대시는 `shock_actions.png`의 전용 12개 이동 자세가 기준이다.
- SHADOW는 지상·공중 공격을 별도로 재생한다. 벽타기는 한 원화에서 손의 접촉을 유지한 채 몸통이 움직인다.
- 충돌 박스와 실제 캐릭터 스프라이트 표시 프레임/여백을 독립적으로 관리한다.
- CHAIN은 첨부 포즈 11컷을 공통 512px 셀과 발 기준점에 배치한다. 플레이어와 보스가 같은 아틀라스 프레임을 방향에 따라 반전해 재생한다. 벽은 배경을 제거한 별도 스프라이트를 사용한다.
- CHAIN 스킬 시트를 가져올 때 갑옷과 무기의 국소 명암을 한 번 보정한다. 불투명도가 비슷한 이웃 픽셀로 명암을 계산하고 원래 알파를 보존해 어두운 배경에서도 외곽선이 깨끗하게 보이도록 한다.
- 스킬 원본의 직립 자세는 투구부터 발까지 134px이다. 가져올 때 발을 중심으로 모든 컷에 같은 `128/134` 배율을 적용한다. 흰 배경과 맞닿은 반투명 픽셀에서는 흰색 혼합분을 제거하고, 화면 확대에는 선형 필터링을 사용한다.

GAUNTLET 아틀라스에는 Gemini 시트에서 가져온 반대손 공격·니킥·잡아 올리기·아래로 꽂기·전방 던지기·뒤로 메다꽂기 자세가 각 4컷씩 들어 있다. 기존 손은 공통 전투 프레임을, 반대손은 전용 공격 스트립의 준비·타격 프레임을 사용한다. 잡힌 대상은 각자의 스프라이트로 그린다.

잡고 점프할 때는 들어 올린 자세를 유지하고 하강·착지 시 아래로 꽂기 프레임을 재사용한다. K는 기존 전투 준비·타격·회복 프레임을 사용한다. 전투 판정은 스프라이트 프레임과 독립적이다. 지상·공중 어퍼컷과 단독 공중 내려찍기는 `tools/atlas_sources/gauntlet_strikes.png`와 `gauntlet_knee_lift.png`에 보관한다.

## 3. 원본 관리 및 검증 명령

기존 도구 위치 기록:

```text
tools/atlas_sources/recipe.json
tools/build_uniform_atlases.ps1
tools/validate_uniform_atlases.ps1
tools/preview_animation_frames.ps1
tools/verify_animation_render.py
build/animation-audit/
atlas_manifest.json
```

PowerShell 예시:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File tools/build_uniform_atlases.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File tools/validate_uniform_atlases.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File tools/preview_animation_frames.ps1
python tools/verify_animation_render.py
```

`python tools/export_motion_clips.py build/animation-audit/VESSEL_motion_clips.zip`은 게임 렌더러에서 오른쪽 방향의 동작을 투명 APNG로 내보낸다. 이 선택 도구에는 Pillow가 필요하다. 기본값은 초당 30프레임이며, ZIP의 `clips.json`에 각 동작의 지속 시간, 반복 여부, 이미지 좌상단 기준으로 측정한 발 좌표가 들어 있다.

- `recipe.json`에서 원본 이미지 범위와 공통 셀 배치를 정의한다.
- 원본 범위를 벗어난 참조는 빌드 단계에서 차단한다.
- SHADOW 원본 재가져오기(기존 기록): `tools/import_shadow.ps1` 실행 후 공통 아틀라스 재빌드.
- 실제 스크립트 경로나 자산 구성은 소스 프로젝트에서 반드시 확인한다.

## 4. 최적화·품질 기준

- 프레임마다 PNG/텍스처를 다시 로드하지 않는다.
- 캐릭터 교체 시 아틀라스 캐싱/해제 정책은 **메모리 사용량과 교체 지연을 측정한 뒤** 선택한다.
- 애니메이션 매핑 데이터를 한곳에 두어 원본/프레임 좌표 변경 시 관련 조건문을 반복 수정하지 않는다.
- 포즈·피벗이 변해도 히트박스·피해량·타이밍은 의도치 않게 변경되지 않도록 한다.
- 최소 검증: 크기/열수/행수/투명 여백/발 기준/동작 프레임 오염/벽 고정 포즈/런타임 참조 파일.

## 5. 전체화면 출력과 배경

화면은 1280×720 논리 좌표를 사용한다. SDL은 Windows 모니터별 DPI를 인식하며, 배경·적·이펙트 텍스처에 선형 필터를 사용한다. HUD와 메뉴 글자는 현재 출력 배율에 맞는 크기로 래스터화한다.

본편과 두 연습 맵은 `vessel_vaults.png`의 아치형 지하 시설을 배경으로 사용한다. 카메라 위치에 따라 파노라마의 표시 구간이 이동한다. `vessel_stone.png`의 돌결은 월드 좌표에 맞춰 벽과 바닥 전체에 이어지며, 노출된 윗면에만 `vessel_floor.png`를 얇게 겹친다.

원본 배포본에서 다시 가져오려면 다음 두 명령을 실행한다. 가져오기 도구는 환경 원화 다섯 장을 복사하고 장검 시트와 가시 바리케이드의 흰 배경을 투명하게 처리한다. 장검의 동작별 원본 범위와 발 위치는 `tools/atlas_sources/recipe.json`에 기록한다.

```powershell
python tools/import_vessel_art.py "C:/Users/ryz/Downloads/VESSEL_sprites_and_assets.zip"
powershell -NoProfile -ExecutionPolicy Bypass -File tools/build_uniform_atlases.ps1 -Only dummy
```

<details><summary>이전 배경 시안 background_hd.png 제작 기록</summary>

Remaster the referenced VESSEL side-view gothic industrial wall texture at 3072×1728 or the highest available landscape resolution. Match its straight-on composition, two repeated pipe columns, two tiers of stone furnace arches, muted iron and faint amber light. Resolve crisp fine masonry, metal seams and cable ribs at full resolution. Full bleed, seamlessly tileable on all four edges. Remove the screenshot's outer gray border. No added objects, characters, floor, text or interface.

</details>
