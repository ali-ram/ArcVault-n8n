# ArcVault

One self-hosted n8n workflow generates ticket records with local Mistral 7B, evaluates them with Gemini and gives Mistral at most one revision. JavaScript selects the destination. The workflow writes the final record and a separate audit file locally, upserts the ticket in Google Sheets and returns the original ticket shape.

**Before publishing**, configure evaluator access and Google Sheets. Cloud review is enabled by default. Limit intake to authorized synthetic, nonconfidential messages. The export contains no credential bindings.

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
2. In **Triage with Mistral**, check the JSON body model tag `mistral-local:v0.3` in both Mistral nodes against the tags response. Change it only if your local Mistral Instruct tag differs.
3. In **Save to queue** and **Save audit**, replace `C:/Users/ar816/Projects/ArcVault-n8n/output/` if needed with the absolute output directory using forward slashes and a trailing slash. Keep the rest of the expression.
4. Complete both Google setups below before publishing. The portable export has a placeholder document ID and no credential binding.

## Configure the evaluator

1. Revoke any key previously pasted into chat. In [AI Studio](https://aistudio.google.com/apikey) create a replacement restricted to the Gemini API in a free-tier project without billing. Check [your project limits](https://ai.google.dev/gemini-api/docs/rate-limits) and [model pricing](https://ai.google.dev/gemini-api/docs/pricing). Free project access to a particular model can vary. The workflow never changes billing settings.
2. In **Gemini review** and **Final Gemini review**, select the same n8n Header Auth credential. Set the credential header name to `x-goog-api-key` and enter the new key as its value. Keep secrets out of the workflow JSON.
3. Both HTTP request bodies contain the same evaluator instruction, JSON schema and model (`gemini-3.8-flash`). If needed, set both to `gemini-3.5-flash-lite` after checking project access. Both validators use an inclusive threshold of 85. Keep their settings synchronized.
4. Restrict the endpoint before publishing. There is no cloud opt-out switch. The first Gemini request follows Mistral directly. A valid rejection triggers one correction and a second review. A failed model call or malformed result goes to Human Escalation. See the [review policy and comparison guide](docs/evaluator.md).
5. To update an existing deployment, import the revised [workflow](workflows/arcvault-triage.json), check both Gemini credentials, Sheets and disk paths, and test the two branches. Unpublish any older copy using the same path before publishing this version.

## Connect Google Sheets

1. Open [Google Cloud Console](https://console.cloud.google.com/), select or create a project and enable **Google Sheets API** and **Google Drive API** under **APIs & Services → Library**.
2. In **Google Auth Platform**, set up branding with an app name and support and developer email addresses. Choose Internal for an eligible organization or External for a personal account. During external testing add the account that will authorize n8n under **Audience → Test users**. Configure data access for the scopes requested by the Google Sheets credential. Follow [n8n's OAuth guide](https://docs.n8n.io/integrations/builtin/credentials/google/oauth-single-service/).
3. In **Save to Google Sheets**, choose OAuth2 and create a **Google Sheets OAuth2 API** credential. Copy its displayed OAuth Redirect URL exactly. For this local setup it normally resembles `http://localhost:5689/rest/oauth2-credential/callback`.
4. In Google Auth Platform → Clients, create a **Web application** OAuth client. Add that URL under **Authorized redirect URIs** and save. Paste the client ID and secret only into the n8n credential form. Click **Sign in with Google**, select an account with edit access to the spreadsheet, review the permissions, authorize and save. The Drive connector used to prepare the sheet does not authorize n8n.
5. In **ArcVault - Support Ticket Triage**, archive any tabs with different headers before switching. Create blank **Tickets** and **Tickets_Test** tabs and import [tickets.csv](docs/tickets.csv) into A1:K1 on each. Do not relabel existing data in place.

```csv
ticket_id,created_at,source,raw_message,category,priority,confidence,extracted_signal,summary,routing_destination,record_json
```

6. In **Save to Google Sheets**, choose **Document → By ID**. Replace `REPLACE_WITH_SPREADSHEET_ID` with the portion of the spreadsheet URL between `/d/` and `/edit`. Set **Sheet → By Name** to `Tickets_Test` initially. Retain **Append or Update Row**, matching on `ticket_id`, manual mapping and **Cell Format → Let n8n format** (`RAW`). If refreshing fields resets mappings, restore all 11 expressions from the export. See [field mapping](docs/architecture.md#sheets-field-mapping).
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

The **historical Mistral-only** records in [results.json](results.json) came from an isolated n8n replay with local Mistral and disk writes enabled. Google Sheets was disabled for that replay. The first response, shown below in the new eight-field format, shows a classification error. Mistral treated the login failure as a Technical Question and routed it to IT/Security. The expected classification was Bug Report with routing to Engineering.

```json
{
  "source": "Email",
  "raw_message": "Hi, I tried logging in this morning and keep getting a 403 error. My account is arcvault.io/user/jsmith. This started after your update last Tuesday.",
  "category": "Technical Question",
  "priority": "Medium",
  "confidence": 0.95,
  "extracted_signal": [
    "403",
    "arcvault.io/user/jsmith",
    "Tuesday"
  ],
  "summary": "The customer reports an account access issue with a 403 error. The customer's account is arcvault.io/user/jsmith and the issue started after the update last Tuesday.",
  "routing_destination": "IT/Security"
}
```

The webhook, local ticket and `record_json` share eight fields. `extracted_signal` is the array of entities from Mistral. Escalated tickets have `routing_destination` set to `Human Escalation`. Urgency remains internal to generation, review and auditing.

Missing or blank messages return 400 without writing. A failed Sheets operation returns 503 with a body such as `{"ticket_id":"AV-123","status":"sheets_write_failed","local_saved":true}`. Look for `output/<queue>/*-123.json` and check column A before resubmitting. One transient retry reuses the ID. A new POST creates a new ID. Model failures still reach both destinations as human escalations with blank analysis cells and original JSON nulls.

## Tests and replay

The system prompt in [prompt documentation](docs/prompt-documentation.md) must match the system message in **Triage with Mistral**. The model assesses priority from impact independently of category. The schema, routing and escalation rules are unchanged.

For the 300 synthetic cases, run `python evaluation/evaluate.py` with Python 3.10+, Node.js and local Ollama. It reads the exported workflow and writes the [evaluation report](evaluation/evaluation-report.md) without calling the webhook or writing tickets. The checked-in report predates edits to the reference labels. Compare results only against the same bank revision.

**Does Gemini help?** A single POST gives three measurements on the identical first prediction. The report counts fixed and regressed predictions, plus mean, median and p95 extra latency. Follow [comparison instructions](docs/evaluator.md#paired-evaluation) to approve the same cases for A (generator), B (one review) and C (bounded refinement). The historical 300-case report is a generator baseline only. It does not establish Gemini performance.

Run `node --test tests/*.test.cjs` and `python -B tests/test_compare.py` from this repository with the installed n8n package. These use mocked provider responses and deterministic model fixtures. See [results and live test procedure](tests/RESULTS.md) for prerequisites and remaining checks.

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
