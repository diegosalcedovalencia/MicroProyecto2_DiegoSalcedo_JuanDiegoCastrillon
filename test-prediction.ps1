# Test script for image prediction endpoint
# Usage: .\test-prediction.ps1

param(
    [string]$ImagePath = "C:\Users\user\Downloads\avion.jpg",
    [string]$Uri = "http://localhost:8080/predict"
)

Write-Host "Testing prediction endpoint with image: $ImagePath"
Write-Host "Endpoint: $Uri"

# Check if image file exists
if (-not (Test-Path $ImagePath)) {
    Write-Error "Image file not found: $ImagePath"
    exit 1
}

try {
    # Create multipart form data boundary
    $boundary = "----WebKitFormBoundary$(Get-Random)"
    
    # Read the image file
    $imageBytes = [System.IO.File]::ReadAllBytes($ImagePath)
    $fileName = [System.IO.Path]::GetFileName($ImagePath)
    
    # Create multipart form data content
    $LF = "`n"
    $bodyLines = @(
        "--$boundary",
        "Content-Disposition: form-data; name=`"img`"; filename=`"$fileName`"",
        "Content-Type: image/jpeg",
        "",
        [System.Text.Encoding]::GetEncoding('iso-8859-1').GetString($imageBytes),
        "--$boundary--"
    )
    
    $body = $bodyLines -join $LF
    $bodyBytes = [System.Text.Encoding]::GetEncoding('iso-8859-1').GetBytes($body)
    
    # Send the request
    $response = Invoke-RestMethod -Uri $Uri -Method Post -Body $bodyBytes -ContentType "multipart/form-data; boundary=$boundary"
    
    Write-Host "Success!" -ForegroundColor Green
    Write-Host "Response:" -ForegroundColor Cyan
    $response | ConvertTo-Json -Depth 10
    
} catch {
    Write-Error "Request failed: $($_.Exception.Message)"
    if ($_.Exception.Response) {
        $statusCode = $_.Exception.Response.StatusCode
        Write-Host "Status Code: $statusCode" -ForegroundColor Red
        
        # Try to read response content
        try {
            $responseStream = $_.Exception.Response.GetResponseStream()
            $reader = New-Object System.IO.StreamReader($responseStream)
            $responseContent = $reader.ReadToEnd()
            Write-Host "Response Content:" -ForegroundColor Yellow
            Write-Host $responseContent
        } catch {
            Write-Host "Could not read response content"
        }
    }
}
