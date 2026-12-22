# 개발 안내

Color Patch Maker를 소스에서 실행하고 테스트하는 방법, 엔진 구조를 정리합니다. 작업 규칙은 [AGENTS.md](../AGENTS.md), 설계 기준은 [DESIGN.md](DESIGN.md), Windows 실행 파일 빌드는 [BUILD_WINDOWS.md](BUILD_WINDOWS.md)를 따릅니다.

## 개발 환경

Python 3.12에서 저장소 루트 기준으로 실행합니다.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m pip install --no-deps -e .
QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q
```

평소 검사는 조용한 검사 명령으로 합니다. 성공하면 한 줄, 실패하면 `파일:라인`과 오류만 보입니다(최대 20개).

```sh
.venv/bin/python scripts/check.py                                  # 전체 (CI와 같음)
.venv/bin/python scripts/check.py color_patch_maker/engine/pdf.py  # 관련 테스트만
.venv/bin/python scripts/ci_status.py                              # 현재 브랜치의 최근 CI 결과
```

- `scripts/check.py`: 배포 파일(`*.zip`, `*.exe`)이 커밋되어 있으면 실패하고, 이어서 offscreen pytest를 돌립니다. 경로를 주면 그 모듈 이름이 나오는 테스트 파일만 고릅니다. GUI 모듈과 GUI가 가져다 쓰는 엔진 모듈은 창 전체를 띄우는 GUI 테스트도 함께 고릅니다. 아무 테스트도 이름을 대지 않는 코드·설정 파일이면 전체를 돌리고, 문서만 넘기면 테스트를 건너뜁니다. `--ci`는 결과를 Actions의 Job summary에도 남깁니다. 포맷·lint·타입 검사 도구는 아직 쓰지 않습니다.
- `scripts/ci_status.py`: `gh api`(REST)로 현재 브랜치의 최근 워크플로 실행 1건을 봅니다. 진행 중·성공이면 한 줄, 실패면 실패한 job마다 검사 단계 출력만 최대 40줄 보여 줍니다. `gh`를 쓸 수 없으면 Job summary를 붙여 달라는 한 줄을 출력합니다.

Windows에서는 `.venv/bin/` 대신 `.venv/Scripts/`를 사용합니다.

## 실행

```sh
# 데스크톱 화면
.venv/bin/python -m color_patch_maker.gui
```

- PDF마다 같은 이름의 JSON 매니페스트를 저장하고, 기존 이름과 충돌하면 묶음 전체에 `_v2` 등을 붙입니다.
- GUI 설정(저장 폴더, 공통 레이아웃, 사용자 템플릿)은 Qt의 사용자별 설정 위치에 저장됩니다. CMYK와 방식별 입력은 저장하지 않습니다.

## 엔진

엔진(`color_patch_maker/engine/`)은 GUI 라이브러리에 의존하지 않습니다. GUI는 엔진 결과를 표시하고 출력합니다. 명령줄 프로그램은 2-8에서 삭제했습니다(DESIGN.md D-07).

| 함수 | 역할 |
| --- | --- |
| `template_names()` | 기본 제공 내부 식별자 목록(default, card)을 반환합니다. |
| `template_label(id, language="ko")` | 문구 사전에서 표시 이름을 반환합니다. 한국어와 영어를 지원합니다. |
| `template_id(name)` | default/card 또는 기존 한국어 표시 이름을 내부 식별자로 바꿉니다(이전 설정 호환). |
| `template_values(name)` | 기본 제공 레이아웃 사본을 반환합니다. default/card 별칭도 받으며 값은 engine/templates.py 한 곳에 정의합니다. |
| `validate_template(values)` | 색·방식 입력 없이 기존 layout()의 1×1 검사로 레이아웃을 검증하고 정규화합니다. 실제 입력의 라벨·칸 수 제약은 layout()이 별도로 검사합니다. |
| `layout(mode, **입력, labels=True)` | PDF를 쓰지 않고 장 목록과 패치 ID·정수 CMYK·라벨·mm 사각형을 반환합니다. 좌표 원점은 용지 왼쪽 아래입니다. `labels=False`이면 라벨 공간(`LABEL_SPACE_MM`, 6mm)과 4.5pt 검사가 빠지고 패치에 `label`·`label_font_pt` 키가 없습니다. `settings['labels']`에 값이 남습니다. `mode`는 `grid`·`ramp`·`chroma`·`strength`(`engine.MODES`)이고, 방식별 숫자 입력은 `engine.MODE_INPUTS`에 있습니다. 채도·농도 값 계산은 `engine.scaled(mode, cmyk, percent)`입니다(DESIGN.md 3.7). |
| `engine.work.read_work(path)` | 출력한 매니페스트(schema 1~4)를 읽어 `mode`, `layout()` 인자, 장 번호, 다시 계산한 배치가 매니페스트와 같은지(`matches`)를 반환합니다. 값은 `layout()`의 같은 검사를 거치며 파일은 바꾸지 않습니다. 실패는 `work.*` 또는 기존 입력 오류 코드의 EngineError입니다. schema 1·2는 라벨 표시로 읽습니다. |
| `input_errors(mode, **입력)` | 기존 검사 규칙으로 칸별 EngineError 객체를 반환합니다(예: `cmyk.0`, `paper.0`, `cols`). 여러 칸에 걸친 레이아웃 오류는 `layout()`이 보고합니다. |
| `patch_label(patch)` | CMYK 한 줄과 기준색/시작/끝 표시를 반환합니다. 패치 ID는 인쇄하지 않습니다. |
| `file_name(value)` | 사용자 파일 이름을 검사해 기본 이름(끝의 `.pdf` 제거)을 돌려줍니다. 빈 값·None은 자동 이름(None)입니다. 금지 문자·제어 문자, 앞뒤 공백, 끝의 점, Windows 예약 이름, 100자 초과는 `name.*` EngineError로 거부하고 고쳐 쓰지 않습니다. |
| `output_names(document, name=None)` | 충돌 처리 전 PDF 이름 목록을 반환합니다. `name`이 있으면 자동 이름 대신 씁니다. |
| `engine.pdf.export(document, out_dir, name=None)` | PDF와 매니페스트를 만들고 즉시 역검사합니다. 이름이 잘못되면 폴더를 만들기 전에 멈춥니다. 실패하면 그 실행에서 만든 파일만 정리합니다. 확장자는 이름 뒤에 붙이므로 `v1.2` 같은 점 있는 이름도 그대로 씁니다. |
| `engine.pdf.preview_paths(document, out_dir, name=None)` | 파일을 쓰지 않고 충돌을 반영한 PDF·JSON 경로를 반환합니다. 경로를 예약하지 않으므로 실제 이름은 `export()` 반환값을 따릅니다. |
| `engine.pdf.verify(pdf, manifest)` | 이 도구가 만든 PDF와 매니페스트 쌍의 저장값·좌표·용지 치수를 검사합니다. |

## 화면 검사와 캡처

```sh
QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest tests/test_gui.py tests/test_gui_connect.py tests/test_gui_output.py -q
QT_QPA_PLATFORM=offscreen .venv/bin/python scripts/capture_gui.py --language ko
QT_QPA_PLATFORM=offscreen .venv/bin/python scripts/capture_gui.py --language en
```

캡처는 한국어 `docs/ui/screens/`, 영어 `docs/ui/screens/en/`에 각각 28장(1024×720·1600×900, 격자·보간·채도·농도 및 상태별 화면)씩 저장됩니다.

## 실행 파일 설정 점검 (Linux)

Windows 실행 파일은 Windows에서만 만들 수 있습니다. 아래 명령은 Linux에서 빌드 설정이 깨지지 않았는지만 확인합니다.

```sh
.venv/bin/python -m PyInstaller --noconfirm --clean ColorPatchMaker.spec
QT_QPA_PLATFORM=offscreen CPM_OFFSCREEN_SMOKE_SETTINGS="$(mktemp -d)" ./dist/ColorPatchMaker/ColorPatchMaker
QT_QPA_PLATFORM=offscreen CPM_OFFSCREEN_SMOKE_SETTINGS="$(mktemp -d)" CPM_OFFSCREEN_SMOKE_OUTPUT="$(mktemp -d)/out" ./dist/ColorPatchMaker/ColorPatchMaker
```

두 명령 모두 offscreen과 임시 설정에서만 동작하는 패키징 검사입니다. 첫 명령은 GUI를 열고 500ms 뒤 정상 종료합니다. 둘째 명령은 실행 파일에 묶인 엔진으로 격자·보간·50mm 분할 PDF를 `CPM_OFFSCREEN_SMOKE_OUTPUT`에 만들어 역검사하고, 소수 CMYK(`40.5`, `40.0`) 거부를 확인한 뒤 `result.json`을 남기고 종료 코드 0(통과) 또는 2(실패)로 끝납니다. Windows의 `scripts/check_windows.ps1`이 이 검사를 씁니다. 일반 실행에서는 동작하지 않습니다.

## 아이콘

`color_patch_maker/gui/resources/app.ico`(16~256px)를 실행 파일과 GUI 창에 씁니다. README에 쓰는 이미지는 `docs/assets/icon.png`입니다. 아이콘을 바꿀 때는 두 파일을 함께 교체합니다.

기본 제공 이름·별칭과 상태 표시용 "사용자 설정"은 사용자 템플릿 이름으로 쓸 수 없습니다. 사용자 템플릿은 QSettings의 `layout_templates` JSON 사전에 레이아웃 키만 저장합니다. 손상된 항목은 개별적으로 건너뛰고 알립니다. GUI는 숫자 값이 같은 템플릿을 표시하며 같은 값을 가진 이름이 여럿이면 현재 선택을 우선하고, 그 다음 기본 제공·저장 순서로 고릅니다.


## 출력 형식과 역검사

여백 안쪽 전체를 패치·6mm 라벨 영역에 사용하며 헤더 공간은 없습니다. `page_header()`는 제거했습니다. 라벨에는 CMYK와 기준색 ` *`·시작 ` >`·끝 ` <`만 표시하고 ID·장 번호는 매니페스트와 GUI에 남깁니다. 글꼴은 Helvetica이며 엔진이 패치 폭에 맞춰 최대 7pt에서 `MIN_LABEL_PT`(4.5pt)까지 줄입니다. GUI는 엔진의 `label`과 `label_font_pt`를 그대로 사용합니다.

새 매니페스트는 **schema_version 2**입니다. 키 구조는 같지만 라벨 문구·허용 크기·헤더 유무의 출력 계약이 바뀌어 이전 출력과 구분합니다. 버전 2의 verify는 PDF 전체 텍스트의 순서·개수가 매니페스트 및 CMYK로부터 만든 라벨과 같은지 검사하므로 추가 헤더·빠진 중복 라벨도 거부합니다. Helvetica 글꼴, 폭에 맞춘 글자 크기, 폭 초과, 라벨 위치·검정색도 확인합니다. 기존 DeviceCMYK 패치 값·좌표·용지·단일 페이지 검사도 유지합니다.

버전 1의 기존 PDF/매니페스트는 기존 검사를 유지하여 계속 확인할 수 있습니다. 새 출력은 **schema_version 3**이며 버전 2에 `auto_name`(자동 파일명, 2-9)과 `settings.labels`(라벨 표시, 2-10)를 더했습니다. 라벨 표시일 때 버전 2·3은 같은 라벨 검사를 씁니다. `settings.labels`가 false이면 역검사는 텍스트 표시 연산(`Tj`)이 하나도 없고 매니페스트 패치에 라벨 정보가 없는지 확인합니다. ReportLab은 글자가 없어도 빈 `BT/Tf/TL/ET` 머리를 쓰므로 이것은 허용합니다. 알 수 없는 버전은 거부합니다. `tests/fixtures/export_golden.json`의 해시는 버전 2 기준이며, 테스트는 버전 3 매니페스트에서 `auto_name`과 `settings.labels`(true)를 빼고 버전 번호를 2로 바꾼 내용이 그 해시와 같은지 확인합니다. 카드 템플릿은 85.6×54mm, 여백 2mm, 간격 1mm, 패치 18mm입니다.

새 출력은 **schema_version 4**입니다(2-11). 버전 3에 채도·농도 방식(`settings.mode`가 `chroma`·`strength`, `settings.steps`, 패치 `percent`·`raw`·`clamped`)을 더했습니다. 출력 계약(라벨·글꼴·위치)은 버전 3과 같아 역검사도 같습니다. 작업 열기는 버전 3 이하에 채도·농도가 적혀 있으면 `work.format`으로 거부합니다. 골든 해시 비교는 버전 4 매니페스트에서 같은 방법으로 버전 2 내용을 만들어 확인합니다.


## 문구 사전과 오류·경고 (2-6·2-7)

사용자 문구는 `engine/messages.py`의 `KO`·`EN` 사전에 있습니다. `CATALOGS`의 `ko`·`en`은 각각 **157개 키**입니다(2-8에서 명령줄 문구 2개 삭제, 2-9에서 파일 이름 문구 7개, 2-10에서 라벨·메뉴·작업 열기 문구 17개, 2-11에서 채도·농도 문구 12개 추가). 두 언어의 키와 문장 인자가 정확히 같습니다. `t(key, language='ko', **values)`로 완성된 문장 틀에 값을 채웁니다. 없는 키·언어, 누락되거나 불필요한 인자는 KeyError로 즉시 드러납니다. 문장 일부를 붙이지 않고 범위 상한 유무 등은 별도 문장 틀로 둡니다. GUI 생성·갱신·대화 상자가 같은 함수를 사용합니다.

- `EngineError(ValueError)`: `code`(사전 키), `target`(입력/검사 대상), `value`(문제가 된 값), `values`(문장 인자)를 가집니다. `str(error)`는 기존 한국어 문장이며 `error.render(language)`로 언어를 명시할 수 있습니다.
- `Message`: `code`, `values`를 담고 `render(language)`로 경고·안내를 표시합니다. layout()의 고정 경고는 Message 목록이며 GUI의 분할 안내도 같은 구조입니다.
- `input_errors()`는 칸 이름을 키로, EngineError를 값으로 반환합니다. target도 `cmyk.0` 같은 칸 키로 지정합니다. GUI는 `.render(window.language)`를 표시하고 CMYK 오류 칸에는 기존 짧은 문구를 씁니다.

```python
from color_patch_maker.engine.messages import t, EngineError

