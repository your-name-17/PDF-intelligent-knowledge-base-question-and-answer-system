# 本地演示：先启动 uvicorn，再执行
#   .\scripts\demo_requests.ps1

$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$Base = "http://127.0.0.1:8000"

function Invoke-JsonPost([string]$Uri, [hashtable]$Body) {
    $json = $Body | ConvertTo-Json -Compress -Depth 6
    $bytes = [System.Text.Encoding]::UTF8.GetBytes($json)
    return Invoke-RestMethod -Method POST -Uri $Uri -ContentType "application/json; charset=utf-8" -Body $bytes
}

Write-Host "== GET /health ==" -ForegroundColor Cyan
Invoke-RestMethod "$Base/health" | ConvertTo-Json

$Pdf = Join-Path $PSScriptRoot "..\data\sample_handbook.pdf"
if (Test-Path $Pdf) {
    Write-Host "`n== POST /api/upload ==" -ForegroundColor Cyan
    curl.exe -s -X POST "$Base/api/upload?reset=true" -F "file=@$Pdf"
    Write-Host ""
} else {
    Write-Host "跳过 upload：找不到 $Pdf" -ForegroundColor Yellow
}

Write-Host "`n== POST /api/chat (mock) ==" -ForegroundColor Cyan
Invoke-JsonPost "$Base/api/chat" @{
    question = "年假最长可以一次请几天？"
    mock = $true
    session_id = "demo-session"
} | ConvertTo-Json -Depth 6

Write-Host "`n== POST /api/agent (mock) ==" -ForegroundColor Cyan
Invoke-JsonPost "$Base/api/agent" @{
    task = "帮我找最近关于 Agent 的技术进展，结合知识库总结并收藏值得读的文章"
    mock = $true
    session_id = "demo-session"
} | ConvertTo-Json -Depth 6

Write-Host "`n== GET /api/history ==" -ForegroundColor Cyan
Invoke-RestMethod "$Base/api/history?session_id=demo-session" | ConvertTo-Json -Depth 6
