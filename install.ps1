# Installs demo-video-creator (lean runtime files only) into Antigravity, Claude Code, Windsurf, and Cursor skill directories
$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$FilesToCopy = @("SKILL.md", "README.md", "LICENSE", "package.json")
$DirsToCopy = @("scripts", "assets", "templates", "skills")

$Targets = @(
    "$HOME\.agents\skills\demo-video-creator",
    "$HOME\.claude\skills\demo-video-creator",
    "$HOME\.codeium\windsurf\skills\demo-video-creator",
    "$HOME\.cursor\skills\demo-video-creator"
)

foreach ($Target in $Targets) {
    if (Test-Path $Target) { Remove-Item -Recurse -Force $Target }
    New-Item -ItemType Directory -Force -Path $Target | Out-Null
    foreach ($f in $FilesToCopy) {
        $src = Join-Path $RepoRoot $f
        if (Test-Path $src) { Copy-Item -Force $src (Join-Path $Target $f) }
    }
    foreach ($d in $DirsToCopy) {
        $srcDir = Join-Path $RepoRoot $d
        if (Test-Path $srcDir) { Copy-Item -Recurse -Force $srcDir (Join-Path $Target $d) }
    }
    Write-Host "[OK] Installed self-contained skill (with bundled skills) to $Target"
}
