# VEILBOUND 1.3.2 - automatic JDK 17 / Gradle download and build (v12.11)
# Windows PowerShell 5.1 and PowerShell 7+

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'Continue'
$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$ConfigFile = Join-Path $ProjectRoot '.veilbound-build-tools.json'
$LocalAppDataRoot = if (-not [string]::IsNullOrWhiteSpace($env:LOCALAPPDATA)) { $env:LOCALAPPDATA } else { Join-Path $env:USERPROFILE 'AppData\Local' }
$VeilboundLocalRoot = Join-Path $LocalAppDataRoot 'VEILBOUND\1.3.2'
$BuildWorkspaceBase = Join-Path $VeilboundLocalRoot 'workspaces\v12_11'
$LogDirectory = Join-Path $VeilboundLocalRoot 'logs'
$ProjectLogDirectory = Join-Path $ProjectRoot 'logs'
$ToolsDirectory = Join-Path $ProjectRoot 'tools'
$DownloadDirectory = Join-Path $ToolsDirectory 'downloads'
$JdkInstallDirectory = Join-Path $ToolsDirectory 'jdk-17-temurin'
$GradleInstallDirectory = Join-Path $ToolsDirectory 'gradle-8.10.2'
$GradleVersion = '8.10.2'
$GradleUrl = 'https://services.gradle.org/distributions/gradle-8.10.2-bin.zip'
$GradleSha256 = '31c55713e40233a8303827ceb42ca48a47267a0ad4bab9177123121e71524c26'

$ScriptVersion = '12.11.0'

