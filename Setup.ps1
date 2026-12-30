param([string]$GameDir)
$ErrorActionPreference = 'Stop'
$Root = $PSScriptRoot
$ConfigPath = Join-Path $Root 'config.json'

function Refresh-ProcessPath {
    $machine = [Environment]::GetEnvironmentVariable('Path', 'Machine')
    $user = [Environment]::GetEnvironmentVariable('Path', 'User')
    $env:Path = @($machine, $user) -join ';'
}

function Get-PythonRunner {
    $launcher = Get-Command py -ErrorAction SilentlyContinue
    if ($launcher) {
        & $launcher.Source -3 -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)" 2>$null
        if ($LASTEXITCODE -eq 0) { return @{ File = $launcher.Source; Prefix = @('-3') } }
    }
    $python = Get-Command python -ErrorAction SilentlyContinue
    if ($python) {
        & $python.Source -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)" 2>$null
        if ($LASTEXITCODE -eq 0) { return @{ File = $python.Source; Prefix = @() } }
    }
    return $null
}

function Test-DotNet10 {
    $dotnet = Get-Command dotnet -ErrorAction SilentlyContinue
    if (!$dotnet) { return $false }
    $sdks = & $dotnet.Source --list-sdks 2>$null
    return [bool]($sdks | Where-Object { $_ -match '^10\.' })
}

function Install-Prerequisites {
    $needPython = !(Get-PythonRunner)
    $prebuiltDll = Join-Path $Root 'plugin\bin\Release\net10.0\SPTWebRadar.dll'
    $needDotNet = !(Test-Path $prebuiltDll) -and !(Test-DotNet10)
    if (!$needPython -and !$needDotNet) { return }

    Write-Host ''
    Write-Host 'Для сборки и запуска нужны:' -ForegroundColor Cyan
    if ($needPython) { Write-Host '  - Python 3.10 или новее' }
    if ($needDotNet) { Write-Host '  - .NET 10 SDK' }

    $winget = Get-Command winget -ErrorAction SilentlyContinue
    if ($winget) {
        $answer = Read-Host 'Установить недостающие компоненты автоматически через winget? [Y/n]'
        if ($answer -and $answer -notmatch '^(y|yes|д|да)$') {
            throw 'Установи необходимые компоненты и снова запусти SETUP.cmd.'
        }
        if ($needPython) {
            Write-Host 'Устанавливаю Python 3.12...' -ForegroundColor Cyan
            & $winget.Source install --id Python.Python.3.12 --exact --source winget --accept-package-agreements --accept-source-agreements
            if ($LASTEXITCODE -ne 0) { throw 'Не удалось установить Python через winget.' }
        }
        if ($needDotNet) {
            Write-Host 'Устанавливаю .NET 10 SDK...' -ForegroundColor Cyan
            & $winget.Source install --id Microsoft.DotNet.SDK.10 --exact --source winget --accept-package-agreements --accept-source-agreements
            if ($LASTEXITCODE -ne 0) { throw 'Не удалось установить .NET 10 SDK через winget.' }
        }
        Refresh-ProcessPath
        if (!(Get-PythonRunner) -or ($needDotNet -and !(Test-DotNet10))) {
            Write-Host ''
            Write-Host 'Компоненты установлены. Закрой это окно и запусти SETUP.cmd ещё раз, чтобы Windows обновила PATH.' -ForegroundColor Yellow
            exit 0
        }
        return
    }

    Write-Host 'На этом ПК нет winget. Сейчас открою официальные страницы загрузки.' -ForegroundColor Yellow
    if ($needPython) { Start-Process 'https://www.python.org/downloads/windows/' }
    if ($needDotNet) { Start-Process 'https://dotnet.microsoft.com/download/dotnet/10.0' }
    throw 'Установи компоненты по открывшимся ссылкам, затем повторно запусти SETUP.cmd.'
}

function Test-SptFolder([string]$Path) {
    return (Test-Path (Join-Path $Path 'SPT_Runtime')) -and
           (Test-Path (Join-Path $Path 'BepInEx\plugins\sptushonka')) -and
           (Test-Path (Join-Path $Path 'BepInEx\interop\Assembly-CSharp.dll'))
}

function Select-SptFolder {
    if ($GameDir -and (Test-SptFolder $GameDir)) { return (Resolve-Path -LiteralPath $GameDir).Path }

    if (Test-Path $ConfigPath) {
        try {
            $saved = Get-Content $ConfigPath -Raw | ConvertFrom-Json
            if ($saved.gameDir -and (Test-SptFolder ([string]$saved.gameDir))) {
                Write-Host "Нашёл предыдущую папку SPT: $($saved.gameDir)" -ForegroundColor Green
                $useSaved = Read-Host 'Использовать её? [Y/n]'
                if (!$useSaved -or $useSaved -match '^(y|yes|д|да)$') { return (Resolve-Path -LiteralPath $saved.gameDir).Path }
            }
        } catch { }
    }

    Write-Host ''
    Write-Host 'Выбери основную папку игры SPT 5.0.0 (в ней лежит SPT_Runtime).' -ForegroundColor Cyan
    try {
        Add-Type -AssemblyName System.Windows.Forms
        $dialog = New-Object System.Windows.Forms.FolderBrowserDialog
        $dialog.Description = 'Выбери основную папку SPT 5.0.0'
        $dialog.ShowNewFolderButton = $false
        if ($dialog.ShowDialog() -eq [System.Windows.Forms.DialogResult]::OK) {
            $selected = $dialog.SelectedPath
        }
    } catch { $selected = $null }

    if (!$selected) { $selected = Read-Host 'Вставь полный путь к папке SPT 5.0.0' }
    $selected = (Resolve-Path -LiteralPath $selected.Trim('"')).Path
    if (!(Test-SptFolder $selected)) {
        throw 'Это не инициализированная папка SPT 5.0.0. Запусти SPT до главного меню один раз, закрой игру и повтори установку.'
    }
    return $selected
}

