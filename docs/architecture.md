# ArcVault architecture

## System design

A POST to `/webhook/arcvault/intake` starts one n8n execution. The IF node rejects missing, blank or non-string messages with HTTP 400. The webhook retains the original body while HTTP Request sends only the customer text and trusted system prompt to local Mistral. One non-streaming Ollama chat response supplies classification, entities, urgency, two summary sentences and escalation inputs under a JSON Schema.

The JavaScript node parses the response, checks field types and ranges, joins the sentences and applies policy. Convert to File encodes the final object. A disk write stores it in a fixed queue directory under a millisecond timestamp and execution ID before any remote write. Execution data lives in n8n during processing and may remain in its execution history. **Prepare Google Sheets row** takes the original Route and escalate object directly. **Save to Google Sheets** uses Google Sheets 4.7 with OAuth2 and upserts into Tickets. On success **Return record** returns the original object without storage metadata. Human escalations follow the same path. Invalid input bypasses both stores.

## Sheets field mapping

Each manually mapped column references the identically named field from the first prepared row. This keeps values stable during a retry.

| Column | Field | Stored value |
| --- | --- | --- |
| A | ticket_id | AV- followed by n8n execution ID, text |
| B | created_at | UTC ISO 8601 text at row preparation |
| C | source | Channel text |
| D | raw_message | Original customer text including newlines |
| E | category | Model label |
| F | priority | Model label |
| G | confidence | Number from 0 to 1 |
| H | core_issue | First summary sentence |
| I | extracted_entities | JSON.stringify of entity array |
| J | urgency_signal | Text |
| K | summary | Existing two-sentence summary |
| L | routing_destination | Final queue |
| M | escalation_flag | Boolean |
| N | escalation_reason | All matching reasons or blank |
| O | record_json | JSON.stringify of the complete webhook record, preserving nulls |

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

Any matching rule sends a single file to Human Escalation with the applicable reasons.

- Confidence below 0.70 indicates enough uncertainty to warrant review. This is a heuristic based on model self-assessment.
- A reported active outage or significant disruption needs immediate human coordination regardless of confidence.
- A billing difference above $500 warrants review for financial impact. JavaScript converts USD strings to integer cents and takes the absolute difference between charged and agreed prices. If the pair is incomplete, only an explicitly reported difference qualifies. A total by itself is insufficient.

Equality at either threshold does not trigger that rule. If inference fails or the response fails validation, the original request goes to human review with unavailable classification fields set to null.

## Write failures and privacy

The Sheets error output checks the first failure for HTTP 408, 429, 500, 502, 503 or 504 or a recognizable transient connection error. After three seconds the workflow retries the same prepared row once. Authorization, mapping, missing-sheet and unknown errors normally go directly to a sanitized HTTP 503. A second failure also returns 503. A missing credential can block activation before execution. Disk errors stop the workflow before Sheets and never claim a local save.

A lost acknowledgement may leave a row in Google even when the caller receives 503. Check the ticket ID against the local filename suffix and Tickets before recovery. Matching on ticket_id handles sequential repeats within one execution. Concurrent lookups and appends are not atomic. New webhook submissions or new executions get new IDs. Use one persistent n8n profile per operational sheet to avoid ID reuse after resets.

Customer text and identifiers leave the machine for Google. Limit sheet sharing to authorized staff, restrict file and execution-history access, store OAuth credentials only in n8n and apply a retention and deletion policy to all copies including backups. Use synthetic data on the test tab. Tabs share spreadsheet permissions.

## Production-scale considerations

Sheets is lightweight assessment storage with limited capacity and no transactional guarantee across disk and Google. Upsert reads grow with the sheet. Monitor [API quotas](https://developers.google.com/workspace/sheets/api/limits), concurrent appends, cell sizes and total grid capacity. Archive older rows before reaching limits. A long message can make record_json exceed the cell limit even when individual fields fit. At production volume, use transactional storage with unique keys, reconcile partial writes and back off according to quota signals.

A synchronous request waits for inference and disk I/O. Concurrent requests can saturate the local model and exceed client timeouts. Monitor queue depth, latency, disk space and failed writes. Use durable storage, bounded retries and idempotency keys to prevent loss or duplicate records on retry. Local inference avoids per-call API fees but consumes memory, compute and power. Size capacity against peak traffic and limit retention of sensitive execution data.

## Phase 2 improvements

With another week, review ambiguous tickets with support staff, especially resolved disruptions and invoices spanning multiple periods. Compare their decisions with model outputs to refine the prompt and confidence threshold. Test recovery from interrupted writes and add authenticated intake before exposing the webhook externally.
