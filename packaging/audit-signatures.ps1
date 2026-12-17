param(
    [Parameter(Mandatory=$true)][string]$Manifest,
    [Parameter(Mandatory=$true)][string]$Output
)
$ErrorActionPreference = 'Stop'
$files = Get-Content -LiteralPath $Manifest -Raw | ConvertFrom-Json
$results = @(
    foreach ($file in $files) {
        $signature = Get-AuthenticodeSignature -LiteralPath $file.path
        [ordered]@{
            name = $file.name
            status = $signature.Status.ToString()
            sha256 = (Get-FileHash -LiteralPath $file.path -Algorithm SHA256).Hash.ToLower()
            publisher = if ($signature.SignerCertificate) { $signature.SignerCertificate.Subject } else { $null }
        }
    }
)
ConvertTo-Json -InputObject $results -Depth 4 | Set-Content -LiteralPath $Output -Encoding utf8
