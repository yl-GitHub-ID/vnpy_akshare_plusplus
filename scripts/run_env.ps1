# 环境快照/比对包装脚本（TC-00-3）
# 作用：钉死 vnpy 的 .venv 解释器，可从任意目录调用，不依赖终端是否已激活环境。
# 用法：
#   .\scripts\run_env.ps1                     # 等价于 snapshot，生成 docs/env-baseline.json
#   .\scripts\run_env.ps1 snapshot --tag T1 --out env-after-akshare.json
#   .\scripts\run_env.ps1 diff                # 基线 vs 实况
#   .\scripts\run_env.ps1 diff --baseline env-baseline.json --current env-after-akshare.json

$ErrorActionPreference = 'Stop'

$Python = 'C:\Users\yanglei\PycharmProjects\vnpy_upstream\.venv\Scripts\python.exe'
$ScriptDir = $PSScriptRoot

if (-not (Test-Path -LiteralPath $Python)) {
    Write-Host "[FAIL] 解释器不存在：$Python" -ForegroundColor Red
    exit 2
}

$Command = if ($args.Count -ge 1) { [string]$args[0] } else { 'snapshot' }
$Extra = if ($args.Count -ge 2) { $args[1..($args.Count - 1)] } else { @() }

switch ($Command) {
    'snapshot' {
        & $Python (Join-Path $ScriptDir 'env_snapshot.py') @Extra
    }
    'diff' {
        & $Python (Join-Path $ScriptDir 'env_diff.py') @Extra
    }
    default {
        Write-Host "[FAIL] 未知子命令：$Command（可用：snapshot / diff）" -ForegroundColor Red
        exit 2
    }
}

exit $LASTEXITCODE
