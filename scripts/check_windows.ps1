#requires -Version 5.1
param([string]$App = (Join-Path $PSScriptRoot '..\dist\ColorPatchMaker\ColorPatchMaker.exe'))
$ErrorActionPreference = 'Stop'
$stage = '실행 파일 확인'
$oldPlatform = $env:QT_QPA_PLATFORM
try {
    $exe = (Resolve-Path $App).Path
    $out = Join-Path ([IO.Path]::GetTempPath()) ('cpm-check-' + [guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Path $out | Out-Null
    $settings = Join-Path $out 'settings'
    $results = Join-Path $out 'output'
    New-Item -ItemType Directory -Path $settings | Out-Null
    # The windowed app runs offscreen with temporary settings, writes sample PDFs
    # through its bundled engine, verifies them and exits (0 pass, 2 fail).
    $stage = 'GUI 실행 파일 출력·역검사'
    $env:QT_QPA_PLATFORM = 'offscreen'
    $env:CPM_OFFSCREEN_SMOKE_SETTINGS = $settings
    $env:CPM_OFFSCREEN_SMOKE_OUTPUT = $results
    $process = Start-Process -FilePath $exe -Wait -PassThru -WindowStyle Hidden
    $resultFile = Join-Path $results 'result.json'
    if (-not (Test-Path $resultFile -PathType Leaf)) { throw "결과 파일이 없습니다(종료 코드 $($process.ExitCode))." }
    $result = Get-Content $resultFile -Raw -Encoding UTF8 | ConvertFrom-Json
    if ($process.ExitCode -ne 0 -or $result.ok -ne $true) { throw "확인 실패(종료 코드 $($process.ExitCode)): $($result.error)" }
    foreach ($mode in @('grid', 'ramp', 'split')) {
        $pdfs = @(Get-ChildItem (Join-Path $results $mode) -Filter '*.pdf')
        if (($mode -ne 'split' -and $pdfs.Count -ne 1) -or ($mode -eq 'split' -and $pdfs.Count -lt 2)) {
            throw "예상하지 못한 PDF 수 [$mode]: $($pdfs.Count)"
        }
        Write-Host "통과: $mode ($($pdfs.Count) PDF, 역검사 통과)"
    }
    if (@($result.rejected).Count -ne 2) { throw '소수 입력 거부 확인 실패' }
    Write-Host '확인 완료: grid/ramp/split 출력·역검사, 소수 입력 2건 거부'
    Write-Host "결과 폴더: $out"
} catch {
    Write-Host "실패 [$stage]: $($_.Exception.Message)" -ForegroundColor Red
    if ($out) { Write-Host "진단 폴더: $out" }
    exit 1
} finally {
    $env:QT_QPA_PLATFORM = $oldPlatform
    Remove-Item Env:CPM_OFFSCREEN_SMOKE_SETTINGS -ErrorAction SilentlyContinue
    Remove-Item Env:CPM_OFFSCREEN_SMOKE_OUTPUT -ErrorAction SilentlyContinue
}