try {
    Write-Host ''
    Write-Host '==========================================' -ForegroundColor DarkCyan
    Write-Host '       SPT WEB RADAR 1.0.4 — SETUP' -ForegroundColor Cyan
    Write-Host '==========================================' -ForegroundColor DarkCyan
    Install-Prerequisites

    $python = Get-PythonRunner
    if (!$python) { throw 'Python 3.10+ не найден. Повтори запуск SETUP.cmd после установки Python.' }
    $selectedGameDir = Select-SptFolder
    $project = Join-Path $Root 'plugin\Radar.csproj'
    $dll = Join-Path $Root 'plugin\bin\Release\net10.0\SPTWebRadar.dll'
    $destination = Join-Path $selectedGameDir 'BepInEx\plugins\SPTWebRadar'

    Write-Host ''
    Write-Host '[1/4] Подготавливаю плагин...' -ForegroundColor Cyan
    if (Test-Path $dll) {
        Write-Host 'Использую готовую DLL из релизного архива — .NET SDK не требуется.' -ForegroundColor Green
    } else {
        if (!(Test-DotNet10)) { throw 'Готовая DLL не найдена. Для сборки исходников установи .NET 10 SDK и повтори запуск SETUP.cmd.' }
        Write-Host 'Готовой DLL нет, собираю плагин из исходников...' -ForegroundColor Yellow
        & dotnet restore $project --configfile (Join-Path $Root 'nuget.config') --nologo
        if ($LASTEXITCODE -ne 0) { throw 'Не удалось восстановить NuGet-пакеты. Проверь интернет и доступ к NuGet.' }
        & dotnet build $project -c Release --no-restore --nologo -v minimal
        if ($LASTEXITCODE -ne 0) { throw 'Компиляция не прошла. DLL не устанавливалась; смотри ошибки выше.' }
        if (!(Test-Path $dll)) { throw "Сборка завершилась без DLL: $dll" }
    }

    Write-Host '[2/4] Устанавливаю DLL в SPT...' -ForegroundColor Cyan
    New-Item -ItemType Directory -Force $destination | Out-Null
    Copy-Item $dll $destination -Force
    $pdb = Join-Path $Root 'plugin\bin\Release\net10.0\SPTWebRadar.pdb'
    if (Test-Path $pdb) { Copy-Item $pdb $destination -Force }
    @{ gameDir = $selectedGameDir } | ConvertTo-Json | Set-Content -Path $ConfigPath -Encoding UTF8

    Write-Host '[3/4] Проверяю локальный сервер...' -ForegroundColor Cyan
    $pythonArgs = @()
    if ($python.Prefix.Count -gt 0) { $pythonArgs += $python.Prefix }
    $pythonArgs += @('-c', 'import sys; print(sys.version_info)')
    & $python.File @pythonArgs
    if ($LASTEXITCODE -ne 0) { throw 'Python не запускается.' }

    Write-Host '[4/4] Первичная синхронизация данных...' -ForegroundColor Cyan
    $syncAnswer = Read-Host 'Скачать каталог предметов, цены, квесты и данные Hideout сейчас? [Y/n]'
    if (!$syncAnswer -or $syncAnswer -match '^(y|yes|д|да)$') {
        $syncArgs = @()
        if ($python.Prefix.Count -gt 0) { $syncArgs += $python.Prefix }
        $syncArgs += @((Join-Path $Root 'server.py'), '--sync')
        & $python.File @syncArgs
        if ($LASTEXITCODE -ne 0) {
            Write-Host 'Синхронизация не завершилась. Установка мода сохранена; повтори её позже через SYNC.cmd.' -ForegroundColor Yellow
        }
    } else {
        Write-Host 'Синхронизация пропущена. Её можно запустить позже через SYNC.cmd.' -ForegroundColor Yellow
    }

    Write-Host ''
    Write-Host '==========================================' -ForegroundColor Green
    Write-Host '        УСТАНОВКА ЗАВЕРШЕНА!' -ForegroundColor Green
    Write-Host '==========================================' -ForegroundColor Green
    Write-Host "SPT: $selectedGameDir"
    Write-Host "Плагин: $destination"
    Write-Host ''
    Write-Host 'КАК ЗАПУСТИТЬ:' -ForegroundColor Cyan
    Write-Host '1. Запусти SPT и оставайся в лобби или заходи в SOLO-рейд.'
    Write-Host '2. Дважды нажми START.cmd в этой папке.'
    Write-Host '3. Открой PC URL на компьютере или PHONE URL на телефоне в той же Wi-Fi сети.'
    Write-Host ''
    Write-Host 'Если обновляешь мод в будущем — достаточно снова запустить SETUP.cmd.' -ForegroundColor Green
} catch {
    Write-Host ''
    Write-Host ('ОШИБКА: ' + $_.Exception.Message) -ForegroundColor Red
    Write-Host 'Скопируй полный текст ошибки, если понадобится помощь.' -ForegroundColor Yellow
    exit 1
}
