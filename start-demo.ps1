# Запуск демо без Docker: backend (8000) + ML-сервис (8001) + frontend (5173), потом открывает браузер.
# Запуск:  powershell -ExecutionPolicy Bypass -File .\start-demo.ps1
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$dbFile = (Join-Path $root 'backend\dev.db') -replace '\\', '/'
$dbUrl = "sqlite:///$dbFile"
$jwt = 'dev-secret-key-that-is-long-enough-123'
$mlKey = 'dev-service-key'

Write-Host '=== 1/4 Зависимости (первый раз долго, потом быстро) ===' -ForegroundColor Cyan
Set-Location "$root\backend";    python -m pip install -q -r requirements-dev.txt
Set-Location "$root\ml-service"; python -m pip install -q -r requirements-dev.txt
Set-Location "$root\frontend";   if (-not (Test-Path node_modules)) { npm install }

Write-Host '=== 2/4 База данных и демо-пользователи ===' -ForegroundColor Cyan
Set-Location "$root\backend"
$env:DATABASE_URL = $dbUrl; $env:JWT_SECRET = $jwt
python -m alembic upgrade head
python -m app.seed_demo

Write-Host '=== 3/4 Запускаю три сервиса в отдельных окнах ===' -ForegroundColor Cyan
$be = "`$env:DATABASE_URL='$dbUrl'; `$env:JWT_SECRET='$jwt'; `$env:ML_SERVICE_URL='http://localhost:8001'; `$env:ML_SERVICE_KEY='$mlKey'; Set-Location '$root\backend'; python -m uvicorn app.main:app --port 8000"
$ml = "`$env:DATABASE_URL='$dbUrl'; `$env:ML_SERVICE_KEY='$mlKey'; `$env:ARTIFACTS_DIR='$root\ml-service\artifacts'; Set-Location '$root\ml-service'; python -m uvicorn app.main:create_app --factory --port 8001"
$fe = "Set-Location '$root\frontend'; npm run dev"
Start-Process powershell -ArgumentList '-NoExit', '-Command', "`$host.UI.RawUI.WindowTitle='BACKEND'; $be"
Start-Process powershell -ArgumentList '-NoExit', '-Command', "`$host.UI.RawUI.WindowTitle='ML-SERVICE'; $ml"
Start-Process powershell -ArgumentList '-NoExit', '-Command', "`$host.UI.RawUI.WindowTitle='FRONTEND'; $fe"

Write-Host '=== 4/4 Жду запуска и открываю браузер ===' -ForegroundColor Cyan
Start-Sleep -Seconds 8
Start-Process 'http://localhost:5173'
Write-Host 'Готово. Логины: teacher / analyst / student1 / student2, пароль Demo12345' -ForegroundColor Green
Write-Host 'Остановить: закройте три окна (BACKEND, ML-SERVICE, FRONTEND).'
