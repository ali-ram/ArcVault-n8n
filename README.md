# ArcVault

One self-hosted n8n workflow classifies and summarizes each valid ticket with one local Mistral 7B call. JavaScript validates the result and applies routing and escalation rules. The workflow saves the ticket locally, upserts it in Google Sheets and returns the same twelve fields through the webhook.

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

1. Open [n8n](http://localhost:5689) and complete local owner setup if prompted. Back up any unsaved editor changes. Open the existing ArcVault draft or create a workflow on a fresh instance. Replace the draft canvas with the updated export using **Import from File** from the workflow menu. Choose `workflows/arcvault-triage.json`. Check for exactly one Intake and the two Sheets steps. Keep the previous published version active during manual tests. Only one workflow can own the production path.
2. In **Triage with Mistral**, check the JSON body model tag `mistral-local:v0.3` against the tags response. Change it only if your local Mistral Instruct tag differs.
3. In **Save JSON locally**, replace `C:/Users/ar816/Projects/ArcVault-n8n/output/` if needed with the absolute output directory using forward slashes and a trailing slash. Keep the rest of the expression.
4. Configure Google Sheets before publishing. The portable export has a placeholder document ID and no credential binding.

## Connect Google Sheets

1. Open [Google Cloud Console](https://console.cloud.google.com/), select or create a project and enable **Google Sheets API** and **Google Drive API** under **APIs & Services → Library**.
2. In **Google Auth Platform**, set up branding with an app name and support and developer email addresses. Choose Internal for an eligible organization or External for a personal account. During external testing add the account that will authorize n8n under **Audience → Test users**. Configure data access for the scopes requested by the Google Sheets credential. Follow [n8n's OAuth guide](https://docs.n8n.io/integrations/builtin/credentials/google/oauth-single-service/).
3. In **Save to Google Sheets**, choose OAuth2 and create a **Google Sheets OAuth2 API** credential. Copy its displayed OAuth Redirect URL exactly. For this local setup it normally resembles `http://localhost:5689/rest/oauth2-credential/callback`.
4. In Google Auth Platform → Clients, create a **Web application** OAuth client. Add that URL under **Authorized redirect URIs** and save. Paste the client ID and secret only into the n8n credential form. Click **Sign in with Google**, select an account with edit access to the spreadsheet, review the permissions, authorize and save. The Drive connector used to prepare the sheet does not authorize n8n.
5. In **ArcVault - Support Ticket Triage**, archive any tabs with different headers before switching. Create blank **Tickets** and **Tickets_Test** tabs and import [tickets.csv](docs/tickets.csv) into A1:O1 on each. Do not relabel existing data in place.

```csv
ticket_id,created_at,source,raw_message,category,priority,confidence,core_issue,extracted_entities,urgency_signal,summary,routing_destination,escalation_flag,escalation_reason,record_json
```

6. In **Save to Google Sheets**, choose **Document → By ID**. Replace `REPLACE_WITH_SPREADSHEET_ID` with the portion of the spreadsheet URL between `/d/` and `/edit`. Set **Sheet → By Name** to `Tickets_Test` initially. Retain **Append or Update Row**, matching on `ticket_id`, manual mapping and **Cell Format → Let n8n format** (`RAW`). If refreshing fields resets mappings, restore all 15 expressions from the export. See [field mapping](docs/architecture.md#sheets-field-mapping).
7. Use **Execute Workflow** to listen once and run the example below with `/webhook-test/` in place of `/webhook/`. Verify a row in Tickets_Test, a matching local file and a JSON response. Repeat the listener step for every manual request. Complete [integration checks](tests/RESULTS.md) before switching to **Tickets**, saving and publishing. Inspect published runs under **Executions**.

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

[results.json](results.json) contains the five original assessment requests processed by the published workflow with local Mistral and Google Sheets enabled. The first record below shows a false escalation. Mistral interpreted one user's 403 login error as an active outage. The message supports a Bug Report for Engineering and gives no evidence of wider disruption.

```json
{
  "source": "Email",
  "raw_message": "Hi, I tried logging in this morning and keep getting a 403 error. My account is arcvault.io/user/jsmith. This started after your update last Tuesday.",
  "category": "Incident/Outage",
  "priority": "Medium",
  "confidence": 0.95,
  "core_issue": "The customer reports a 403 error when trying to log in to their account arcvault.io/user/jsmith.",
  "extracted_entities": [
    "403 error",
    "arcvault.io/user/jsmith",
    "Tuesday"
  ],
  "urgency_signal": "The incident started after your update last Tuesday",
  "summary": "The customer reports a 403 error when trying to log in to their account arcvault.io/user/jsmith. The incident started after your update last Tuesday.",
  "escalation_flag": true,
  "routing_destination": "Human Escalation",
  "escalation_reason": "Active service disruption"
}
```

The webhook, local JSON and `record_json` contain the same twelve fields. `core_issue` is the first summary sentence. `escalation_reason` lists all matching reasons or is null. Google Sheets adds `ticket_id` and `created_at` as separate columns. **Merge** waits for both writes before returning the ticket.

Missing or blank messages return 400 without writing. A failed Sheets operation returns 503 with a body such as `{"ticket_id":"AV-123","status":"sheets_write_failed","local_saved":true}`. Look for `output/<queue>/*-123.json` and check column A before resubmitting. One transient retry reuses the ID. A new POST creates a new ID. Model failures still reach both destinations as human escalations with blank analysis cells and original JSON nulls.

## Tests and replay

The entire [system prompt](docs/prompt-documentation.md) is embedded in **Triage with Mistral**. Its two labeled examples illustrate how questions can report a malfunction or a billing problem. The customer message is sent separately as `{{ $json.body.message }}`. This keeps channel information and reference labels out of the model input. The examples may bias predictions toward similar cases, so check category confusion and priority agreement after prompt changes.

For one pooled Mistral-only evaluation across all 300 synthetic cases, run `python evaluation/evaluate.py` with Python 3.10+, Node.js and local Ollama. It reads the exported workflow and writes the [evaluation report](evaluation/evaluation-report.md) without calling the webhook or writing tickets. The script ignores legacy split tags and reports macro F1, precision and recall across all five categories. Use the same dataset revision when comparing runs.

Run `node --test tests/sheets.test.cjs` from this repository with the installed n8n package. These tests use mocked provider responses and deterministic model fixtures. See [results and live test procedure](tests/RESULTS.md) for prerequisites and remaining checks.

**Use Tickets_Test for replay.** Run the following only on an isolated instance published with that tab selected. Never point bulk evaluation traffic at Tickets.

Use the original inputs in [results.json](results.json) with the function above. Only source and message are sent. Each replay writes fresh files under `output/<queue>/` and leaves the submitted results unchanged.

```powershell
$records = Get-Content results.json -Raw -Encoding UTF8 | ConvertFrom-Json
$runs = foreach ($record in $records) {
  Submit-ArcVaultRequest $record.source $record.raw_message
}
$runs | ConvertTo-Json -Depth 8
```

See [prompt documentation](docs/prompt-documentation.md) and [architecture](docs/architecture.md) for model instructions, routing and escalation criteria.
