# ArcVault architecture

## System design

A POST to `/webhook/arcvault/intake` starts one n8n execution. The IF node rejects missing, blank or non-string messages with HTTP 400. The webhook retains the original body while HTTP Request sends only the customer text and trusted system prompt to local Mistral. One non-streaming Ollama chat response supplies classification, entities, urgency, two summary sentences and escalation inputs under a JSON Schema.

The JavaScript node parses the response, checks field types and ranges, joins the sentences and applies policy. Convert to File encodes the final object. A disk write stores it in a fixed queue directory under a millisecond timestamp and execution ID before the webhook returns the same object. Execution data lives in n8n during processing and may remain in its execution history. The queue files are the persistent business records.

## Routing logic

| Category | Queue | Responsibility |
| --- | --- | --- |
| Bug Report | Engineering | Repair existing functionality |
| Feature Request | Product | Evaluate enhancements |
| Billing Issue | Billing | Reconcile accounts |
| Technical Question | IT/Security | Advise on setup and access |
| Incident/Outage | Engineering | Investigate service reliability |

Only the code selects a queue. A resolved incident can reach Engineering directly. Priority informs the receiving team and does not override routing.

## Escalation logic

Any matching rule sends a single file to Human Escalation with the applicable reasons.

- Confidence below 0.70 indicates enough uncertainty to warrant review. This is a heuristic based on model self-assessment.
- A reported active outage or significant disruption needs immediate human coordination regardless of confidence.
- A billing difference above $500 warrants review for financial impact. JavaScript converts USD strings to integer cents and takes the absolute difference between charged and agreed prices. If the pair is incomplete, only an explicitly reported difference qualifies. A total by itself is insufficient.

Equality at either threshold does not trigger that rule. If inference fails or the response fails validation, the original request goes to human review with unavailable classification fields set to null.

## Production-scale considerations

A synchronous request waits for inference and disk I/O. Concurrent requests can saturate the local model and exceed client timeouts. Monitor queue depth, latency, disk space and failed writes. Use durable storage, bounded retries and idempotency keys to prevent loss or duplicate records on retry. Local inference avoids per-call API fees but consumes memory, compute and power. Size capacity against peak traffic and limit retention of sensitive execution data.

## Phase 2 improvements

With another week, review ambiguous tickets with support staff, especially resolved disruptions and invoices spanning multiple periods. Compare their decisions with model outputs to refine the prompt and confidence threshold. Test recovery from interrupted writes and add authenticated intake before exposing the webhook externally.
