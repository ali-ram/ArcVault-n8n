# ArcVault

One self-hosted n8n workflow classifies customer messages with local Mistral, writes each decision to a team queue and returns the saved record.

## Local setup

Tested on Windows with Node.js 24.14.0, n8n Community Edition 2.50.9 and Ollama 0.40.21. Use the existing Mistral 7B Instruct model. Check the local service with `Invoke-RestMethod http://localhost:11434/api/tags`. If stopped, run `ollama serve` in another terminal. On this machine the executable is `$env:LOCALAPPDATA\Programs\Ollama\ollama.exe`.

From the repository root in PowerShell, start n8n with access to the queue folders. Skip startup if the configured test instance is already running.

```powershell
'Engineering','Product','Billing','IT-Security','Human-Escalation' | ForEach-Object {
  New-Item -ItemType Directory -Force "output/$_" | Out-Null
}
$env:N8N_RESTRICT_FILE_ACCESS_TO = "$PWD/output"
$env:NODE_OPTIONS = '--dns-result-order=ipv4first'
$env:N8N_USER_FOLDER = "$PWD/.runtime"
$env:N8N_PORT = '5689'
$env:N8N_RUNNERS_BROKER_PORT = '5690'
n8n.cmd start
```

The separate profile and ports avoid conflicts with an existing n8n instance. IPv4 preference lets Node reach Ollama at `http://localhost:11434/api/chat`.

1. Open [n8n](http://localhost:5689) and complete local owner setup if prompted. Open ArcVault if already imported. Otherwise create a workflow and select **Import from File** from the workflow menu. Choose `workflows/arcvault-triage.json`.
2. In **Triage with Mistral**, check the JSON body model tag `mistral-local:v0.3` against the tags response. Change it only if your local Mistral Instruct tag differs.
3. In **Save to queue**, replace `C:/Users/ar816/Projects/ArcVault-n8n/output/` if needed with the absolute output directory using forward slashes and a trailing slash. Keep the rest of the expression.
4. Save and **Publish** to activate the production webhook. Inspect individual runs under **Executions**.

## Send a request

In a second PowerShell terminal at the repository root, run

```powershell
$url = 'http://localhost:5689/webhook/arcvault/intake'
function Submit-ArcVaultRequest($source, $message) {
  $body = @{source=$source; message=$message} | ConvertTo-Json
  Invoke-RestMethod -Method Post -Uri $url -ContentType 'application/json; charset=utf-8' -Body ([Text.Encoding]::UTF8.GetBytes($body))
}
Submit-ArcVaultRequest 'Email' 'How can I configure notifications?'
```

## Replay the five samples

Use the original inputs in [results.json](results.json) with the function above. Only source and message are sent. Each replay writes fresh files under `output/<queue>/` and leaves the submitted results unchanged.

```powershell
$records = Get-Content results.json -Raw -Encoding UTF8 | ConvertFrom-Json
$runs = foreach ($record in $records) {
  Submit-ArcVaultRequest $record.source $record.raw_message
}
$runs | ConvertTo-Json -Depth 8
```

See [prompt documentation](docs/prompt-documentation.md) and [architecture](docs/architecture.md) for model instructions, routing and escalation criteria.
