# mio3-uv-agent

[English](README.md) · **한국어**

[Mio3 UV](https://github.com/mio3io/mio3_uv) 애드온의 UV 기능을 AI 에이전트와 스크립트가 바로 쓸 수 있게 옮겼습니다. 애드온을 설치하거나 Blender 창을 띄울 필요가 없고, 따로 받을 Python 패키지도 없습니다.

## 할 수 있는 일

- **Mio3 UV 2.2.0의 도구 41개**: 제자리 언랩, 직선화, 격자화, 월드 축 정렬, 순서 정렬, 신체 부위 정렬, 좌우 대칭, 겹치기, 이음선 맞추기, 텍셀 밀도 등
- **새로 만든 도구 10개**: 경로나 둘레를 따라 이음선 넣기, 관 모양 자동으로 열기, 이음선 양쪽 높이를 맞춘 채 늘어남과 작은 겹침 없애기, 완전한 좌우 대칭 배치 등
- **검사와 그림**: 겹침, 접힘, 간격, 늘어남, 픽셀 밀도, 이음선 어긋남, 대칭을 숫자로 재고, UV 시트와 모델을 나란히 놓은 그림을 만듭니다. 에이전트가 자기 결과를 직접 보고 판단할 수 있습니다.

## 시작하기

[Blender](https://www.blender.org/) 5.0 이상(5.3.1, Windows에서 시험)과 Python 3.9 이상이 필요합니다.

### Claude Code

```sh
git clone https://github.com/loopix8000/mio3-uv-agent.git "$HOME/.claude/skills/mio3-uv-agent"
```

### Codex

```sh
git clone https://github.com/loopix8000/mio3-uv-agent.git "$HOME/.agents/skills/mio3-uv-agent"
```

한 프로젝트에서만 쓰려면 그 프로젝트 안의 `.agents/skills/mio3-uv-agent`에 받으세요. Codex는 새 스킬을 자동으로 찾습니다. 목록에 보이지 않으면 Codex를 다시 시작하세요. Codex에게 설치를 맡길 수도 있습니다.

```text
$skill-installer GitHub의 loopix8000/mio3-uv-agent를 path "."과 name "mio3-uv-agent"로 설치해 줘.
```

### 사용과 업데이트

위 명령은 PowerShell, bash, zsh에서 모두 쓸 수 있습니다. 설치한 뒤에는 원하는 것을 말하면 됩니다. *"body.blend UV 펴줘. 4096 텍스처, 좌우 대칭, 이음선은 다리 안쪽으로."* Codex에서는 `$mio3-uv-agent`를 적어 스킬을 직접 지정할 수도 있습니다. `git clone`으로 받았다면 그 폴더에서 `git pull`로 업데이트합니다.

### 명령줄에서 쓰기

```sh
python scripts/uv.py model.blend --islands --check --preview look.png
python scripts/uv.py model.blend --recipe recipes/tidy.json --save model_uv.blend --check --preview after.png
```

`.blend`, `.fbx`, `.obj`, `.glb`, `.ply`, `.stl`을 읽습니다. `--in-place`를 붙이지 않으면 원본 파일을 덮어쓰지 않습니다. Blender를 찾지 못하면 `BLENDER_BIN`에 경로를 지정하세요.

### 예제 돌려 보기

```sh
blender -b --factory-startup --python examples/figure.py -- figure.blend
python scripts/uv.py figure.blend --recipe recipes/figure.json --check --preview figure.png
```

## 무엇이 달라지나

UV 없이 이음선만 있는 같은 몸을, 이 저장소의 도구만으로 세 번 폈습니다.

![UV 시트와 줄무늬를 입힌 다리: Blender만 쓴 것과 스킬 전체를 쓴 것](docs/with-and-without.png)

| 4096 텍스처 기준 | Blender만 | 세우기만 | 스킬 전체 |
|---|---:|---:|---:|
| 다리 이음선 어긋남 (평균 / 최대) | 213 / 369 px | 8 / 45 px | **0 px** |
| 팔 이음선 어긋남 (평균 / 최대) | 10 / 20 px | 2 / 6 px | **0 px** |
| 겹친 픽셀 | 40 | 88 | **0** |
| 완전한 좌우 대칭, 손가락·발가락 순서 | 안 됨 | 됨 | 됨 |
| 각도 늘어남 (1.000이면 없음) | 1.024 | 1.024 | 1.057 |

*이음선 어긋남*은 조각이 시트에 놓인 그대로, 절개선 양쪽이 텍스처에서 떨어져 있는 거리입니다. 대부분은 조각이 기울어서 생기므로 바로 세우기(Mio3 UV의 Orient World)만으로 크게 줄어듭니다. 나머지 어긋남과 겹침은 이 프로젝트에서 만든 `relax_seam`이 없앱니다. 그 대신 각도 늘어남이 조금 커지고, 픽셀 밀도는 더 고르게 됩니다.

몸 모델은 저장소에 넣지 않았습니다. 함께 넣은 마네킹으로 같은 측정을 해 볼 수 있습니다.

```sh
python examples/stages.py figure.blend recipes/figure.json
```

| 마네킹, 4096 | Blender만 | 세우기만 | 레시피 전체 |
|---|---:|---:|---:|
| 다리 이음선 어긋남 (평균 / 최대) | 143 / 212 px | 1.6 / 5.2 px | **0 px** |
| 등 이음선 어긋남 (평균 / 최대) | 333 / 479 px | 34 / 231 px | **0 px** |
| 픽셀 밀도 (표면의 5%~95%) | 82~117% | 82~117% | 90~109% |
| 각도 늘어남 | 1.034 | 1.034 | 1.054 |

## 원본과 같은 결과인지

옮긴 도구를 하나씩 원본과 나란히, 같은 메시와 같은 선택으로 돌려 모든 UV 점을 비교했습니다.

<!-- parity -->
| | |
|---|---:|
| 비교한 도구 | 41개 가운데 41개 |
| 비교 횟수 (도구, 옵션, 메시) | 294 |
| 결과가 같음 | **291** |
| 다름. 원본도 실행할 때마다 달라지는 경우 | 3 |
| 그 밖에 다름 | 0 |
| 같다고 본 경우의 가장 큰 UV 차이 | 1e-06 |

남은 3건은 높이가 똑같은 왼쪽 다리와 오른쪽 다리처럼 순위가 같은 조각을 늘어놓는 경우입니다. 원본은 순서가 그때그때 바뀌고, 옮긴 도구는 항상 같은 순서를 냅니다. 순위가 겹치지 않는 비대칭 시험 메시에서는 모두 일치합니다. 도구별 결과: [docs/parity.md](docs/parity.md)
<!-- /parity -->

직접 확인하려면 애드온 폴더를 지정하세요: `blender -b --factory-startup --python tests/parity.py -- path/to/mio3_uv`

화면에 표시만 하는 기능인 체커 맵, 여백 미리보기, UV Mesh, 선택 동기화 자동 전환은 옮기지 않았습니다.

## 문서

[SKILL.md](SKILL.md) 에이전트의 작업 방법 · [이음선 위치](references/seams.md) · [도구](references/tools.md) · [선택하기](references/selection.md) · [Python](references/python.md) · [레시피](recipes)

## 라이선스와 출처

GPL-3.0-or-later입니다([LICENSE](LICENSE)). 옮긴 도구는 [Mio](https://github.com/mio3io) 님이 만든 것이며(Copyright 2025), 바꾼 내용은 [NOTICE.md](NOTICE.md)에 적었습니다. Blender에서 손으로 UV를 편집한다면 [원본 애드온](https://extensions.blender.org/add-ons/mio3-uv/)을 쓰세요. 이 저장소는 비공식 이식판이며 원작자가 만들거나 보증한 것이 아닙니다.

이 도구로 만든 모델, UV, 텍스처에는 라이선스가 적용되지 않습니다. 코드에만 적용됩니다.
