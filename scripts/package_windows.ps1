#requires -Version 5.1
# Package dist\ColorPatchMaker as release\ColorPatchMaker-<version>-windows-x64.zip.
# The version comes from pyproject.toml ([project] version). An existing ZIP of
# the same version is never overwritten: raise the version or move the old file.
param(
    [string]$Source = (Join-Path $PSScriptRoot '..\dist\ColorPatchMaker'),
    [string]$OutDir = (Join-Path $PSScriptRoot '..\release'),
    [switch]$CheckOnly
)
$ErrorActionPreference = 'Stop'

$pyproject = Join-Path $PSScriptRoot '..\pyproject.toml'
$version = $null
$inProject = $false
foreach ($line in Get-Content $pyproject -Encoding UTF8) {
    if ($line -match '^\s*\[(.+)\]\s*$') { $inProject = ($Matches[1] -eq 'project'); continue }
    if ($inProject -and $line -match '^\s*version\s*=\s*"([^"]+)"\s*$') { $version = $Matches[1]; break }
}
if (-not $version) { throw "pyproject.toml의 [project] version을 찾을 수 없습니다." }
if ($version -notmatch '^\d+\.\d+\.\d+([.-][0-9A-Za-z.]+)?$') { throw "버전 형식이 올바르지 않습니다: $version" }

$name = "ColorPatchMaker-$version-windows-x64.zip"
$zip = Join-Path ([IO.Path]::GetFullPath($OutDir)) $name
if (Test-Path -LiteralPath $zip) {
    throw "같은 버전의 압축 파일이 이미 있습니다: $zip`npyproject.toml의 version을 올리거나 기존 파일을 다른 곳으로 옮기세요."
}
if ($CheckOnly) {
    Write-Host "배포 압축 파일 이름: $name"
    return
}

$sourceFull = [IO.Path]::GetFullPath($Source)
if (-not (Test-Path -LiteralPath (Join-Path $sourceFull 'ColorPatchMaker.exe') -PathType Leaf)) {
    throw "빌드 결과가 없습니다: $sourceFull\ColorPatchMaker.exe"
}
New-Item -ItemType Directory -Force -Path ([IO.Path]::GetFullPath($OutDir)) | Out-Null
Add-Type -AssemblyName System.IO.Compression.FileSystem
$partial = "$zip.partial"
if (Test-Path -LiteralPath $partial) { Remove-Item -LiteralPath $partial }
try {
    # Folder contents at the ZIP root: unzip, then run ColorPatchMaker.exe next to _internal.
    [IO.Compression.ZipFile]::CreateFromDirectory($sourceFull, $partial, [IO.Compression.CompressionLevel]::Optimal, $false)
    $archive = [IO.Compression.ZipFile]::OpenRead($partial)
    try {
        $entries = @($archive.Entries | ForEach-Object { $_.FullName.Replace('\', '/') })
    } finally {
        $archive.Dispose()
    }
    foreach ($required in @('ColorPatchMaker.exe', '_internal/PySide6/plugins/platforms/qwindows.dll', '_internal/color_patch_maker/gui/resources/app.ico')) {
        if ($entries -notcontains $required) { throw "압축 파일에 빠진 항목: $required" }
    }
    Move-Item -LiteralPath $partial -Destination $zip
} catch {
    if (Test-Path -LiteralPath $partial) { Remove-Item -LiteralPath $partial }
    throw
}
$size = (Get-Item -LiteralPath $zip).Length
Write-Host ("배포 압축 파일: {0} ({1:N1} MB, 항목 {2}개)" -f $zip, ($size / 1MB), $entries.Count)