text = t('preview.page', current=1, total=8)
error = EngineError('input.integer', target='cmyk.0', value='40.5', name='C')
assert str(error) == error.render('ko')
```

템플릿 콤보 항목 데이터는 기본 제공의 경우 `default`·`card`, 사용자는 `user:<원래 이름>`, 사용자 설정 상태는 None입니다. 표시 이름으로 선택·일치·삭제·되돌리기를 판단하지 않습니다. 새 이름의 예약 목록은 사용자 설정, Custom, 기본, 카드, Default, Card, default, card입니다. 설정 저장 형식(레이아웃 칸과 사용자 템플릿 JSON 사전)은 변경하지 않습니다. 이전에 저장할 수 있었던 Default/Card/Custom 이름은 불러오기에서 보존하며 새 저장은 거부합니다. 이름과 템플릿 값은 번역하지 않습니다. 복원한 Default/Card/Custom은 화면에서만 ` (saved)` 또는 ` (저장)`를 붙여 기본 제공 항목과 구별합니다. 선택·삭제는 원래 사용자 식별자를 사용합니다.

테스트는 사전 밖의 한글 문자열 리터럴(주석·docstring 제외), 키 사용 집합과 인자, 변경 전 오류 문장, 출력 매니페스트 해시, 이전 설정 복원을 검사합니다. `tests/fixtures/messages_ko.json`은 2-6 이전 main(`6f4b90b`)에서 얻은 기대값입니다. 한국어 오류 기대값은 `이상로` → `이상으로`만 수정했습니다. `tests/fixtures/export_golden.json`은 2-8에서 삭제한 명령줄 스냅샷(`cli_en.json`)의 매니페스트 해시 3사례를 엔진 입력으로 옮긴 것입니다. 값은 바꾸지 않았습니다.

### 언어 결정과 설정

`gui/language.py`의 `resolve_language(preference, locale_name)`은 저장된 `ko`·`en`을 우선하고, `auto`이면 `QLocale.system().name()`의 언어가 한국어일 때만 `ko`, 나머지는 `en`을 반환합니다. 테스트에서는 로케일 문자열을 주입합니다. QSettings 키 `language`의 기본값은 `auto`이며 알 수 없는 값도 `auto`로 처리합니다.

MainWindow는 위젯을 만들기 전에 언어를 결정하고 `translator(language)`를 `window.t`로 묶어 생성·갱신·대화 상자에 전달합니다. 엔진 객체에는 언어 상태를 저장하지 않습니다. 언어 선택은 즉시 저장하지만 **다음 실행부터 적용**합니다. 실행 중 문구 일부만 바뀌는 일을 피하고 입력·선택·출력 상태를 유지하기 위한 설계 제안 그대로의 동작입니다. 한국어·English 항목은 각 언어의 고유 이름으로 표시합니다.

앱의 템플릿 대화 상자 버튼은 사전으로 표시합니다. 운영체제가 제공하는 폴더 선택 창과 파일 탐색기의 문구는 운영체제 설정을 따릅니다. 실제 Windows 대화 상자와 글꼴 배치는 수동 확인이 필요합니다. 한국어 캡처는 `docs/ui/screens/`, 영어는 `docs/ui/screens/en/`에 저장합니다.

## 메뉴 바와 작업 열기 (2-10)

창 맨 위는 `QMainWindow.menuBar()`입니다. "파일" 메뉴에 `open_work_action`("작업 열기…", 표준 열기 단축키)이 있고, 메뉴 바 오른쪽 모서리 위젯에 용지 정보(`paper_info`)와 언어 선택 상자를 둡니다. 예전 제목 줄을 대신하므로 언어 선택 상자의 고정 높이(15px)는 없앴습니다.

`gui/work.py`의 `WorkController.open(path=None)`은 파일 선택 → `read_work()` → (실패하면 알림만, 입력 유지) → 확인 창 → 적용 순서입니다. 적용할 때는 열린 방식의 입력, 공통 레이아웃, 라벨 체크 상자, 탭을 신호를 막고 채운 뒤 `refresh()`를 한 번 부르고 장을 옮깁니다. 다른 탭 입력과 저장 폴더는 그대로 두고 파일 이름 칸은 비웁니다. 같은 이름의 PDF가 있으면 그 자리에서 `verify()`합니다. PDF 생성 중에는 메뉴 항목이 잠깁니다.

레이아웃의 "패치 라벨 표시" 체크 상자(`layout_labels`)는 QSettings `layout_labels`(`true`/`false`)로 저장·복원하고, 사용자 템플릿 JSON에도 `labels`로 들어갑니다. `labels`가 없는 이전 템플릿은 라벨 표시로 읽습니다.

## CI

`.github/workflows/ci.yml`은 `main` 푸시, 모든 PR, 수동 실행(workflow_dispatch)에서 돈다. 문서만 바뀐 변경(`**/*.md`, `docs/**`)은 건너뛴다. Action 버전은 `git ls-remote --tags`로 확인한 최신 메이저(v7)를 쓴다.

| 작업 | 환경 | 내용 |
| --- | --- | --- |
| Tests | ubuntu-24.04, windows-2022, Python 3.12 x64 | `requirements-dev.txt` 고정 의존성 설치, `pip check`, `python scripts/check.py --ci`. Linux는 Qt 런타임 라이브러리와 DejaVu·Noto CJK 글꼴을 설치한다. |
| Windows build and output check | windows-2022, `main` push와 수동 실행만 | 테스트 통과 뒤 `ColorPatchMaker.spec`으로 빌드, 결과 파일(EXE·`qwindows.dll`·아이콘) 확인, `scripts/check_windows.ps1`로 실행 파일 출력 확인. `scripts/package_windows.ps1`로 `release/ColorPatchMaker-<버전>-windows-x64.zip`을 만들고, 그 압축을 푼 실행 파일로 출력 확인을 한 번 더 하며, 같은 버전 압축 파일을 다시 만들려 하면 거부되는지 확인한다. 압축 파일은 수동 실행(workflow_dispatch)에서만 아티팩트 `ColorPatchMaker-windows-<커밋>`으로 올리고 1일 보관한다. |

`.github/workflows/release.yml`은 `v*` 태그 push에서 돈다. 태그가 `v` + `pyproject.toml` 버전과 같은지 확인하고, Windows에서 `check.py --ci` → 빌드 → `check_windows.ps1` → `package_windows.ps1` → 압축을 푼 실행 파일로 `check_windows.ps1`을 거친 뒤, 별도 job(`contents: write`)이 GitHub Release를 만들고 ZIP을 붙인다. 이미 있는 릴리스는 바꾸지 않는다. 이 워크플로나 `package_windows.ps1`을 바꾸는 PR에서는 게시 없이 같은 빌드를 시험 실행한다. 두 job 사이 ZIP 전달용 아티팩트는 1일 보관한다.

CI 결과는 자동 검사다. Windows 화면·폴더 선택 창·배율·실물 인쇄 확인을 대신하지 않으며, PROGRESS.md에는 둘을 나눠 적는다. 배포 ZIP은 지금처럼 BUILD_WINDOWS.md 절차로 만든다(아티팩트는 확인용).

## Claude Code 설정 (groundwork)

[groundwork](https://github.com/steves460ng/groundwork) 스킬로 세팅했습니다. 다시 실행하려면 `/groundwork`를 씁니다(`.claude/skills/groundwork/`).

- `.claude/settings.json`: `.venv`·`.venv-build`·`build`·`dist`·`release`·`*.egg-info` 읽기 차단(`permissions.deny`). PR 병합 명령은 실행할 때마다 확인을 받습니다(`permissions.ask`).
- `.claude/hooks/guard_bash.py` (PreToolUse, Bash): `main`으로의 `git push`와 위 폴더를 `cat`·`head`·`tail`·`less`·`more`로 읽는 것을 막고(종료 코드 2) 대신 쓸 방법을 알립니다. pytest 직접 실행은 막지 않습니다. 훅은 `python3`으로 실행합니다.
- 포맷 훅은 두지 않았습니다(포맷 도구가 없음).
- `/generate-tests <경로>`: 테스트가 없는 코드의 테스트를 만들고 `python scripts/check.py <테스트 파일>`로 확인합니다(`.claude/commands/generate-tests.md`, `.claude/agents/test-writer.md`). 자동 제안 스킬은 넣지 않았습니다. 출처는 `.claude/THIRD_PARTY_NOTICES.md`.
- 인수인계는 따로 작업 노트를 두지 않고 기존 `docs/PROGRESS.md`를 씁니다.

