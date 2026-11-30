kparam(
    [switch]$Detailed,
    [switch]$Coverage
)

$ErrorActionPreference = 'Stop'

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

$projects = @(
    '.\AuthService.Tests\AuthService.Tests.csproj',
    '.\BookingService.Tests\BookingService.Tests.csproj',
    '.\FlightService.Tests\FlightService.Tests.csproj',
    '.\PaymentService.Tests\PaymentService.Tests.csproj',
    '.\NotificationService.Tests\NotificationService.Tests.csproj'
)

$verbosity = if ($Detailed) { 'detailed' } else { 'minimal' }
$failed = @()

Write-Host ''
Write-Host 'Running backend test projects...' -ForegroundColor Cyan
Write-Host "Root: $root" -ForegroundColor DarkGray

foreach ($project in $projects) {
    Write-Host ''
    Write-Host "=== Testing: $project ===" -ForegroundColor Yellow

    $args = @('test', $project, '-v', $verbosity)
    if ($Coverage) {
        $args += '--collect:XPlat Code Coverage'
    }

    & dotnet @args

    if ($LASTEXITCODE -ne 0) {
        $failed += $project
        Write-Host "FAILED: $project" -ForegroundColor Red
    }
    else {
        Write-Host "PASSED: $project" -ForegroundColor Green
    }
}

Write-Host ''
if ($failed.Count -gt 0) {
    Write-Host 'Test run completed with failures.' -ForegroundColor Red
    $failed | ForEach-Object { Write-Host " - $_" -ForegroundColor Red }
    exit 1
}

Write-Host 'All backend test projects passed.' -ForegroundColor Green
exit 0
