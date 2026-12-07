# Member 4. Run the four backend services on this machine against data/local (git-ignored), with MOCK=false.
#
#   powershell -ExecutionPolicy Bypass -File deploy\local\start-local.ps1          # (re)start all four
#   powershell -ExecutionPolicy Bypass -File deploy\local\start-local.ps1 -Stop    # stop them
#
# data/local holds:  ajeer.db (SQLite)  ·  policy_index/ (chroma, clauses, terms)  ·  photos/  ·  logs/
# The damage model is data/models/damage-seg.pt. Secrets (LLM_API_KEY, JWT_SECRET) come from the root .env.
# Python per service: AJEER_PY_GATEWAY / AJEER_PY_VISION / AJEER_PY_POLICY in .env (a venv's python.exe), else "python".
# Ports: gateway 8000 · vision 8101 · policy 8102 · decision 8103 (the frontend dev proxy expects 8000).
param([switch]$Stop)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path "$PSScriptRoot\..\..").Path
$data = Join-Path $root 'data\local'
$logs = Join-Path $data 'logs'
$ports = @{ gateway = 8000; vision = 8101; policy = 8102; decision = 8103 }

function Stop-Port([int]$port) {
    $conns = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
    foreach ($c in $conns) {
        $p = Get-CimInstance Win32_Process -Filter "ProcessId=$($c.OwningProcess)"
        Stop-Process -Id $c.OwningProcess -Force -ErrorAction SilentlyContinue
        # A venv python.exe is a launcher: its child listens. Stop the launcher too.
        if ($p -and $p.ParentProcessId) {
            $parent = Get-CimInstance Win32_Process -Filter "ProcessId=$($p.ParentProcessId)"
            if ($parent -and $parent.Name -eq 'python.exe') { Stop-Process -Id $parent.ProcessId -Force -ErrorAction SilentlyContinue }
        }
    }
}

foreach ($port in $ports.Values) { Stop-Port $port }
if ($Stop) { Write-Output 'Stopped.'; return }

# Root .env -> a table (values are never printed).
$envFile = @{}
if (Test-Path "$root\.env") {
    foreach ($line in Get-Content "$root\.env" -Encoding UTF8) {
        if ($line -match '^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)$') { $envFile[$Matches[1]] = $Matches[2].Trim().Trim('"') }
    }
}
function Get-Py([string]$name) { if ($envFile[$name]) { $envFile[$name] } else { 'python' } }

New-Item -ItemType Directory -Force $logs, (Join-Path $data 'photos') | Out-Null
foreach ($need in @("$data\ajeer.db", "$data\policy_index", "$root\data\models\damage-seg.pt")) {
    if (-not (Test-Path $need)) { Write-Warning "Missing: $need" }
}

$fwd = $data -replace '\\', '/'
$common = @{ MOCK = 'false'; PYTHONUTF8 = '1'; PYTHONPATH = '.' }

function Start-AjeerService([string]$name, [string]$dir, [string]$py, [hashtable]$vars) {
    foreach ($k in $common.Keys) { Set-Item "env:$k" $common[$k] }
    foreach ($k in $vars.Keys) { Set-Item "env:$k" $vars[$k] }
    $pyArgs = @('-X', 'utf8', '-m', 'uvicorn', 'app.main:app', '--port', $ports[$name], '--ws', 'none', '--http', 'h11')
    Start-Process -FilePath $py -ArgumentList $pyArgs -WorkingDirectory (Join-Path $root $dir) -WindowStyle Hidden `
        -RedirectStandardOutput "$logs\$name.out.log" -RedirectStandardError "$logs\$name.log"
    foreach ($k in $vars.Keys) { Remove-Item "env:$k" -ErrorAction SilentlyContinue }
}

Start-AjeerService 'vision' 'backend\vision' (Get-Py 'AJEER_PY_VISION') @{
    VISION_MODEL_PATH = ("$root\data\models\damage-seg.pt" -replace '\\', '/'); VISION_PHOTO_ROOT = $fwd
}
Start-AjeerService 'policy' 'backend\policy' (Get-Py 'AJEER_PY_POLICY') @{
    POLICY_INDEX_DIR = "$fwd/policy_index"; EMBEDDING_MODEL = 'intfloat/multilingual-e5-base'
    HF_HOME = ("$root\data\hf_cache" -replace '\\', '/'); HF_HUB_OFFLINE = '1'; LLM_API_KEY = ''
}
Start-AjeerService 'decision' 'backend\decision' (Get-Py 'AJEER_PY_GATEWAY') @{}
Start-AjeerService 'gateway' 'backend\gateway' (Get-Py 'AJEER_PY_GATEWAY') @{
    DATABASE_URL = "sqlite:///$fwd/ajeer.db"; PHOTO_DIR = "$fwd/photos"
    VISION_URL = 'http://127.0.0.1:8101'; POLICY_URL = 'http://127.0.0.1:8102'; DECISION_URL = 'http://127.0.0.1:8103'
    LLM_API_KEY = [string]$envFile['LLM_API_KEY']; LLM_MODEL = [string]$envFile['LLM_MODEL']
    SEED_OFFICE_PASSWORD = [string]$envFile['SEED_OFFICE_PASSWORD']
    JWT_SECRET = $(if ($envFile['JWT_SECRET']) { $envFile['JWT_SECRET'] } else { 'change-me' })
}

Write-Output "Started. Logs: $logs (gateway.log, vision.log, policy.log, decision.log)"
Write-Output 'Health: curl.exe localhost:8000/health  (vision and policy need ~30 s to load their models)'
