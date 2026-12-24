$ErrorActionPreference = 'Stop'
$repoUrl = 'https://github.com/zverug32-ux/sptushonka-radar.git'
$branch = 'main'

function Invoke-Git {
    param([Parameter(ValueFromRemainingArguments = $true)][string[]]$GitArgs)
    & git @GitArgs
    if ($LASTEXITCODE -ne 0) {
        throw "Git command failed: git $($GitArgs -join ' ')"
    }
}

if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
    throw 'Git is not installed. Install Git for Windows, then run this script again.'
}

Set-Location -LiteralPath $PSScriptRoot

if (-not (Test-Path -LiteralPath '.git')) {
    Invoke-Git init
    Invoke-Git branch -M $branch
    Invoke-Git remote add origin $repoUrl
} else {
    $existingOrigin = (& git remote get-url origin 2>$null)
    if ($LASTEXITCODE -ne 0 -or -not $existingOrigin) {
        Invoke-Git remote add origin $repoUrl
    } elseif ($existingOrigin.Trim() -ne $repoUrl) {
        throw "This folder already points to another Git remote: $existingOrigin. Refusing to change it automatically."
    }
    $currentBranch = (& git branch --show-current).Trim()
    if ($currentBranch -ne $branch) {
        Invoke-Git branch -M $branch
    }
}

$remoteHeads = (& git ls-remote --heads origin)
if ($LASTEXITCODE -ne 0) {
    throw 'Could not contact GitHub. Check your internet connection and GitHub sign-in.'
}
if ($remoteHeads) {
    throw 'The GitHub repository is no longer empty. Nothing was pushed or overwritten. Use a normal Git pull/merge workflow instead.'
}

Invoke-Git add --all
& git diff --cached --quiet
if ($LASTEXITCODE -eq 0) {
    Write-Host 'There are no staged files to publish.' -ForegroundColor Yellow
    exit 0
}
if ($LASTEXITCODE -ne 1) {
    throw 'Could not inspect staged changes.'
}

$authorName = (& git config user.name 2>$null)
if (-not $authorName) {
    $authorName = Read-Host 'Name to show as the Git commit author'
    if (-not $authorName) { throw 'A commit author name is required.' }
    Invoke-Git config user.name $authorName
}
$authorEmail = (& git config user.email 2>$null)
if (-not $authorEmail) {
    $authorEmail = Read-Host 'Email for the Git commit (a GitHub noreply email is also fine)'
    if (-not $authorEmail) { throw 'A commit author email is required.' }
    Invoke-Git config user.email $authorEmail
}

Invoke-Git commit -m 'Initial release: SPT Web Radar 1.0.3'
Invoke-Git push --set-upstream origin $branch

Write-Host ''
Write-Host 'Published successfully:' -ForegroundColor Green
Write-Host 'https://github.com/zverug32-ux/sptushonka-radar'
