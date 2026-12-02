# Color Patch Maker 작업 인수인계

기준: 2026-11-09, 다국어 배포본 교체 직후. 앱 코드는 `main` `4b9547f`(PR #28)와 같다. 열린 PR 없음.

## 목표와 범위

- 사용자가 정한 규칙(두 채널 격자, 시작·끝 보간)으로 CMYK 패치를 만들어 인쇄용 PDF로 출력하는 Windows 데스크톱 도구(GUI)와 CLI. 작업자는 인쇄물을 실물 견본과 비교해 가장 가까운 CMYK 값을 고른다.
- 기준 문서는 `docs/DESIGN.md` 하나다. 진행 상태와 검증 결과는 `docs/PROGRESS.md`에서만 관리한다.
- 설계 단계 2-1~2-7은 모두 구현됐다. 남은 것: Windows 영어 화면 확인, 4단계 현장 사이클, 리뷰에서 나온 다듬기.

## 작업 방식과 제약

- 역할 분담: 구현은 코딩 에이전트(Codex)가 지시문을 받아 PR로 올린다. 설계·문서·리뷰·병합 판단은 기획 담당(Claude)이 맡는다. 기획 담당은 명시적 지시가 없으면 코드를 쓰거나 고치지 않는다. 사용자는 방향 결정, Windows 빌드·실행 확인, 인쇄 현장 확인, 배포를 맡는다.
- 저장소 규칙은 `AGENTS.md`를 따른다. 핵심: DESIGN.md 2장에 있는 기능만 만든다, `main`에 직접 푸시하지 않는다, 강제 푸시하지 않는다, 끝낸 작업은 PROGRESS.md에 검사 결과와 함께 기록한다.
- 제품 규칙과 설계는 바꿀 수 있다. 바꿀 때는 DESIGN.md를 먼저 고치고(문서 PR) 그다음 구현 지시문을 쓴다. 큰 기능은 구조 정리(화면 변화 없음)와 기능 추가로 나눈다(예: 2-6 → 2-7).
- 문서 변경도 브랜치 → PR → squash 병합으로 처리한다. 병합된 head 브랜치는 자동 삭제된다.
- 코덱스 PR은 저장소 소유자 계정으로 올라와서 GitHub이 "Request changes" 리뷰를 막는다. 수정 요청은 일반 리뷰 댓글(줄 댓글 포함)로 남긴다.
- 사용자 지시 용어: "검토해"는 보고만, "병합해"·"문제없으면 병합해"는 확인 후 병합까지.
- 코덱스 지시문은 코드 블록 하나로 준다. 브랜치 이름, 먼저 읽을 문서, 범위, 테스트, 작업 규칙, PR 설명에 적을 것을 넣는다.
- GitHub Actions CI(`.github/workflows/ci.yml`)가 PR과 `main` 푸시마다 Ubuntu·Windows에서 `scripts/check.py`(전체 테스트)를 돌린다. Windows 실행 파일 빌드와 `check_windows.ps1` 출력 확인은 `main` 푸시와 수동 실행에서만 한다. CI 결과는 `scripts/ci_status.py`로 본다. groundwork 세팅(2026-12-02): 검사 명령, `.claude/settings.json`·훅, AGENTS.md의 CI·병합 규칙. 버전 번호를 넣은 배포 압축 파일(`ColorPatchMaker-<버전>-windows-x64.zip`, 버전은 `pyproject.toml`)을 만든다. 아티팩트는 수동 실행 때만 1일 보관한다. 로컬 `build_windows.ps1`도 같은 압축 파일을 `release\`에 만든다. 배포할 때마다 버전을 올린다. CI는 실제 Windows 화면·대화 상자·인쇄 확인을 대신하지 않는다.
- `README.md`(영문)와 `README.ko.md`(한글)는 앱 사용자용 소개 페이지이며 함께 고친다. 개발 내용은 `docs/DEVELOPMENT.md`에 둔다.
- 설계 문서에는 만들 기능만 적는다. 만들지 않을 기능의 이름이나 "제외" 목록을 쓰지 않는다(에이전트가 그 단어를 따라 만드는 일을 막기 위함).
- 이 파일은 내부 인수인계용이다. README나 다른 문서에서 링크하지 않는다.

## 확정된 결정 (DESIGN.md 7장 D-01~D-13 요약)

- CMYK 값은 0~100 정수만 쓴다. 소수 입력은 반올림하지 않고 오류. 이유: 인쇄기가 정수값만 출력.
- 한 PDF는 정확히 한 페이지. 넘치면 단일 페이지 PDF 여러 개(`_01`, `_02`). 이유: RIP가 페이지를 인식하지 못함. 기존 파일은 덮어쓰지 않고 `_v2`.
- 격자: 범위를 넘으면 0/100으로 고정하고 경고하며, 같은 값 패치도 그대로 출력. 짝수 배열의 기준색은 가운데 좌측·상단.
- 보간: 패치 수 기준, 시작·끝 포함, 정수 반올림(0.5 올림), 중복 허용.
- GUI와 CLI는 같은 엔진을 쓴다. 미리보기와 PDF는 엔진 `layout()`의 같은 데이터를 쓴다. 엔진은 Qt에 의존하지 않는다.
- GUI: PC 가로 2단 구성. 왼쪽 보조 패널(고정 방식 탭, 스크롤 본문, 고정 하단), 오른쪽 미리보기. Enter 키로 PDF를 만들지 않는다.
- 레이아웃 템플릿: 기본 제공 `default`(305×505, 여백 20, 간격 3, 자동)와 `card`(85.6×54, 여백 2, 간격 1, 패치 18mm, 한 장 4×2=8개). 사용자 템플릿 저장·불러오기·삭제. "기본값으로 되돌리기"는 레이아웃만 되돌림.
- 인쇄물에 헤더 없음. 라벨은 CMYK 값만(예: `C40 M70 Y20 K0`), 기준색 ` *`, 보간 시작 ` >`·끝 ` <`. 패치 ID는 매니페스트와 GUI에만 남김. 라벨 글자 4.5~7pt(최소 4.5pt는 인쇄로 확인해 확정).
- 화면 언어: GUI는 한국어·영어. 기본은 로케일, 언어 설정(자동·한국어·English)이 우선하고 다음 실행부터 적용. CLI 메시지는 영어만. 템플릿 표시 이름은 기본·카드 / Default·Card, 내부 식별자는 `default`·`card`. 문구는 `engine/messages.py` 사전에서만 만든다.
- 실행 파일 두 개(`cpm.exe` 콘솔, `ColorPatchMaker.exe` 창), 폴더째 배포(onedir). 앱 아이콘 `color_patch_maker/gui/resources/app.ico`.

## 완료된 작업과 근거

| 단계 | 상태 | 근거 |
| --- | --- | --- |
| 1. 엔진·CLI | 완료 | PR #1 |
| 2-1~2-3. GUI 배치·연결·출력 | 완료 | PR #2, #3, #5, #6 |
| 2-4. 레이아웃 템플릿 | 완료 | 설계 PR #14·#15, 구현 PR #16 |
| 2-5. 출력 정리 | 완료 | 설계 PR #17, 구현 PR #18 |
| 2-6. 문구 정리 | 완료 | 설계 PR #25, 구현 PR #26 |
| 2-7. 영어 화면 | 완료(Windows 화면 확인 남음) | 설계 PR #25, 구현 PR #27, Windows 테스트 수정 PR #28 |
| Windows 빌드 설정 | 완료 | PR #7·#8, #9(Windows 테스트 인코딩·경로), #10(아이콘) |
| README 소개 페이지 | 완료 | PR #11~#13, 영문·한글 분리 PR #24 |

- 자동 테스트: `main`(`4b9547f`)에서 817개 통과(Linux, 화면 없는 Qt).
- Windows 실제 확인(사용자 PC, 2026-11-09): `4b9547f`로 `build_windows.ps1` 빌드 성공(테스트 817개 통과), `check_windows.ps1` 통과, CLI 오류 메시지 영어 확인. 그 전 `24b717d` 빌드에서 Python 없는 PC 실행(`_internal` 필요), 바로가기 실행, 아이콘, 한글 사용자 경로 확인.
- 현장 확인(사용자, 2026-11-09): 4.5pt 라벨은 돋보기가 필요하지만 작업에 문제없음.
- 배포본: 2026-12-02부터 Google Drive 대신 GitHub Releases를 쓴다. `v0.1.0`은 사용자가 직접 올렸다(커밋 `0818ef3`, `ColorPatchMaker-0.1.0-windows-x64.zip`). 다음부터는 `pyproject.toml` 버전을 올리고 `v<버전>` 태그를 push하면 `release.yml`이 빌드·검사 후 릴리스를 만든다. README 내려받기 링크는 `releases/latest`.

## 제안과 가정 (확정 아님)

- 작업실 PC는 Windows로 가정(미확인).
- 카드 출력에서 패치가 왼쪽 위로 붙어 오른쪽 약 7mm, 아래 약 5mm가 비는 배치를 가운데 정렬로 바꿀지 검토 가능(설계 규칙 없음).
- 배포 ZIP은 `dist\ColorPatchMaker\*`와 `dist\cpm\cpm.exe`를 함께 묶는 방식으로 안내했다. `cpm.exe`가 GUI의 `_internal`로 실행되는지는 확인하지 않았다. 안 되면 `dist\cpm` 폴더를 따로 넣는다.

## 열린 질문과 막힌 점

- Windows 확인 남음:
  - 배포 ZIP 안의 `cpm.exe --help` 실행.
  - 영어 화면: English 선택 후 재실행, 입력·레이아웃·폴더 유지, 템플릿 대화 상자 버튼, 1024×720 알림, 한국어로 되돌리기.
  - 언어 선택 상자가 높이 15px 고정이라 125%·150% 배율에서 글자가 잘리는지. 잘리면 다듬기 PR에서 고정 높이를 푼다.
- GUI 수동 확인 미완료(사용자가 더 써 보는 중): 폴더 선택 창, 폴더 열기, 템플릿 이름·덮어쓰기·삭제 대화 상자, 재실행 시 복원, Windows 글꼴에서 알림 영역 가림 여부.
- 현장 사이클(실물 견본 비교 → 패치 선택 → 선택값으로 재생성): 미실시.
- 리뷰에서 나온 미처리 다듬기:
  - 알림 영역 높이가 고정이라 세 줄 이상이면 잘린다.
  - PDF 완료 결과가 0/100 고정 경고를 덮어 가린다(입력을 바꾸면 다시 보임).
  - CLI `--template card --patch-size auto`가 거부된다(`auto`를 받지 못함).
  - CLI가 결과 JSON을 Windows 콘솔 인코딩(CP949)으로 출력해, CP949에 없는 문자가 경로에 있으면 실패할 수 있다.
  - GUI 배포 폴더가 큼(Linux 기준 약 230MB). 쓰지 않는 Qt 모듈을 뺄 여지가 있다.
  - PySide6가 기본 의존성이라 CLI만 설치해도 함께 설치된다.
  - 리뷰 중 로컬에서만 나왔던 영어 문구 후보(병합되지 않음): "Patch gap mm", "Open the output folder in File Explorer.", "label-only layout".
- 병합 후 남은 원격 브랜치(자동 삭제 설정 이전 것): `docs/gui-phase-split`, `feat/gui-layout`, `feat/gui-output`. 지워도 잃는 내용 없음. 이 작업 환경에서는 원격 브랜치 삭제 권한이 없었다.
- 버전은 `pyproject.toml`, 배포본은 `v<버전>` 태그와 GitHub Release로 추적한다.

## 다음 작업 (순서대로)

1. 사용자: Windows 영어 화면 확인, 배포 ZIP의 `cpm.exe` 실행 확인. 결과를 PROGRESS.md와 `docs/BUILD_WINDOWS.md` 확인 표에 기록(문서 PR).
2. 4단계 현장 사이클 진행 후 PROGRESS.md 4장 기록. 여기서 나온 요구로 다음 설계를 정한다.
3. 미처리 다듬기를 묶어 코덱스 지시문으로 작성(작은 PR 단위). 언어 선택 상자 높이는 Windows 확인 결과에 따라 포함.

## 참고 위치 (저장소 `steves460ng/color-patch-maker` 기준)

- `AGENTS.md`: 작업 규칙. 코덱스가 자동으로 읽는다.
- `docs/DESIGN.md`: 유일한 설계 기준(기능, 화면, 구조, 결정, 개발 순서, 수용 기준, 열린 질문).
- `docs/PROGRESS.md`: 단계별 체크리스트, 이력, 단계별 검증 요약. 단계별 상세 기록은 각 PR 설명에 있다.
- `docs/DEVELOPMENT.md`: 개발 환경, 테스트, 엔진 함수, 문구 사전·언어 구조, Linux 빌드 점검.
- `docs/BUILD_WINDOWS.md`: Windows 빌드·확인 절차와 확인 표.
- `docs/ui/mockup.html`: 화면 시안(브라우저로 열기). `docs/ui/screens/`: 한국어 GUI 캡처, `docs/ui/screens/en/`: 영어 캡처.
- `color_patch_maker/engine/messages.py`: 한국어·영어 문구 사전(각 123개 키).
- `cpm.spec`, `ColorPatchMaker.spec`, `scripts/build_windows.ps1`, `scripts/check_windows.ps1`: 빌드 설정과 스크립트.
- PR #1~#28: 단계별 구현·리뷰 기록. 리뷰 댓글은 #1, #2, #6, #27에 있다.

## 쓸 만한 스킬

- grill-me: 카드 가운데 정렬, 현장 사이클에서 나온 새 요구처럼 아직 열려 있는 요구를 좁히는 인터뷰.
- to-question: 작업실 PC 환경, 인쇄기·RIP 설정처럼 인쇄 담당자가 알려줘야 할 사실을 질문지로 만들 때.
