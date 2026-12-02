# 작업 규칙

이 저장소에서 개발하는 사람과 코딩 에이전트가 따르는 규칙입니다.

## 읽는 순서

1. [docs/DESIGN.md](docs/DESIGN.md): 유일한 설계 기준
2. [docs/ui/mockup.html](docs/ui/mockup.html): 화면 시안
3. [docs/PROGRESS.md](docs/PROGRESS.md): 현재 상태와 다음 작업
4. [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md): 개발 환경, 테스트, 엔진 구조

## 범위

- DESIGN.md 2장에 있는 기능만 만듭니다.
- 입력은 사용자가 직접 넣는 CMYK 숫자·레이아웃 설정·파일 이름, 그리고 다시 열기로 읽는 이 앱의 매니페스트 JSON뿐입니다. 출력은 PDF와 매니페스트 JSON뿐입니다.
- 범위가 애매하면 구현하지 말고 PROGRESS.md의 열린 질문에 적습니다.
- DESIGN.md의 "확정"은 반드시 지킵니다. "제안"을 바꾸면 PR 설명과 PROGRESS.md에 이유를 적습니다.

## 꼭 지킬 원칙

- 모든 CMYK 값은 0~100 정수입니다. 소수 입력은 반올림하지 않고 오류로 거부합니다.
- 한 PDF는 정확히 한 페이지입니다. 넘치면 단일 페이지 PDF 여러 개로 나눕니다.
- 패치는 DeviceCMYK 벡터로 저장하고, 출력 후 저장값을 다시 읽어 검사합니다.
- 기존 파일을 덮어쓰지 않습니다.
- 미리보기와 PDF는 엔진의 같은 레이아웃 데이터를 씁니다. 엔진은 GUI 라이브러리에 의존하지 않습니다.
- 경고를 지우거나 검사를 약화해서 테스트를 통과시키지 않습니다.

## 작업 방식

- README.md(영문)와 README.ko.md(한글)는 앱 사용자를 위한 소개 페이지입니다. 두 파일의 내용을 함께 고칩니다. 개발 방법과 엔진 설명은 docs/DEVELOPMENT.md에 둡니다.

- 기준 브랜치는 `main`입니다. 작업은 새 브랜치에서 하고 PR로 올립니다. 강제 푸시하지 않습니다.
- Python 3.12 기준이며, 의존성 버전은 고정합니다.
- 작업을 마치면 PROGRESS.md에 실행한 검사와 결과(통과·실패·건너뜀), 확인한 환경, 남은 한계, 다음 행동을 기록합니다.
- 자동 검사 결과와 실물 확인 결과를 구분합니다. Linux에서 확인한 결과를 Windows나 인쇄 결과의 확인으로 적지 않습니다.
- 설계를 바꾸면 DESIGN.md도 함께 고칩니다.

## 검사와 CI

- 검사는 `python scripts/check.py`로 합니다. 고친 파일 경로를 넘기면 관련 테스트만 돌립니다(예: `python scripts/check.py color_patch_maker/engine/pdf.py`). 전체 테스트는 CI가 합니다. 성공하면 한 줄, 실패하면 `파일:라인`과 오류만 나옵니다.
- push한 뒤에는 `python scripts/ci_status.py`로 CI 결과를 확인합니다. 진행 중이면 잠시 기다렸다가 최대 3번까지만 다시 확인하고, 그래도 끝나지 않으면 사용자에게 넘깁니다. 방금 push한 커밋의 실행이 아직 목록에 없으면 확인 횟수에 세지 않습니다.
- PR을 병합하기 전에는 마지막 커밋의 CI 결과를 반드시 확인합니다. 확인하지 못했으면 병합을 보류하고 사용자에게 알립니다. PR에서 돌지 않는 Windows 빌드 job은 병합 후 `main`에서 결과를 확인합니다.
- PR 병합은 사용자가 대화에서 그 PR을 명시적으로 승인했을 때만 합니다. 리뷰 승인, CI 통과, 다른 PR에 대한 이전 승인은 허가가 아닙니다.
- `main`에 직접 push하지 않습니다(훅이 막습니다). 빌드 결과(`.venv`, `build`, `dist`, `release`)는 읽지 않습니다. 권한으로 막힌 파일을 우회해서 읽지 않습니다.
- Actions 사용량: Windows 테스트는 PR마다, Windows 빌드는 `main` push·수동 실행·릴리스 태그에서만 돌립니다. 아티팩트는 수동 실행과 릴리스 job 사이 전달에서만 올리고 `retention-days: 1`을 적습니다. 결과 요약은 `$GITHUB_STEP_SUMMARY`에 남깁니다. 워크플로를 고칠 때도 이 규칙을 따릅니다.
- 배포는 GitHub Releases로 합니다. `pyproject.toml`의 version을 올린 PR을 병합한 뒤 `v<버전>` 태그를 push하면 `release.yml`이 빌드·검사 후 릴리스를 만듭니다. 태그 push와 릴리스는 사용자가 요청했을 때만 합니다. 배포 ZIP은 저장소에 커밋하지 않습니다(검사 명령이 `*.zip`, `*.exe` 커밋을 막습니다).
