# ArcVault architecture

## System design

A POST to `/webhook/arcvault/intake` starts one n8n execution. The IF node rejects missing, blank or non-string messages with HTTP 400. The original body stays in n8n. **Triage with Mistral** generates the first record. **Gemini review** sends the original message and candidate with its embedded instruction and schema. **Validate and score evaluation** reads the generator output directly, checks the candidate and evidence, and scores the review. **Refinement needed?** sends only a valid quality rejection to the second branch. All other outcomes go directly to routing.

**Refine with Mistral** uses the same system prompt and schema with the original ticket, prior candidate and corrections. **Final Gemini review** and **Validate final evaluation** repeat the [same checks](evaluator.md). **Select candidate or escalate** ranks non-vetoed candidates, preferring the first on ties. A winner below 85 supplies context for mandatory human review. A malformed result, model failure or two vetoes withhold predictions. Both generator error outputs lead to their respective validators. Neither branch loops. **Route and escalate** applies business policy even to accepted predictions.

The code joins the summary sentences and applies deterministic policy. The disk nodes write the ticket under its queue and a separate `output/review-AV-<execution-id>.json` audit containing `initial` and optional `final` results, `refined`, `status` and `selectedAttempt` (1, 2 or null). Results include candidate, score, field evidence, feedback, validation errors when present, available generation duration and reported token usage. Missing selection yields null analysis fields and routes the ticket to Human Escalation. Google Sheets receives the eight ticket fields plus ticket_id, created_at and record_json. The webhook returns that original ticket after a successful upsert. Invalid inputs bypass all writes.

## Sheets field mapping

Each manually mapped column references the identically named field from the first prepared row. This keeps values stable during a retry.

| Column | Field | Stored value |
| --- | --- | --- |
| A | ticket_id | AV- followed by n8n execution ID, text |
| B | created_at | UTC ISO 8601 text at row preparation |
| C | source | Channel text |
| D | raw_message | Original customer text including newlines |
| E | category | Model label |
| F | priority | Low, Medium or High, blank when unavailable |
| G | confidence | Number from 0 to 1 |
| H | extracted_signal | JSON text of the extracted_entities array |
| I | summary | Existing two-sentence summary |
| J | routing_destination | Final queue, including Human Escalation |
| K | record_json | JSON.stringify of the complete webhook record, preserving nulls |

Null fields display as empty cells, including the summary when analysis fails. [RAW input](https://developers.google.com/workspace/sheets/api/reference/rest/v4/ValueInputOption) keeps strings literal even if they begin with a formula character. Preserve this setting and reapply text safety if exporting to other spreadsheet tools.

## Routing logic

| Category | Queue | Responsibility |
| --- | --- | --- |
| Bug Report | Engineering | Repair existing functionality |
| Feature Request | Product | Evaluate enhancements |
| Billing Issue | Billing | Reconcile accounts |
| Technical Question | IT/Security | Advise on setup and access |
| Incident/Outage | Engineering | Investigate service reliability |

Only the code selects a queue. A resolved incident can reach Engineering directly. Mistral assesses priority from the stated impact independently of category. A workaround can reduce a bug's priority, while imminent suspension can raise a billing issue to High. Priority informs the receiving team and does not override routing or escalation.

## Escalation logic

Any matching rule sends a single file to Human Escalation.

- Confidence below 0.70 indicates enough uncertainty to warrant review. This is a heuristic based on model self-assessment.
- A reported active outage or significant disruption needs immediate human coordination regardless of confidence.
- A billing difference above $500 warrants review for financial impact. JavaScript converts USD strings to integer cents and takes the absolute difference between charged and agreed prices. If the pair is incomplete, only an explicitly reported difference qualifies. A total by itself is insufficient.

Equality at either threshold does not trigger that rule. If inference fails or no generated response passes validation and evaluation, the original request goes to human review with unavailable classification fields set to null.

## Write failures and privacy

The Sheets error output checks the first failure for HTTP 408, 429, 500, 502, 503 or 504 or a recognizable transient connection error. After three seconds the workflow retries the same prepared row once. Authorization, mapping, missing-sheet and unknown errors normally go directly to a sanitized HTTP 503. A second failure also returns 503. A missing credential can block activation before execution. Disk errors stop the workflow before Sheets and never claim a local save.

A lost acknowledgement may leave a row in Google even when the caller receives 503. Check the ticket ID against the local filename suffix and Tickets before recovery. Matching on ticket_id handles sequential repeats within one execution. Concurrent lookups and appends are not atomic. New webhook submissions or new executions get new IDs. Use one persistent n8n profile per operational sheet to avoid ID reuse after resets.

Customer text and identifiers leave the machine for Google. Limit sheet sharing to authorized staff, restrict file and execution-history access, store OAuth credentials only in n8n and apply a retention and deletion policy to all copies including backups. Use synthetic data on the test tab. Tabs share spreadsheet permissions.

## Production-scale considerations

Sheets is lightweight assessment storage with limited capacity and no transactional guarantee across disk and Google. Upsert reads grow with the sheet. Monitor [API quotas](https://developers.google.com/workspace/sheets/api/limits), concurrent appends, cell sizes and total grid capacity. Archive older rows before reaching limits. A long message can make record_json exceed the cell limit even when individual fields fit. At production volume, use transactional storage with unique keys, reconcile partial writes and back off according to quota signals.

A synchronous request waits for generation, remote inference, optional corrections and disk I/O. Model usage and latency increase with retries. Budget for a maximum of two Mistral calls and four Gemini requests per ticket including transport retries. There is no built-in pacing across requests. At scale use shared quota enforcement, deadlines, and asynchronous intake. Concurrent requests can saturate the local model and exceed client timeouts. Monitor queue depth, latency, disk space and failed writes. Use durable storage, bounded retries and idempotency keys to prevent loss or duplicate records on retry. Local inference avoids per-call API fees but consumes memory, compute and power. Size capacity against peak traffic and limit retention of sensitive execution data.

## Phase 2 improvements

With another week, review ambiguous tickets with support staff, especially resolved disruptions and invoices spanning multiple periods. Compare their decisions with model outputs to refine the prompt and confidence threshold. Test recovery from interrupted writes and add authenticated intake before exposing the webhook externally.