# Windows PowerShell 5.1 may default to old TLS protocols on some systems.
try { [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12 } catch { }

function Publish-BuildLog([string]$SourceLogFile) {
    if ([string]::IsNullOrWhiteSpace($SourceLogFile) -or -not (Test-Path -LiteralPath $SourceLogFile -PathType Leaf)) { return $null }
    try {
        if (-not (Test-Path -LiteralPath $ProjectLogDirectory -PathType Container)) {
            New-Item -ItemType Directory -Path $ProjectLogDirectory -Force | Out-Null
        }
        $destination = Join-Path $ProjectLogDirectory ([IO.Path]::GetFileName($SourceLogFile))
        Copy-Item -LiteralPath $SourceLogFile -Destination $destination -Force
        return $destination
    }
    catch {
        Write-Host ('[WARN] Не удалось скопировать лог в папку проекта: ' + $_.Exception.Message) -ForegroundColor Yellow
        return $null
    }
}

function Write-Section([string]$Text) {
    Write-Host ''
    Write-Host ('=' * 72) -ForegroundColor DarkCyan
    Write-Host (' ' + $Text) -ForegroundColor Cyan
    Write-Host ('=' * 72) -ForegroundColor DarkCyan
}

function Add-Candidate {
    param(
        [System.Collections.Generic.List[string]]$List,
        [string]$Path
    )
    if ([string]::IsNullOrWhiteSpace($Path)) { return }
    $clean = [Environment]::ExpandEnvironmentVariables($Path.Trim().Trim('"'))
    if (-not [string]::IsNullOrWhiteSpace($clean) -and -not $List.Contains($clean)) {
        [void]$List.Add($clean)
    }
}

function Normalize-JdkHome([string]$Path) {
    if ([string]::IsNullOrWhiteSpace($Path)) { return $null }
    $p = [Environment]::ExpandEnvironmentVariables($Path.Trim().Trim('"'))
    if (Test-Path -LiteralPath $p -PathType Leaf) {
        $leaf = [IO.Path]::GetFileName($p)
        if ($leaf -ieq 'java.exe' -or $leaf -ieq 'javac.exe') {
            $p = Split-Path -Parent (Split-Path -Parent $p)
        }
        else { return $null }
    }
    elseif (Test-Path -LiteralPath $p -PathType Container) {
        if ((Split-Path -Leaf $p) -ieq 'bin') { $p = Split-Path -Parent $p }
    }
    else { return $null }
    try { return [IO.Path]::GetFullPath($p) } catch { return $p }
}

# Capture stdout/stderr through .NET Process instead of PowerShell's native-command
# error stream. Java intentionally writes `-version` to STDERR; with
# $ErrorActionPreference='Stop', Windows PowerShell 5.1 can treat that as an error
# record and make a valid JDK look broken.
function Invoke-ProgramCapture {
    param(
        [Parameter(Mandatory = $true)][string]$FilePath,
        [string]$Arguments = ''
    )

    $startInfo = New-Object System.Diagnostics.ProcessStartInfo
    $startInfo.FileName = $FilePath
    $startInfo.Arguments = $Arguments
    $startInfo.UseShellExecute = $false
    $startInfo.CreateNoWindow = $true
    $startInfo.RedirectStandardOutput = $true
    $startInfo.RedirectStandardError = $true

    $process = New-Object System.Diagnostics.Process
    try {
        $process.StartInfo = $startInfo
        if (-not $process.Start()) {
            throw ('Не удалось запустить программу: ' + $FilePath)
        }
        $stdout = $process.StandardOutput.ReadToEnd()
        $stderr = $process.StandardError.ReadToEnd()
        $process.WaitForExit()
        return [pscustomobject]@{
            ExitCode = $process.ExitCode
            Output = ($stdout + "`r`n" + $stderr).Trim()
        }
    }
    finally {
        $process.Dispose()
    }
}

function Test-JdkHome([string]$JdkPath) {
    $homePath = Normalize-JdkHome $JdkPath
    if (-not $homePath) { return $null }
    $javaExe = Join-Path $homePath 'bin\java.exe'
    $javacExe = Join-Path $homePath 'bin\javac.exe'
    $releaseFile = Join-Path $homePath 'release'
    if (-not (Test-Path -LiteralPath $javaExe -PathType Leaf) -or -not (Test-Path -LiteralPath $javacExe -PathType Leaf)) {
        return $null
    }
    try {
        $javaResult = Invoke-ProgramCapture -FilePath $javaExe -Arguments '-version'
        $javacResult = Invoke-ProgramCapture -FilePath $javacExe -Arguments '-version'
        $javaOutput = [string]$javaResult.Output
        $javacOutput = [string]$javacResult.Output
        if ($javaResult.ExitCode -ne 0 -or $javacResult.ExitCode -ne 0) { return $null }
        if ($javacOutput -notmatch '(?i)\bjavac\s+17(?:\.|\s|$)') { return $null }
        if ($javaOutput -notmatch '(?i)version\s+"?17(?:\.|"|\s)') { return $null }
        if (Test-Path -LiteralPath $releaseFile -PathType Leaf) {
            $releaseText = Get-Content -LiteralPath $releaseFile -Raw
            if ($releaseText -notmatch '(?m)^JAVA_VERSION="17(?:\.|")') { return $null }
        }
        return [pscustomobject]@{
            Home = $homePath
            Java = $javaExe
            Javac = $javacExe
            JavaOutput = $javaOutput.Trim()
            JavacOutput = $javacOutput.Trim()
        }
    }
    catch { return $null }
}

function Get-JdkCandidates {
    $items = New-Object 'System.Collections.Generic.List[string]'
    Add-Candidate $items $env:JAVA_HOME
    Add-Candidate $items $env:JDK_HOME

    $javaCommand = Get-Command java.exe -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($javaCommand -and $javaCommand.Source) {
        Add-Candidate $items (Split-Path -Parent (Split-Path -Parent $javaCommand.Source))
    }

    $programFiles = [Environment]::GetFolderPath('ProgramFiles')
    $programFiles64 = [Environment]::GetEnvironmentVariable('ProgramW6432')
    $roots = @(
        (Join-Path $programFiles 'Eclipse Adoptium'),
        (Join-Path $programFiles 'Java'),
        (Join-Path $programFiles 'Microsoft'),
        (Join-Path $programFiles 'Amazon Corretto'),
        (Join-Path $programFiles 'BellSoft'),
        (Join-Path $programFiles 'Zulu'),
        (Join-Path $programFiles 'Oracle'),
        'C:\Development\Java',
        'C:\Java',
        $ToolsDirectory
    )
    if ($programFiles64 -and $programFiles64 -ne $programFiles) {
        $roots += (Join-Path $programFiles64 'Eclipse Adoptium')
        $roots += (Join-Path $programFiles64 'Java')
    }

    foreach ($root in $roots) {
        if ($root -and (Test-Path -LiteralPath $root -PathType Container)) {
            Add-Candidate $items $root
            Get-ChildItem -LiteralPath $root -Directory -ErrorAction SilentlyContinue |
                Where-Object { $_.Name -match '(?i)jdk.*17|jdk[-_]?17|17.*jdk' } |
                ForEach-Object { Add-Candidate $items $_.FullName }
        }
    }

    # Recovery path: a previous installer run may have left the JDK one level
    # deeper than expected. Find javac.exe and derive its real JAVA_HOME.
    if (Test-Path -LiteralPath $ToolsDirectory -PathType Container) {
        Get-ChildItem -LiteralPath $ToolsDirectory -Filter 'javac.exe' -File -Recurse -ErrorAction SilentlyContinue |
            ForEach-Object {
                $binDirectory = Split-Path -Parent $_.FullName
                if ((Split-Path -Leaf $binDirectory) -ieq 'bin') {
                    Add-Candidate $items (Split-Path -Parent $binDirectory)
                }
            }
    }
    return ,$items.ToArray()
}

function Normalize-GradleHome([string]$Path) {
    if ([string]::IsNullOrWhiteSpace($Path)) { return $null }
    $p = [Environment]::ExpandEnvironmentVariables($Path.Trim().Trim('"'))
    if (Test-Path -LiteralPath $p -PathType Leaf) {
        if ([IO.Path]::GetFileName($p) -ieq 'gradle.bat') { $p = Split-Path -Parent (Split-Path -Parent $p) }
        else { return $null }
    }
    elseif (Test-Path -LiteralPath $p -PathType Container) {
        if ((Split-Path -Leaf $p) -ieq 'bin') { $p = Split-Path -Parent $p }
    }
    else { return $null }
    try { return [IO.Path]::GetFullPath($p) } catch { return $p }
}

function Test-GradleHome([string]$GradlePath) {
    $homePath = Normalize-GradleHome $GradlePath
    if (-not $homePath) { return $null }
    $gradleBat = Join-Path $homePath 'bin\gradle.bat'
    if (-not (Test-Path -LiteralPath $gradleBat -PathType Leaf)) { return $null }
    try {
        $versionOutput = (& $gradleBat --version 2>&1 | Out-String)
        $match = [regex]::Match($versionOutput, '(?m)^Gradle\s+(\d+)\.(\d+)(?:\.\d+)?')
        if (-not $match.Success) { return $null }
        $major = [int]$match.Groups[1].Value
        $minor = [int]$match.Groups[2].Value
        if ($major -ne 8 -or $minor -lt 1) { return $null }
        return [pscustomobject]@{
            Home = $homePath
            Gradle = $gradleBat
            Version = $match.Value.Trim()
            Output = $versionOutput.Trim()
        }
    }
    catch { return $null }
}

function Get-GradleCandidates {
    $items = New-Object 'System.Collections.Generic.List[string]'
    Add-Candidate $items $env:GRADLE_HOME

    $gradleCommand = Get-Command gradle.bat -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($gradleCommand -and $gradleCommand.Source) {
        Add-Candidate $items (Split-Path -Parent (Split-Path -Parent $gradleCommand.Source))
    }
    $gradleCommand = Get-Command gradle -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($gradleCommand -and $gradleCommand.Source -and $gradleCommand.Source -match '(?i)gradle\.bat$') {
        Add-Candidate $items (Split-Path -Parent (Split-Path -Parent $gradleCommand.Source))
    }

    $programFiles = [Environment]::GetFolderPath('ProgramFiles')
    $roots = @('C:\Gradle', 'C:\Development\Gradle', (Join-Path $programFiles 'Gradle'), $ToolsDirectory)
    foreach ($root in $roots) {
        if ($root -and (Test-Path -LiteralPath $root -PathType Container)) {
            Add-Candidate $items $root
            Get-ChildItem -LiteralPath $root -Directory -ErrorAction SilentlyContinue |
                ForEach-Object { Add-Candidate $items $_.FullName }
        }
    }

    $wrapperCache = Join-Path $env:USERPROFILE '.gradle\wrapper\dists'
    if (Test-Path -LiteralPath $wrapperCache -PathType Container) {
        Get-ChildItem -LiteralPath $wrapperCache -Filter 'gradle.bat' -File -Recurse -ErrorAction SilentlyContinue |
            ForEach-Object { Add-Candidate $items (Split-Path -Parent (Split-Path -Parent $_.FullName)) }
    }
    return ,$items.ToArray()
}

function Ensure-DownloadFolders {
    New-Item -ItemType Directory -Path $ToolsDirectory -Force | Out-Null
    New-Item -ItemType Directory -Path $DownloadDirectory -Force | Out-Null
    New-Item -ItemType Directory -Path $LogDirectory -Force | Out-Null
}

function Download-FileWithRetry {
    param(
        [Parameter(Mandatory = $true)][string]$Url,
        [Parameter(Mandatory = $true)][string]$Destination,
        [Parameter(Mandatory = $true)][string]$Description,
        [int]$TimeoutSeconds = 1800
    )

    if (Test-Path -LiteralPath $Destination -PathType Leaf) {
        Remove-Item -LiteralPath $Destination -Force
    }

    for ($attempt = 1; $attempt -le 3; $attempt++) {
        try {
            Write-Host ('[DOWNLOAD] ' + $Description + ' — попытка ' + $attempt + '/3') -ForegroundColor Yellow
            Write-Host ('           ' + $Url) -ForegroundColor DarkGray
            Invoke-WebRequest -Uri $Url -OutFile $Destination -UseBasicParsing -TimeoutSec $TimeoutSeconds
            if (-not (Test-Path -LiteralPath $Destination -PathType Leaf)) {
                throw 'Скачанный файл не найден.'
            }
            $item = Get-Item -LiteralPath $Destination
            if ($item.Length -lt 1048576) {
                throw 'Скачанный файл подозрительно маленький (меньше 1 МБ).'
            }
            Write-Host ('[OK] Загружено: ' + [math]::Round($item.Length / 1MB, 1) + ' МБ') -ForegroundColor Green
            return
        }
        catch {
            if (Test-Path -LiteralPath $Destination) { Remove-Item -LiteralPath $Destination -Force -ErrorAction SilentlyContinue }
            if ($attempt -ge 3) {
                throw ('Не удалось скачать ' + $Description + '. Проверь интернет-соединение и повтори запуск. Подробность: ' + $_.Exception.Message)
            }
            Write-Host ('[WARN] Ошибка загрузки: ' + $_.Exception.Message) -ForegroundColor Yellow
            Start-Sleep -Seconds (2 * $attempt)
        }
    }
}

function Get-TemurinPackageInfo {
    $apiUrl = 'https://api.adoptium.net/v3/assets/latest/17/hotspot?architecture=x64&heap_size=normal&image_type=jdk&jvm_impl=hotspot&os=windows&page_size=1'
    Write-Host '[INFO] Запрашиваю актуальную сборку Eclipse Temurin JDK 17...' -ForegroundColor Cyan

    try {
        $assets = @(Invoke-RestMethod -Uri $apiUrl -Method Get -TimeoutSec 90 -ErrorAction Stop)
    }
    catch {
        throw ('Не удалось получить ответ от Adoptium API. HTTP/сеть: ' + $_.Exception.Message)
    }

    if ($assets.Count -lt 1 -or $null -eq $assets[0]) {
        throw 'Adoptium API вернул пустой список сборок JDK 17.'
    }

    $asset = $assets[0]
    $binary = $null

    # Актуальная схема Adoptium v3 использует singular-объект "binary".
    # Ветка "binaries" оставлена как совместимость со старыми ответами/зеркалами.
    if ($null -ne $asset.binary) {
        $binary = $asset.binary
    }
    elseif ($null -ne $asset.binaries) {
        $binaryItems = @($asset.binaries)
        if ($binaryItems.Count -gt 0) { $binary = $binaryItems[0] }
    }

    if ($null -eq $binary) {
        $available = @($asset.PSObject.Properties | ForEach-Object { $_.Name }) -join ', '
        throw ('Adoptium API: в записи релиза не найден объект binary. Поля ответа: ' + $available)
    }

    $package = $binary.package
    if ($null -eq $package) {
        throw 'Adoptium API вернул объект binary без package.'
    }

    $downloadUrl = [string]$package.link
    $checksum = [string]$package.checksum
    if ([string]::IsNullOrWhiteSpace($downloadUrl)) {
        throw 'Adoptium API не вернул ссылку package.link для JDK.'
    }
    if ($downloadUrl -notmatch '^https://') {
        throw 'Adoptium вернул небезопасную ссылку загрузки (ожидался HTTPS).'
    }
    if ($checksum -notmatch '(?i)^[a-f0-9]{64}$') {
        throw 'Adoptium API не вернул корректную SHA-256 контрольную сумму (64 шестнадцатеричных символа).'
    }

    $versionText = ''
    if ($null -ne $asset.version -and $null -ne $asset.version.semver) {
        $versionText = [string]$asset.version.semver
    }
    elseif (-not [string]::IsNullOrWhiteSpace([string]$asset.release_name)) {
        $versionText = [string]$asset.release_name
    }
    else {
        $versionText = '17.x'
    }

    return [pscustomobject]@{
        Url = $downloadUrl
        Sha256 = $checksum.ToLowerInvariant()
        Name = [string]$package.name
        Version = $versionText
    }
}

function Expand-ZipToDirectory {
    param([string]$ZipPath, [string]$DestinationPath)
    if (Test-Path -LiteralPath $DestinationPath) {
        Remove-Item -LiteralPath $DestinationPath -Recurse -Force
    }
    New-Item -ItemType Directory -Path $DestinationPath -Force | Out-Null
    Expand-Archive -LiteralPath $ZipPath -DestinationPath $DestinationPath -Force
}

function Install-Jdk17Locally {
    Ensure-DownloadFolders
    Write-Section 'Скачивание и установка JDK 17 (Eclipse Temurin)'
    if (-not [Environment]::Is64BitOperatingSystem) {
        throw 'Для этого установщика нужен 64-битный Windows. Сборка Minecraft 1.20.1 настроена на x64 JDK.'
    }

    $package = Get-TemurinPackageInfo
    Write-Host ('[INFO] Версия JDK: ' + $package.Version) -ForegroundColor Cyan
    $zipPath = Join-Path $DownloadDirectory 'temurin-jdk17-windows-x64.zip'
    Download-FileWithRetry -Url $package.Url -Destination $zipPath -Description 'Eclipse Temurin JDK 17 (Windows x64)'

    Write-Host '[CHECK] Проверяю SHA-256 архива JDK...' -ForegroundColor Cyan
    $actualHash = (Get-FileHash -LiteralPath $zipPath -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($actualHash -ne $package.Sha256) {
        Remove-Item -LiteralPath $zipPath -Force -ErrorAction SilentlyContinue
        throw 'Контрольная сумма JDK не совпала. Архив удалён; запуск сборки остановлен для безопасности.'
    }
    Write-Host '[OK] Контрольная сумма JDK совпала.' -ForegroundColor Green

    $stagingPath = Join-Path $ToolsDirectory '.jdk-extract-temp'
    try {
        Write-Host '[INSTALL] Распаковываю JDK в папку tools...' -ForegroundColor Cyan
        Expand-ZipToDirectory -ZipPath $zipPath -DestinationPath $stagingPath
        $javaFiles = @(Get-ChildItem -LiteralPath $stagingPath -Filter 'java.exe' -File -Recurse -ErrorAction Stop)
        $jdkHome = $null
        foreach ($javaFile in $javaFiles) {
            $possibleHome = Split-Path -Parent (Split-Path -Parent $javaFile.FullName)
            if ((Test-Path -LiteralPath (Join-Path $possibleHome 'bin\javac.exe') -PathType Leaf)) {
                $jdkHome = $possibleHome
                break
            }
        }
        if (-not $jdkHome) { throw 'В архиве не найдены bin\java.exe и bin\javac.exe.' }

        Write-Host ('[CHECK] Найдена папка JDK внутри архива: ' + $jdkHome) -ForegroundColor Cyan
        Write-Host ('[CHECK] java.exe:  ' + (Test-Path -LiteralPath (Join-Path $jdkHome 'bin\java.exe') -PathType Leaf))
        Write-Host ('[CHECK] javac.exe: ' + (Test-Path -LiteralPath (Join-Path $jdkHome 'bin\javac.exe') -PathType Leaf))
        $stagedJdk = Test-JdkHome $jdkHome
        if (-not $stagedJdk) {
            $releasePath = Join-Path $jdkHome 'release'
            $releaseVersion = 'не определена'
            if (Test-Path -LiteralPath $releasePath -PathType Leaf) {
                $releaseLine = Get-Content -LiteralPath $releasePath | Where-Object { $_ -match '^JAVA_VERSION=' } | Select-Object -First 1
                if ($releaseLine) { $releaseVersion = [string]$releaseLine }
            }
            throw ('Распакованный JDK найден, но проверка версии не прошла. Папка: ' + $jdkHome + '; ' + $releaseVersion + '. Для java -version теперь используется безопасный захват STDERR через .NET.')
        }
        Write-Host ('[CHECK] JDK до установки подтверждён: ' + $stagedJdk.JavacOutput) -ForegroundColor Green

        if (Test-Path -LiteralPath $JdkInstallDirectory) {
            Remove-Item -LiteralPath $JdkInstallDirectory -Recurse -Force
        }
        New-Item -ItemType Directory -Path $JdkInstallDirectory -Force | Out-Null
        # Move the contents of the actual JDK home into the stable tools path;
        # this avoids an unwanted extra nested jdk-17... directory.
        Get-ChildItem -LiteralPath $jdkHome -Force | ForEach-Object {
            Move-Item -LiteralPath $_.FullName -Destination $JdkInstallDirectory -Force
        }
    }
    finally {
        if (Test-Path -LiteralPath $stagingPath) { Remove-Item -LiteralPath $stagingPath -Recurse -Force -ErrorAction SilentlyContinue }
        if (Test-Path -LiteralPath $zipPath) { Remove-Item -LiteralPath $zipPath -Force -ErrorAction SilentlyContinue }
    }

    $installed = Test-JdkHome $JdkInstallDirectory
    if (-not $installed) {
        $javaPath = Join-Path $JdkInstallDirectory 'bin\java.exe'
        $javacPath = Join-Path $JdkInstallDirectory 'bin\javac.exe'
        $releasePath = Join-Path $JdkInstallDirectory 'release'
        $releaseLine = 'JAVA_VERSION не найден'
        if (Test-Path -LiteralPath $releasePath -PathType Leaf) {
            $foundRelease = Get-Content -LiteralPath $releasePath | Where-Object { $_ -match '^JAVA_VERSION=' } | Select-Object -First 1
            if ($foundRelease) { $releaseLine = [string]$foundRelease }
        }
        throw ('JDK распакован, но итоговая проверка не прошла. java.exe=' + (Test-Path -LiteralPath $javaPath) + '; javac.exe=' + (Test-Path -LiteralPath $javacPath) + '; ' + $releaseLine + '; путь=' + $JdkInstallDirectory)
    }
    Write-Host ('[SUCCESS] JDK 17 установлен локально: ' + $installed.Home) -ForegroundColor Green
    return $installed
}

function Install-GradleLocally {
    Ensure-DownloadFolders
    Write-Section ('Скачивание и установка Gradle ' + $GradleVersion)
    $zipPath = Join-Path $DownloadDirectory ('gradle-' + $GradleVersion + '-bin.zip')
    Download-FileWithRetry -Url $GradleUrl -Destination $zipPath -Description ('Gradle ' + $GradleVersion + ' (официальный ZIP)')

    Write-Host '[CHECK] Проверяю официальный SHA-256 архива Gradle...' -ForegroundColor Cyan
    $actualHash = (Get-FileHash -LiteralPath $zipPath -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($actualHash -ne $GradleSha256) {
        Remove-Item -LiteralPath $zipPath -Force -ErrorAction SilentlyContinue
        throw 'Контрольная сумма Gradle не совпала. Архив удалён; запуск сборки остановлен для безопасности.'
    }
    Write-Host '[OK] Контрольная сумма Gradle совпала.' -ForegroundColor Green

    $stagingPath = Join-Path $ToolsDirectory '.gradle-extract-temp'
    try {
        Write-Host '[INSTALL] Распаковываю Gradle в папку tools...' -ForegroundColor Cyan
        Expand-ZipToDirectory -ZipPath $zipPath -DestinationPath $stagingPath
        $extractedHome = Join-Path $stagingPath ('gradle-' + $GradleVersion)
        if (-not (Test-Path -LiteralPath (Join-Path $extractedHome 'bin\gradle.bat') -PathType Leaf)) {
            throw 'В скачанном архиве не найден bin\gradle.bat.'
        }
        if (Test-Path -LiteralPath $GradleInstallDirectory) {
            Remove-Item -LiteralPath $GradleInstallDirectory -Recurse -Force
        }
        Move-Item -LiteralPath $extractedHome -Destination $GradleInstallDirectory
    }
    finally {
        if (Test-Path -LiteralPath $stagingPath) { Remove-Item -LiteralPath $stagingPath -Recurse -Force -ErrorAction SilentlyContinue }
        if (Test-Path -LiteralPath $zipPath) { Remove-Item -LiteralPath $zipPath -Force -ErrorAction SilentlyContinue }
    }

    $installed = Test-GradleHome $GradleInstallDirectory
    if (-not $installed) { throw 'Gradle распакован, но проверка gradle --version не прошла.' }
    Write-Host ('[SUCCESS] Gradle установлен локально: ' + $installed.Home) -ForegroundColor Green
    return $installed
}

function Find-OrInstall-Jdk {
    foreach ($candidate in (Get-JdkCandidates)) {
        $found = Test-JdkHome $candidate
        if ($found) {
            Write-Host ('[OK] Найден установленный JDK 17: ' + $found.Home) -ForegroundColor Green
            return $found
        }
    }
    Write-Host '[INFO] JDK 17 не найден. Сейчас скачаю и распакую его автоматически.' -ForegroundColor Yellow
    return (Install-Jdk17Locally)
}

function Find-OrInstall-Gradle {
    foreach ($candidate in (Get-GradleCandidates)) {
        $found = Test-GradleHome $candidate
        if ($found) {
            Write-Host ('[OK] Найден установленный Gradle: ' + $found.Home) -ForegroundColor Green
            return $found
        }
    }
    Write-Host ('[INFO] Gradle 8.x не найден. Сейчас скачаю Gradle ' + $GradleVersion + ' автоматически.') -ForegroundColor Yellow
    return (Install-GradleLocally)
}


function Copy-DirectoryContents {
    param(
        [Parameter(Mandatory = $true)][string]$Source,
        [Parameter(Mandatory = $true)][string]$Destination
    )
    if (-not (Test-Path -LiteralPath $Source -PathType Container)) {
        throw ('Не найдена папка исходников: ' + $Source)
    }
    if (-not (Test-Path -LiteralPath $Destination -PathType Container)) {
        New-Item -ItemType Directory -Path $Destination -Force | Out-Null
    }
    Get-ChildItem -LiteralPath $Source -Force | ForEach-Object {
        Copy-Item -LiteralPath $_.FullName -Destination $Destination -Recurse -Force
    }
}

function Write-NewBuildLogText {
    param(
        [Parameter(Mandatory = $true)][string]$Path,
        [long]$Offset = 0
    )
    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) { return $Offset }
    $stream = $null
    try {
        $stream = [System.IO.File]::Open(
            $Path,
            [System.IO.FileMode]::Open,
            [System.IO.FileAccess]::Read,
            [System.IO.FileShare]::ReadWrite
        )
        if ($stream.Length -le $Offset) { return $Offset }
        [void]$stream.Seek($Offset, [System.IO.SeekOrigin]::Begin)
        $buffer = New-Object byte[] 16384
        while (($read = $stream.Read($buffer, 0, $buffer.Length)) -gt 0) {
            $chunk = [System.Text.Encoding]::Default.GetString($buffer, 0, $read)
            if ($chunk.Length -gt 0) { Write-Host -NoNewline $chunk }
            $Offset += $read
        }
        return $Offset
    }
    catch {
        # The Gradle process may have the log open at the same moment.
        return $Offset
    }
    finally {
        if ($stream) { $stream.Dispose() }
    }
}

function Invoke-GradleBuildV12 {
    param(
        [Parameter(Mandatory = $true)][string]$GradleBat,
        [Parameter(Mandatory = $true)][string]$WorkingDirectory,
        [Parameter(Mandatory = $true)][string]$LogFile
    )
    $cmdExe = $env:ComSpec
    if ([string]::IsNullOrWhiteSpace($cmdExe) -or -not (Test-Path -LiteralPath $cmdExe -PathType Leaf)) {
        $cmdExe = Join-Path $env:SystemRoot 'System32\cmd.exe'
    }
    if (-not (Test-Path -LiteralPath $cmdExe -PathType Leaf)) {
        throw 'Не найден cmd.exe для безопасного запуска Gradle.'
    }

    # A unique, brand-new workspace is used for each run. There is no old
    # build directory to clean, so we deliberately run `build`, NOT `clean build`.
    # cmd.exe merges stdout and stderr into a file. This avoids PowerShell 5.1
    # NativeCommandError conversion for normal Gradle/Forge stderr messages.
    $cmdArguments = '/d /s /c ""{0}" --no-daemon --console=plain --stacktrace --warning-mode all build > "{1}" 2>&1"' -f $GradleBat, $LogFile
    $startInfo = New-Object System.Diagnostics.ProcessStartInfo
    $startInfo.FileName = $cmdExe
    $startInfo.Arguments = $cmdArguments
    $startInfo.WorkingDirectory = $WorkingDirectory
    $startInfo.UseShellExecute = $false
    $startInfo.CreateNoWindow = $true

    $process = New-Object System.Diagnostics.Process
    $offset = [long]0
    try {
        $process.StartInfo = $startInfo
        if (-not $process.Start()) { throw 'Не удалось запустить процесс Gradle.' }
        Write-Host '[INFO] Gradle выполняется. Вывод поступает в это окно и одновременно записывается в лог.' -ForegroundColor Cyan
        while (-not $process.HasExited) {
            $offset = Write-NewBuildLogText -Path $LogFile -Offset $offset
            Start-Sleep -Milliseconds 250
            $process.Refresh()
        }
        $process.WaitForExit()
        $offset = Write-NewBuildLogText -Path $LogFile -Offset $offset
        return [int]$process.ExitCode
    }
    finally {
        $process.Dispose()
    }
}

function Get-V12BuildWorkspace {
    param([string]$Timestamp)
    $projectFull = [System.IO.Path]::GetFullPath($ProjectRoot).TrimEnd('\')
    $candidateBase = $BuildWorkspaceBase
    $candidateFull = [System.IO.Path]::GetFullPath($candidateBase)
    $isInsideProject = $candidateFull.StartsWith(($projectFull + '\'), [System.StringComparison]::OrdinalIgnoreCase)
    $isOneDrive = $candidateFull -match '(?i)(^|[\\/])OneDrive([\\/]|$)'
    if ($isInsideProject -or $isOneDrive) {
        $candidateBase = Join-Path $env:TEMP 'VEILBOUND\1.3.2\workspaces\v12_11'
        $candidateFull = [System.IO.Path]::GetFullPath($candidateBase)
    }
    $isInsideProject = $candidateFull.StartsWith(($projectFull + '\'), [System.StringComparison]::OrdinalIgnoreCase)
    $isOneDrive = $candidateFull -match '(?i)(^|[\\/])OneDrive([\\/]|$)'
    if ($isInsideProject -or $isOneDrive) {
        throw ('Не удалось выбрать безопасную папку сборки вне проекта/OneDrive: ' + $candidateFull)
    }
    if (-not (Test-Path -LiteralPath $candidateFull -PathType Container)) {
        New-Item -ItemType Directory -Path $candidateFull -Force | Out-Null
    }
    return (Join-Path $candidateFull ('workspace_' + $Timestamp))
}

try {
    Write-Section 'VEILBOUND 1.3.2 — AUTO BUILD v12.11'
    Write-Host '[SCRIPT VERSION] 12.11.0' -ForegroundColor Green
    Write-Host ('[SCRIPT PATH] ' + $PSCommandPath) -ForegroundColor DarkGray
    Write-Host ('[PROJECT ROOT] ' + $ProjectRoot)
    Write-Host '[BUILD MODE] Fresh local workspace; no :clean task; no writes to project\build.' -ForegroundColor Cyan
    Write-Host '[LAUNCHER] Use BUILD_VEILBOUND_V12_11.bat for this version.' -ForegroundColor Yellow

    Ensure-DownloadFolders
    $jdk = $null
    $gradle = $null

    if (Test-Path -LiteralPath $ConfigFile -PathType Leaf) {
        try {
            $saved = Get-Content -LiteralPath $ConfigFile -Raw | ConvertFrom-Json
            $savedJdk = Test-JdkHome ([string]$saved.JAVA_HOME)
            if ($savedJdk) { $jdk = $savedJdk }
            $savedGradle = Test-GradleHome ([string]$saved.GRADLE_HOME)
            if ($savedGradle) { $gradle = $savedGradle }
            if ($jdk -and $gradle) {
                Write-Host '[OK] Используются проверенные JDK и Gradle из предыдущей установки.' -ForegroundColor Green
            }
        }
        catch {
            Write-Host ('[WARN] Не удалось использовать сохранённые пути: ' + $_.Exception.Message) -ForegroundColor Yellow
        }
    }

    if (-not $jdk) {
        Write-Section 'Шаг 1/3 — поиск или установка JDK 17'
        $jdk = Find-OrInstall-Jdk
    }
    $env:JAVA_HOME = $jdk.Home
    $env:PATH = (Join-Path $jdk.Home 'bin') + ';' + $env:PATH
    Write-Host ('[OK] JAVA_HOME = ' + $jdk.Home) -ForegroundColor Green
    Write-Host ('[OK] ' + $jdk.JavacOutput)

    if (-not $gradle) {
        Write-Section 'Шаг 2/3 — поиск или установка Gradle 8.x'
        $gradle = Find-OrInstall-Gradle
    }
    $env:GRADLE_HOME = $gradle.Home
    $env:PATH = (Join-Path $gradle.Home 'bin') + ';' + $env:PATH
    $gradleBat = Join-Path $gradle.Home 'bin\gradle.bat'
    Write-Host ('[OK] GRADLE_HOME = ' + $gradle.Home) -ForegroundColor Green
    Write-Host ('[OK] ' + $gradle.Version)

    $config = [pscustomobject]@{
        JAVA_HOME = $jdk.Home
        GRADLE_HOME = $gradle.Home
        JDK_VERSION = '17'
        GRADLE_VERSION = $gradle.Version
        savedAt = (Get-Date).ToString('s')
        installer = 'VEILBOUND_BUILD_V12'
    }
    $config | ConvertTo-Json | Set-Content -LiteralPath $ConfigFile -Encoding UTF8
    Write-Host ('[OK] Пути сохранены: ' + $ConfigFile) -ForegroundColor Green

    Write-Section 'Шаг 3/3 — сборка Forge 1.20.1 в отдельной папке'
    $timestamp = Get-Date -Format 'yyyyMMdd_HHmmss_fff'
    if (-not (Test-Path -LiteralPath $LogDirectory -PathType Container)) {
        New-Item -ItemType Directory -Path $LogDirectory -Force | Out-Null
    }
    $logFile = Join-Path $LogDirectory ('build_v12_11_' + $timestamp + '.log')
    $workspaceRoot = Get-V12BuildWorkspace -Timestamp $timestamp
    New-Item -ItemType Directory -Path $workspaceRoot -Force | Out-Null

    $projectFull = [System.IO.Path]::GetFullPath($ProjectRoot).TrimEnd('\')
    $workspaceFull = [System.IO.Path]::GetFullPath($workspaceRoot).TrimEnd('\')
    if ($workspaceFull.StartsWith(($projectFull + '\'), [System.StringComparison]::OrdinalIgnoreCase)) {
        throw 'Защитная проверка не пройдена: рабочая папка оказалась внутри исходного проекта.'
    }
    if ($workspaceFull -match '(?i)(^|[\\/])OneDrive([\\/]|$)') {
        throw 'Защитная проверка не пройдена: рабочая папка попала в OneDrive.'
    }

    Write-Host ('[BUILD SCRIPT] ' + $PSCommandPath) -ForegroundColor DarkGray
    Write-Host ('[SOURCE PROJECT] ' + $ProjectRoot) -ForegroundColor Cyan
    Write-Host ('[ACTUAL GRADLE WORKDIR] ' + $workspaceFull) -ForegroundColor Green
    Write-Host ('[GRADLE EXECUTABLE] ' + $gradleBat) -ForegroundColor Cyan
    Write-Host ('[BUILD LOG] ' + $logFile) -ForegroundColor Cyan

    foreach ($requiredFile in @('build.gradle', 'settings.gradle', 'gradle.properties')) {
        $sourceFile = Join-Path $ProjectRoot $requiredFile
        if (-not (Test-Path -LiteralPath $sourceFile -PathType Leaf)) {
            throw ('В проекте отсутствует обязательный файл: ' + $requiredFile)
        }
        Copy-Item -LiteralPath $sourceFile -Destination $workspaceRoot -Force
    }

    foreach ($directoryName in @('src', 'gradle', 'buildSrc')) {
        $sourceDirectory = Join-Path $ProjectRoot $directoryName
        if (Test-Path -LiteralPath $sourceDirectory -PathType Container) {
            $destinationDirectory = Join-Path $workspaceRoot $directoryName
            Copy-DirectoryContents -Source $sourceDirectory -Destination $destinationDirectory
        }
        elseif ($directoryName -eq 'src') {
            throw 'В проекте отсутствует папка src с исходниками мода.'
        }
    }

    $sourceCount = @(Get-ChildItem -LiteralPath (Join-Path $ProjectRoot 'src') -File -Recurse -Force).Count
    $workspaceCount = @(Get-ChildItem -LiteralPath (Join-Path $workspaceRoot 'src') -File -Recurse -Force).Count
    if ($sourceCount -ne $workspaceCount) {
        throw ('Копирование исходников неполное: исходников ' + $sourceCount + ', в рабочей копии ' + $workspaceCount)
    }
    Write-Host ('[OK] Исходники скопированы: ' + $workspaceCount + ' файлов.') -ForegroundColor Green

    Write-Host ''
    Write-Host 'Команда: gradle --no-daemon --console=plain --stacktrace --warning-mode all build' -ForegroundColor Cyan
    Write-Host '[INFO] Задача clean намеренно не запускается: используется новая пустая рабочая папка.' -ForegroundColor Yellow
    Write-Host '[INFO] Исходная папка проекта и её build не очищаются, не удаляются и не используются Gradle.' -ForegroundColor Green
    Write-Host ('-' * 72)

    $buildExitCode = Invoke-GradleBuildV12 -GradleBat $gradleBat -WorkingDirectory $workspaceRoot -LogFile $logFile
    Write-Host ('-' * 72)
    $projectLogCopy = Publish-BuildLog $logFile

    if ($buildExitCode -ne 0) {
        Write-Host ('[BUILD FAILED] Gradle завершился с кодом ' + $buildExitCode) -ForegroundColor Red
        Write-Host ('[LOG] ' + $logFile) -ForegroundColor Yellow
        if ($projectLogCopy) { Write-Host ('[LOG COPY] ' + $projectLogCopy) -ForegroundColor Yellow }
        exit $buildExitCode
    }

    $jarDirectory = Join-Path $workspaceRoot 'build\libs'
    $jars = @()
    if (Test-Path -LiteralPath $jarDirectory -PathType Container) {
        $jars = @(Get-ChildItem -LiteralPath $jarDirectory -Filter '*.jar' -File |
            Where-Object { $_.Name -notmatch '(?i)(sources|javadoc)' } |
            Sort-Object LastWriteTime -Descending)
    }
    if ($jars.Count -eq 0) {
        throw ('Gradle завершился с кодом 0, но JAR не найден в ' + $jarDirectory)
    }

    $distDirectory = Join-Path $ProjectRoot 'dist'
    if (-not (Test-Path -LiteralPath $distDirectory -PathType Container)) {
        New-Item -ItemType Directory -Path $distDirectory -Force | Out-Null
    }
    $selectedJar = $jars | Select-Object -First 1
    $destinationJar = Join-Path $distDirectory $selectedJar.Name
    Copy-Item -LiteralPath $selectedJar.FullName -Destination $destinationJar -Force

    Write-Section 'BUILD SUCCESSFUL — VEILBOUND JAR СОЗДАН'
    Write-Host ('[SUCCESS] JAR: ' + $destinationJar) -ForegroundColor Green
    Write-Host ('[WORKSPACE] ' + $workspaceRoot) -ForegroundColor Cyan
    Write-Host ('[LOG] ' + $logFile) -ForegroundColor Cyan
    if ($projectLogCopy) { Write-Host ('[LOG COPY] ' + $projectLogCopy) -ForegroundColor Cyan }
    exit 0
}
catch {
    Write-Host ''
    Write-Host ('[FATAL] ' + $_.Exception.Message) -ForegroundColor Red
    Write-Host '[INFO] Проверь указанный выше путь к логу и сохранённую рабочую копию.' -ForegroundColor Yellow
    Write-Host '[INFO] Исходная папка проекта и старая папка build не очищаются.' -ForegroundColor Green
    exit 1
}