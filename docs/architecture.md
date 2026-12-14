# ArcVault architecture

## System design

I chose Mistral 7B Instruct (`mistral-local:v0.3`) because the quantized model fits the available hardware and runs locally through Ollama without per-request API fees. On the assessment machine, Ollama reported about 4.6 GiB of GPU memory in use with a 4,096-token context. The model needs memory for both its weights and the context, so longer requests can increase hardware requirements. Ollama's JSON Schema support lets ArcVault request classification, entity extraction and a summary in one call, then validate the result in JavaScript before routing.

A POST to `/webhook/arcvault/intake` starts one n8n execution. The **Triage with Mistral** URL expression supplies the Ollama endpoint only for a nonblank text message. Otherwise the HTTP node has no URL and passes its error to routing. **Route and escalate** checks the original input and sends invalid requests through its error output to **Return record** for HTTP 400. Neither persistence branch runs. **Triage with Mistral** sends the original message to Ollama once, with a separate system prompt and a JSON schema.

**Route and escalate** reads the source and original message from **Intake**, validates the model output, joins the two summary sentences and applies deterministic policy. The first summary sentence supplies `core_issue`. All matching reasons are joined in `escalation_reason`, which is null for standard routing. If Ollama fails or returns invalid data, the same node prepares a human escalation with the original request intact.

The upper branch converts the ticket to a file in **Encode record** and writes it in **Save JSON locally**. The lower branch maps the same record directly in **Save to Google Sheets**. n8n uses v1 execution order and runs the upper branch first. The branches do not guarantee concurrent I/O. **Merge** waits for both successful inputs and forwards input 1. **Return record** reads the twelve fields from the successful routing output.

## Sheets field mapping

The ticket fields and `record_json` reference the successful output of **Route and escalate**. Sheets adds two metadata columns. The execution ID and timestamp remain stable on retry.

| Column | Field | Stored value |
| --- | --- | --- |
| A | ticket_id | AV- followed by n8n execution ID, text |
| B | created_at | Ollama response time in UTC, falling back to the timestamp in the local filename |
| C | source | Channel text |
| D | raw_message | Original customer text including newlines |
| E | category | Model label |
| F | priority | Low, Medium or High, blank when unavailable |
| G | confidence | Number from 0 to 1 |
| H | core_issue | First summary sentence |
| I | extracted_entities | JSON array serialized as text |
| J | urgency_signal | Reported urgency or impact |
| K | summary | Two sentences |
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

Any matching rule sends a single file to Human Escalation.

- Confidence below 0.70 indicates enough uncertainty to warrant review. This is a heuristic based on model self-assessment.
- A reported active outage or significant disruption needs immediate human coordination regardless of confidence.
- A billing difference above $500 warrants review for financial impact. JavaScript converts USD strings to integer cents and takes the absolute difference between charged and agreed prices. If the pair is incomplete, only an explicitly reported difference qualifies. A total by itself is insufficient.

Equality at either threshold does not trigger that rule. If inference fails or the response fails validation, the original request goes to human review with unavailable classification fields set to null.

## Write failures and privacy

The Sheets error output checks the first failure for HTTP 408, 429, 500, 502, 503 or 504 or a recognizable transient connection error. After three seconds the workflow retries the same prepared row once. Authorization, mapping, missing-sheet and unknown errors normally go directly to a sanitized HTTP 503. A second failure also returns 503. The failure response checks whether the local write executed. The disk node stops execution on write errors. A missing credential can block activation before execution. Disk errors stop the workflow before Sheets and never claim a local save.

A lost acknowledgement may leave a row in Google even when the caller receives 503. Check the ticket ID against the local filename suffix and Tickets before recovery. Matching on ticket_id handles sequential repeats within one execution. Concurrent lookups and appends are not atomic. New webhook submissions or new executions get new IDs. Use one persistent n8n profile per operational sheet to avoid ID reuse after resets.

Customer text and identifiers leave the machine for Google. Limit sheet sharing to authorized staff, restrict file and execution-history access, store OAuth credentials only in n8n and apply a retention and deletion policy to all copies including backups. Use synthetic data on the test tab. Tabs share spreadsheet permissions.

## Production-scale considerations

Sheets is lightweight assessment storage with limited capacity and no transactional guarantee across disk and Google. Upsert reads grow with the sheet. Monitor [API quotas](https://developers.google.com/workspace/sheets/api/limits), concurrent appends, cell sizes and total grid capacity. Archive older rows before reaching limits. A long message can make record_json exceed the cell limit even when individual fields fit. At production volume, use transactional storage with unique keys, reconcile partial writes and back off according to quota signals.

A synchronous request waits for local inference, disk I/O and the Sheets upsert. Concurrent requests can saturate the local model and exceed client timeouts. Monitor queue depth, latency, disk space and failed writes. Use durable storage, bounded retries and idempotency keys to prevent loss or duplicate records on retry. Local inference avoids per-call API fees but consumes memory, compute and power. Size capacity against peak traffic and limit retention of sensitive execution data.

## Phase 2 improvements

With another week, I would expand the synthetic dataset with authorized, de-identified customer tickets labeled by support staff. I would use recurring classification errors to refine the prompt and reserve a separate set of tickets for testing. On that same test set, I would compare Mistral with other language models and test whether adding a second LLM to review and flag errors improves the final results. I would measure macro F1, missed escalations and response time against the current workflow, with staff checking summaries for factual accuracy.
