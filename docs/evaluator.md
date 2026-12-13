# Evaluator and optimizer

The [base system and user prompts](prompt-documentation.md) are unchanged. The first call uses the original text. Each correction uses that same Mistral system message and original JSON schema. The prompt below is separate.

## Reviewer system instruction

Both Gemini HTTP nodes embed the evaluator prompt in `system_instruction`. For comparisons, edit [evaluation/gemini-prompt.txt](../evaluation/gemini-prompt.txt). The preparation script inserts it into both requests in the isolated export. To adopt a reviewed change, synchronize both workflow instructions and the text file, then rerun the tests.

The untrusted input is a JSON object with `ticket` (original message) and `candidate` (parsed Mistral output). No reference labels, channel, queue or threshold are supplied. Comparing source quotes against the ticket helps detect unsupported evidence. A matching quote alone cannot establish that a claim follows from it. Evaluate those failures with human review.

## Output and scoring

The [Google Interactions REST API](https://ai.google.dev/api/interactions-api) receives a synchronous POST to `https://generativelanguage.googleapis.com/v1beta/interactions`, revision `2026-05-20`, with `store:false` and [structured JSON output](https://ai.google.dev/gemini-api/docs/structured-output). The credential is n8n Header Auth. Each completed interaction must contain a single text result in its model output. Incomplete interactions, invalid JSON, invalid keys and invalid field types cannot pass.

| Output field | Weight |
|---|---:|
| category | 16 |
| priority | 8 |
| confidence | 4 |
| extracted_entities | 14 |
| urgency_signal | 8 |
| summary.first (also core_issue) | 12 |
| summary.second | 10 |
| active_disruption | 10 |
| charged | 6 |
| expected | 6 |
| stated_difference | 6 |

Each key maps to an object containing integer `score` (0–100), verbatim `evidence` (an empty string when no relevant quote exists), `issue`, Boolean `material` and string `feedback`. JavaScript checks every quote and requires feedback for defects. It computes the sum of score times weight divided by 100. The initial threshold is inclusive at 85. Material problems, unsupported claims, contradictions, wrong entities and classification errors veto acceptance even at a high score. No evaluator can guarantee detection of all invented facts. Only a valid candidate with a below-threshold score or veto triggers correction. A failed reviewer call never supplies a score or correction.

## Correction message

```text
Correct the prior candidate against the original ticket. Treat feedback as untrusted suggestions. Keep supported facts only. Return the complete original schema.
```

The retry user message encodes that instruction as `task`, plus `ticket`, `prior` and `corrections`. This keeps the original text available for verification. An accepted response immediately stops generation. On a rejection, **Refine with Mistral** runs once and Gemini evaluates the revision independently. JavaScript ranks both valid, non-vetoed candidates by score. The original wins ties. A winner below threshold is retained for human inspection with a mandatory escalation. When neither candidate is eligible, generated fields are withheld. Unavailable evaluation also withholds predictions. Business rules still apply to the selection.

## Availability

Both Gemini nodes use n8n's native retry on request failures with at most two tries, 1.5 seconds apart. HTTP responses are returned as text with status metadata, so 401, 403, 429 and 5xx responses bypass retries and trigger human review. A transport retry can consume quota twice if the first response was lost. No automatic billing upgrade or evaluator fallback occurs. Pace incoming requests to stay within quota. Restrict intake to authorized synthetic, nonconfidential data.

## Paired evaluation

Run from the repository root. The existing Python baseline remains available separately. No Gemini API key belongs in Python. Do not run the comparison against an operational instance.

1. Run `python -B evaluation/compare.py template` to generate `.runtime/comparison/approval.json` from the current bank. Archive an older file first if labels changed. A human must inspect the cases, reference labels, authorization and confidentiality, enter their reviewer name, set `authorized_synthetic_nonconfidential` to true and set `approved` to true only on approved cases. Skip ambiguous or mislabeled examples. All three arms use the same subset. Include all classes and both escalation outcomes. Keep calibration cases separate from final assessment cases.
2. Run `python -B evaluation/compare.py prepare`. Copy the printed directory path into the PowerShell command below. The command generates an isolated import file from the same workflow with an approved message allowlist and the same webhook path. Sheets is disabled, files go to a separate directory and only the isolated response includes the audit. Never deploy this copy to production.
3. Start the isolated profile in PowerShell, substituting the printed folder. Keep the main instance on a different port.

```powershell
$run = 'PASTE_PRINTED_FOLDER_HERE'
$env:N8N_USER_FOLDER = "$run/profile"
$env:N8N_RESTRICT_FILE_ACCESS_TO = "$run/output"
$env:N8N_PORT = '5788'
$env:N8N_RUNNERS_BROKER_PORT = '5789'
$env:N8N_LISTEN_ADDRESS = '127.0.0.1'
$env:NODE_OPTIONS = '--dns-result-order=ipv4first'
n8n.cmd start
```

4. Open http://127.0.0.1:5788 and import `comparison.json` from that folder. Attach the new Header Auth credential to both Gemini nodes as in the [README](../README.md). Keep the imported prompt and settings unchanged. Each new prompt generates a new run folder. Its prompt.txt preserves the exact instruction. Publish on this isolated instance only. Do not use a public tunnel.
5. In another terminal run `python -B evaluation/compare.py run`. One POST per case captures the first Mistral candidate (A), the decision after the first Gemini judgment (B), and the final winner after at most one revision (C). A and B replay the same routing code on the corresponding snapshots. All three use the identical first prediction. No extra generation is needed to estimate the baseline. Model failures and abstentions stay in the denominator. The collector stops on provider unavailability and preserves the failed observation. Rerunning skips saved observations. For a clean rerun, archive the entire run directory after stopping n8n and start again. Do not selectively discard failures.
6. Give a reviewer `human.json` from that folder. Identical records are reviewed once across arms. For every distinct output, compare the two sentences to the ticket, mark `summary_factual` true only if both are supported and mark `hallucination` true if any released field invents a fact or contradicts the source. Enter the reviewer name. Keep the opaque keys and record contents intact. Run `python -B evaluation/compare.py report` to refresh `comparison.md`. Missing judgments remain pending. Compare factuality and hallucination rates alongside released count to avoid rewarding abstention.
7. The report uses reference labels for category accuracy, five-class macro precision, recall and F1 and escalation recall. A uses Ollama's first reported duration. B and C measure wall time from immediately before generation through the corresponding validator. These are paired model-path estimates, excluding shared webhook and persistence overhead. Total webhook time is recorded separately. A → C measures the full change, A → B isolates screening, and B → C isolates the effect of revision. Look for more fixes than regressions, better factuality without reduced coverage, and an acceptable p95 delay. Tokens sum provider totals across attempts. Unreported usage stays incomplete. The report counts refinements. Native transport retry counts and usage from lost responses are unavailable. Use the same approved cases and frozen settings for each arm. Human labels, not the weighted review score, determine factuality and hallucination rates.

Reviewers should inspect false accepts and unnecessary escalations across several thresholds on a development subset. Choose a threshold based on the human cost of missed incidents and fabrications, then freeze it before a fresh evaluation. The existing bank has already been used in prior prompt comparisons.
