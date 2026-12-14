# ArcVault verification

## Current workflow

All 26 offline tests passed with `node --test tests/sheets.test.cjs`. They cover the single Mistral request configuration, prompt consistency, routing, invalid output, escalation boundaries, queue records, Sheets mapping and retries. No live model or Google requests were made in this check.

On December 14, 2026, the published workflow processed all five official samples with local Mistral and Google Sheets enabled (executions 203–207). Each HTTP 200 response matched the local queue file and the Sheets node's 15-column output contained an identical `record_json`. The spreadsheet was not independently read back. [The five responses](../results.json) preserve the model outputs unchanged.

Four of five categories and destinations matched the intended handling. The individual 403 login failure was incorrectly escalated as an active outage. All five confidence scores were 0.95. The invoice and SSO question received High and Medium priority respectively, above the expected Medium and Low.

## Prior Google Sheets integration checks

### Recorded results

| Check | Passed | Failed | Scope |
| --- | ---: | ---: | --- |
| Node offline suite | 24 | 0 | 20 requested scenarios plus prompt consistency, wiring, exhausted retries and combined reasons |
| Official sample replay | 5 | 0 | Isolated n8n and real Ollama, Sheets disabled. Each HTTP 200 response matched the local JSON |
| Category and routing agreement | 4 | 1 | The login failure was classified as Technical Question and sent to IT/Security instead of Engineering |
| Priority agreement | 3 | 2 | Feature suggestion and setup question received Medium instead of the prior Low reference |
| Escalation agreement | 5 | 0 | Only the ongoing dashboard outage escalated |
| Isolated n8n 2.50.9 import | 1 | 0 | Portable workflow, no OAuth needed |
| Isolated webhook smoke run | 6 | 0 | Temporary test copy with fixture nodes replacing model and Sheets |
| Google Sheets header readback | 2 | 0 | Drive connector read A1:O2 on Tickets and Tickets_Test |

The live procedure below covers additional checks such as spreadsheet readback and failure handling. The [AI evaluation](../evaluation/evaluation-report.md) runs separately and sends no tickets to Google.

Run `node --test tests/sheets.test.cjs` from the project root. Tested with Node 24.14.0 and the Windows npm installation of n8n 2.50.9. For a different installation set `N8N_HOME` to the n8n package directory containing node_modules/n8n-nodes-base. Only run against a trusted workflow export because the suite executes its JavaScript.

The suite uses the exported code, expressions and the installed Sheets router. It simulates n8n context and Google's HTTP responses, including a lost acknowledgement after append. It checks RAW on append and update, JSON equality, column types and temporary file round trips. It does not use credentials, modify the spreadsheet or run an LLM.

The separate engine smoke run exercised real Webhook, IF, Code, Convert to File, disk, Wait and response nodes. Missing and blank inputs returned 400. Success and recovery after an initial 503 returned 200. Simulated 401 and persistent 503 returned sanitized 503 responses. Four local JSON files existed for the four valid inputs, one per execution. The isolated instance was stopped.

## Live verification after authorization

1. Follow the [README](../README.md) to connect a Google account. In the unpublished draft use Tickets_Test. Check the initial row count and confirm all 15 headers. Use synthetic data only. For repeated automated POSTs use a separate n8n profile with its own output directory and port, publish only there and point the README function at that instance. Never publish test fixtures to the operational workflow.
2. With the normal model, replay the five original messages using the README. Inspect the corresponding executions and five new IDs. Compare the category, priority, confidence, destination and summary against the actual webhook responses. The outage should escalate. Confirm each record_json parses and matches both the response and the queue file ending in the execution ID. Check G is numeric and I contains the serialized extracted_entities array and M is Boolean.
3. Send two more requests sequentially using the same source and a literal multiline message beginning with `=1+2`. Verify two distinct IDs, original newlines and literal text in D. Check ISFORMULA on the D cells from the scratch sheet returns FALSE. Inspect I for JSON arrays. POST `{}` and `{"message":"  "}` separately and verify HTTP 400, unchanged row count and no files.
4. For exact boundaries use manual test executions. Pin this single output item on **Triage with Mistral** in the draft using the output editor. Start **Execute Workflow** before each test POST to the test URL. Verify Billing with no escalation at both thresholds.

```json
[
  {
    "message": {
      "content": "{\"category\":\"Billing Issue\",\"priority\":\"Medium\",\"confidence\":0.7,\"extracted_entities\":[\"1200\",\"700\"],\"urgency_signal\":\"None stated\",\"summary\":{\"first\":\"The customer reports a charge of $1200.\",\"second\":\"The agreed price was $700.\"},\"active_disruption\":false,\"charged\":\"1200\",\"expected\":\"700\",\"stated_difference\":\"\"}"
    }
  }
]
```

5. Change only confidence to 0.69, then restore it and change expected to 699.99. Both runs should escalate. Pin `[{"error":"offline"}]` then `[{"message":{"content":"{"}}]` to simulate failed and malformed inference. Confirm Human Escalation, blank summary and confidence cells and JSON nulls. Remove the pins.
6. Simulate a transient write failure and verify the retry uses the same execution ID. Check for one matching ticket_id in Tickets_Test. A new execution creates a new ID. Use a nonexistent worksheet name once to verify a 503, a matching local file and no new row. Restore Tickets_Test. For a permission check, use a separate test account without edit rights. Do not revoke operational access.
7. For controlled transient and authentication errors use the offline transport fixtures. Do not exhaust real API quotas. To repeat the engine retry smoke test in a disposable copy, temporarily substitute a Code node named Save to Google Sheets with **Continue (using error output)** and the same two connections. Run `if ($runIndex === 0) throw new Error('503'); return $input.all();` for recovery, then `throw new Error('503');` for exhaustion and `throw new Error('401');` for immediate failure. Expect two, two and one attempts respectively. Discard the test copy. Recheck the native node, credential, RAW setting and Tickets tab before publishing the clean export.
