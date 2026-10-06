param([switch]$UsePip)
$ErrorActionPreference = 'Stop'
$p02RepoRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../../..')).Path
$p02Python = Join-Path $p02RepoRoot '.venv/Scripts/python.exe'
$p02Lock = Join-Path $p02RepoRoot 'requirements-p02.lock'
$p02UvAvailable = -not $UsePip -and [bool](Get-Command uv -ErrorAction SilentlyContinue)
if (-not (Test-Path -LiteralPath $p02Lock)) {
    throw 'The checked-in requirements-p02.lock is missing.'
}
Push-Location -LiteralPath $p02RepoRoot
$p02PreviousDoNotTrack = $env:DO_NOT_TRACK
$env:DO_NOT_TRACK = '1'
try {
    if (-not (Test-Path -LiteralPath $p02Python)) {
        if (Test-Path -LiteralPath (Join-Path $p02RepoRoot '.venv')) {
            throw 'An incomplete .venv exists; inspect it before setup. It was not replaced.'
        }
        if ($p02UvAvailable) {
            & uv venv --python 3.12 .venv
        }
        elseif (Get-Command py -ErrorAction SilentlyContinue) {
            & py -3.12 -m venv .venv
        }
        elseif (Get-Command python -ErrorAction SilentlyContinue) {
            & python -c 'import sys; assert sys.version_info[:2] == (3, 12), "Install Python 3.12 for the P02 lock"'
            if ($LASTEXITCODE -ne 0) { throw 'Python 3.12 is required; no environment was created.' }
            & python -m venv .venv
        }
        else { throw 'Install Python 3.12 or uv; neither is available.' }
        if ($LASTEXITCODE -ne 0) { throw 'Creating the P02 environment failed.' }
    }
    & $p02Python -c 'import sys; assert sys.version_info[:2] == (3, 12), "P02 setup requires Python 3.12"; assert sys.prefix != sys.base_prefix, "Use the isolated .venv"'
    if ($LASTEXITCODE -ne 0) { throw 'The existing environment is incompatible; it was not replaced.' }
    if ($p02UvAvailable) {
        & uv pip sync --python $p02Python --require-hashes $p02Lock
    }
    else {
        & $p02Python -m ensurepip
        if ($LASTEXITCODE -ne 0) { throw 'Initializing pip in the isolated environment failed.' }
        & $p02Python -m pip install --require-hashes -r $p02Lock
    }
    if ($LASTEXITCODE -ne 0) { throw 'Synchronizing P02 dependencies failed.' }
    & $p02Python -c 'import duckdb, pandas, pyarrow, pandera.pandas, evidently, pytest; print("P02 dependency imports: OK")'
    if ($LASTEXITCODE -ne 0) { throw 'P02 dependency import checks failed.' }
    Write-Output 'P02 environment ready. No activation or global package changes are required.'
}
finally {
    Pop-Location
    $env:DO_NOT_TRACK = $p02PreviousDoNotTrack
}
