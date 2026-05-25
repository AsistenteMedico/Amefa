function New-HexSecret {
    param(
        [int]$ByteCount = 48
    )

    $bytes = New-Object byte[] $ByteCount
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try {
        $rng.GetBytes($bytes)
    } finally {
        if ($null -ne $rng) {
            $rng.Dispose()
        }
    }

    return ([System.BitConverter]::ToString($bytes).Replace("-", "")).ToLowerInvariant()
}

function Get-EnvFileContent {
    param(
        [string]$EnvPath
    )

    return [System.IO.File]::ReadAllText($EnvPath)
}

function Set-EnvFileContent {
    param(
        [string]$EnvPath,
        [string]$Content
    )

    $utf8NoBom = New-Object System.Text.UTF8Encoding($false)
    [System.IO.File]::WriteAllText($EnvPath, $Content, $utf8NoBom)
}

function Get-EnvVarValue {
    param(
        [string]$Content,
        [string]$Key
    )

    $pattern = "(?m)^$([regex]::Escape($Key))=(.*)$"
    $match = [regex]::Match($Content, $pattern)
    if ($match.Success) {
        return $match.Groups[1].Value.Trim()
    }

    return ""
}

function Set-EnvVarValue {
    param(
        [string]$Content,
        [string]$Key,
        [string]$Value
    )

    $pattern = "(?m)^$([regex]::Escape($Key))=.*$"
    $replacement = "$Key=$Value"
    if ([regex]::IsMatch($Content, $pattern)) {
        return [regex]::Replace(
            $Content,
            $pattern,
            [System.Text.RegularExpressions.MatchEvaluator]{ param($match) $replacement },
            1
        )
    }

    if ($Content.Length -gt 0 -and -not $Content.EndsWith("`r`n") -and -not $Content.EndsWith("`n")) {
        $Content += [Environment]::NewLine
    }

    return $Content + $replacement + [Environment]::NewLine
}

function Initialize-JwtSecrets {
    param(
        [string]$EnvPath
    )

    if (-not (Test-Path $EnvPath)) {
        throw "Missing env file: $EnvPath"
    }

    $content = Get-EnvFileContent -EnvPath $EnvPath
    $changed = $false

    $jwtSecret = Get-EnvVarValue -Content $content -Key "JWT_SECRET"
    if ([string]::IsNullOrWhiteSpace($jwtSecret) -or $jwtSecret -eq "CHANGE_ME_SECRET") {
        $jwtSecret = New-HexSecret
        $content = Set-EnvVarValue -Content $content -Key "JWT_SECRET" -Value $jwtSecret
        Write-Host "[OK] JWT_SECRET generated automatically" -ForegroundColor Green
        $changed = $true
    }

    $previousSecret = Get-EnvVarValue -Content $content -Key "JWT_PREVIOUS_SECRET"
    if (
        [string]::IsNullOrWhiteSpace($previousSecret) -or
        $previousSecret -eq "CHANGE_ME_PREVIOUS_SECRET" -or
        $previousSecret -eq $jwtSecret
    ) {
        do {
            $previousSecret = New-HexSecret
        } while ($previousSecret -eq $jwtSecret)

        $content = Set-EnvVarValue -Content $content -Key "JWT_PREVIOUS_SECRET" -Value $previousSecret
        Write-Host "[OK] JWT_PREVIOUS_SECRET generated automatically" -ForegroundColor Green
        $changed = $true
    }

    if ($changed) {
        Set-EnvFileContent -EnvPath $EnvPath -Content $content
    } else {
        Write-Host "[OK] JWT secrets already configured" -ForegroundColor Green
    }
}