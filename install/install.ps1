<#
.SYNOPSIS
Cross-agent installer for studio3d-shorts on Windows (PowerShell).

.EXAMPLE
powershell -ExecutionPolicy Bypass -File .\install\install.ps1 -Agent all
powershell -ExecutionPolicy Bypass -File .\install\install.ps1 -Project C:\path\to\project
powershell -ExecutionPolicy Bypass -File .\install\install.ps1 -Agent all -Uninstall
#>
param(
    [ValidateSet("antigravity", "claude", "agents", "all")]
    [string]$Agent = "all",
    [string]$Project = "",
    [switch]$Uninstall
)

$ErrorActionPreference = "Stop"
$SkillName = "studio3d-shorts"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path

$Targets = @()
if ($Project -ne "") {
    $Targets += Join-Path (Join-Path (Join-Path $Project ".agents") "skills") $SkillName
} else {
    switch ($Agent) {
        "antigravity" { $Targets += Join-Path $HOME ".gemini\config\skills\$SkillName" }
        "claude"      { $Targets += Join-Path $HOME ".claude\skills\$SkillName" }
        "agents"      { $Targets += Join-Path $HOME ".agents\skills\$SkillName" }
        "all" {
            $Targets += Join-Path $HOME ".gemini\config\skills\$SkillName"
            $Targets += Join-Path $HOME ".claude\skills\$SkillName"
            $Targets += Join-Path $HOME ".agents\skills\$SkillName"
        }
    }
}

$Items = @("SKILL.md", "README.md", "README.id.md", "LICENSE", "docs", "references", "scripts", "templates", "examples")

foreach ($Dest in $Targets) {
    if ($Uninstall) {
        if (Test-Path $Dest) {
            Remove-Item -Recurse -Force $Dest
            Write-Host "[uninstall] Removed $Dest"
        } else {
            Write-Host "[uninstall] Not present: $Dest"
        }
    } else {
        $Parent = Split-Path -Parent $Dest
        if (!(Test-Path $Parent)) {
            New-Item -ItemType Directory -Force -Path $Parent | Out-Null
        }
        if (Test-Path $Dest) {
            Remove-Item -Recurse -Force $Dest
        }
        New-Item -ItemType Directory -Force -Path $Dest | Out-Null
        foreach ($Item in $Items) {
            $Src = Join-Path $RepoRoot $Item
            if (Test-Path $Src) {
                Copy-Item -Recurse -Force $Src (Join-Path $Dest $Item)
            }
        }
        Write-Host "[install] Installed $SkillName -> $Dest"
    }
}

if (-not $Uninstall -and $Targets.Count -gt 0) {
    $CheckScript = Join-Path $Targets[0] "scripts\env_check.py"
    Write-Host ""
    Write-Host "Next step: run environment check:"
    Write-Host "  python `"$CheckScript`""
}
