# Isolated, checksummed official VLC runtime for CI. No installer is run.
$ErrorActionPreference = 'Stop'
$version = '3.0.24'
$filename = "vlc-$version-win64.zip"
$url = "https://download.videolan.org/pub/videolan/vlc/$version/win64/$filename"
$stage = Join-Path $env:RUNNER_TEMP 'smartiptv-vlc'
New-Item -ItemType Directory -Force -Path $stage | Out-Null
$archive = Join-Path $stage $filename
Invoke-WebRequest -Uri $url -OutFile $archive
$checksumFile = "$archive.sha256"
Invoke-WebRequest -Uri "$url.sha256" -OutFile $checksumFile
$checksumText = Get-Content -LiteralPath $checksumFile -Raw -Encoding utf8
$expected = [regex]::Match($checksumText, '[a-fA-F0-9]{64}').Value.ToLowerInvariant()
$actual = (Get-FileHash -Algorithm SHA256 $archive).Hash.ToLowerInvariant()
if (-not $expected -or $actual -ne $expected) { throw 'Official VLC checksum mismatch' }
Expand-Archive -LiteralPath $archive -DestinationPath $stage -Force
$runtime = Join-Path $stage "vlc-$version"
if (-not (Test-Path (Join-Path $runtime 'libvlc.dll'))) { throw 'VLC runtime missing' }
"PYTHON_VLC_LIB_PATH=$(Join-Path $runtime 'libvlc.dll')" | Out-File $env:GITHUB_ENV -Append -Encoding utf8
"PYTHON_VLC_MODULE_PATH=$runtime" | Out-File $env:GITHUB_ENV -Append -Encoding utf8
"VLC_PLUGIN_PATH=$(Join-Path $runtime 'plugins')" | Out-File $env:GITHUB_ENV -Append -Encoding utf8
$runtime | Out-File $env:GITHUB_PATH -Append -Encoding utf8
