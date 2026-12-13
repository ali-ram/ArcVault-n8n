# ArcVault evaluation

System prompt SHA-256 prefix 1f3f1582c721.

**300/300 processed** with local mistral-local:v0.3, temperature 0, seed 42.

Run `python evaluation/evaluate.py` from the repository with Node.js installed and Ollama running. The script sends customer text with the exported prompt and schema, then executes the workflow routing JavaScript. It bypasses the webhook, Google Sheets and queue files. A partial report is refreshed every ten cases.

## Held-out results (240)

| Metric | Correct | Rate |
|---|---:|---:|
| Category | 202/240 | 84.2% |
| Priority | 146/240 | 60.8% |
| Routing Destination | 202/240 | 84.2% |
| Escalation Flag | 237/240 | 98.8% |
| Accepted model output | 240/240 | 100.0% |

| Class | Precision | Recall | F1 | Support |
|---|---:|---:|---:|---:|
| Bug Report | 77.1% | 77.1% | 77.1% | 48 |
| Feature Request | 86.4% | 79.2% | 82.6% | 48 |
| Billing Issue | 100.0% | 79.2% | 88.4% | 48 |
| Technical Question | 67.7% | 91.7% | 77.9% | 48 |
| Incident/Outage | 100.0% | 93.8% | 96.8% | 48 |
| Category macro average | 86.2% | 84.2% | 84.5% | 240 |
| Human escalation | 100.0% | 94.4% | 97.1% | 54 |

### Category confusion matrix

Rows are expected categories. Columns are predictions.

| Expected | Bug | Feature | Billing | Technical | Incident | Invalid |
|---|---:|---:|---:|---:|---:|---:|
| Bug Report | 37 | 0 | 0 | 11 | 0 | 0 |
| Feature Request | 8 | 38 | 0 | 2 | 0 | 0 |
| Billing Issue | 0 | 2 | 38 | 8 | 0 | 0 |
| Technical Question | 0 | 4 | 0 | 44 | 0 | 0 |
| Incident/Outage | 3 | 0 | 0 | 0 | 45 | 0 |

**Missed escalations** — TC-033, TC-083, TC-269

Of 54 tickets requiring escalation, 51 reached human review. Another 0 tickets were escalated beyond the reference policy.

Most frequent category error — Bug Report → Technical Question (11 cases).

## Development results (60)

| Metric | Correct | Rate |
|---|---:|---:|
| Category | 49/60 | 81.7% |
| Priority | 33/60 | 55.0% |
| Routing Destination | 48/60 | 80.0% |
| Escalation Flag | 59/60 | 98.3% |
| Accepted model output | 60/60 | 100.0% |

| Class | Precision | Recall | F1 | Support |
|---|---:|---:|---:|---:|
| Bug Report | 71.4% | 83.3% | 76.9% | 12 |
| Feature Request | 100.0% | 58.3% | 73.7% | 12 |
| Billing Issue | 100.0% | 66.7% | 80.0% | 12 |
| Technical Question | 63.2% | 100.0% | 77.4% | 12 |
| Incident/Outage | 100.0% | 100.0% | 100.0% | 12 |
| Category macro average | 86.9% | 81.7% | 81.6% | 60 |
| Human escalation | 100.0% | 92.3% | 96.0% | 13 |

### Category confusion matrix

Rows are expected categories. Columns are predictions.

| Expected | Bug | Feature | Billing | Technical | Incident | Invalid |
|---|---:|---:|---:|---:|---:|---:|
| Bug Report | 10 | 0 | 0 | 2 | 0 | 0 |
| Feature Request | 3 | 7 | 0 | 2 | 0 | 0 |
| Billing Issue | 1 | 0 | 8 | 3 | 0 | 0 |
| Technical Question | 0 | 0 | 0 | 12 | 0 | 0 |
| Incident/Outage | 0 | 0 | 0 | 0 | 12 | 0 |

**Missed escalations** — TC-107

Of 13 tickets requiring escalation, 12 reached human review. Another 0 tickets were escalated beyond the reference policy.

Most frequent category error — Feature Request → Bug Report (3 cases).

## Interpretation

Synthetic labels were fixed before inference. Each category has 12 development and 48 held-out cases, balanced across three channels. Neither labels nor channels enter the prompt. The five official examples are separate.

Accuracy is exact agreement. Precision measures correct predictions among predictions of that label. Recall measures detected cases among actual cases. F1 is their harmonic mean. Undefined ratios count as zero. Macro scores weight each category equally. Invalid outputs count as classification errors and retain the workflow fallback.

The reference policy treats isolated failures and billing as Medium, guidance and suggestions as Low, and broad interruptions as High even if resolved. Active incidents and USD discrepancies above $500 require review. Priority agreement uses the original category-based labels. The revised prompt assesses impact independently, so a priority mismatch can reflect a policy difference. Reference labels assume clear intent. A low-confidence fallback can therefore reduce routing accuracy while following policy.

The held-out split was also used in the earlier evaluation. This is a regression comparison. These cases are synthetic and balanced, so the scores do not estimate live traffic performance. The test does not grade summary factuality, extraction completeness or confidence calibration.

## Disagreements

Only differing fields are shown, expected → predicted. Look up the ID in dataset.yaml.

| Split | ID | Differences |
|---|---|---|
| dev | TC-010 | category Feature Request → Bug Report · priority Low → Medium · routing_destination Product → Engineering |
| dev | TC-012 | priority Medium → High |
| dev | TC-040 | category Billing Issue → Technical Question · priority Medium → Low · routing_destination Billing → IT/Security |
| dev | TC-061 | priority Medium → Low |
| dev | TC-064 | category Feature Request → Technical Question · routing_destination Product → IT/Security |
| dev | TC-067 | priority Medium → High |
| dev | TC-074 | priority Low → Medium |
| dev | TC-102 | priority Medium → Low |
| dev | TC-105 | priority Low → Medium |
| dev | TC-107 | priority Medium → High · routing_destination Human Escalation → Billing · escalation_flag True → False |
| dev | TC-109 | priority Low → Medium |
| dev | TC-114 | category Feature Request → Technical Question · priority Low → Medium · routing_destination Product → IT/Security |
| dev | TC-123 | priority Low → Medium |
| dev | TC-133 | priority Low → Medium |
| dev | TC-138 | category Feature Request → Bug Report · priority Low → Medium · routing_destination Product → Engineering |
| dev | TC-150 | category Billing Issue → Technical Question · priority Medium → Low · routing_destination Billing → IT/Security |
| dev | TC-160 | priority High → Low |
| dev | TC-161 | priority Medium → High |
| dev | TC-162 | priority Low → Medium |
| dev | TC-166 | category Billing Issue → Technical Question · priority Medium → Low · routing_destination Billing → IT/Security |
| dev | TC-173 | priority Medium → High |
| dev | TC-176 | priority Low → Medium |
| dev | TC-191 | priority Low → Medium |
| dev | TC-195 | category Billing Issue → Bug Report · routing_destination Billing → Engineering |
| dev | TC-199 | category Feature Request → Bug Report · priority Low → Medium · routing_destination Product → Engineering |
| dev | TC-208 | priority Low → Medium |
| dev | TC-259 | category Bug Report → Technical Question · priority Medium → Low · routing_destination Engineering → IT/Security |
| dev | TC-263 | priority Low → Medium |
| dev | TC-272 | priority Medium → High |
| dev | TC-298 | category Bug Report → Technical Question · routing_destination Engineering → IT/Security |
| heldout | TC-001 | priority Medium → High |
| heldout | TC-004 | priority Low → Medium |
| heldout | TC-005 | category Billing Issue → Technical Question · priority Medium → Low · routing_destination Billing → IT/Security |
| heldout | TC-006 | category Billing Issue → Technical Question · priority Medium → Low · routing_destination Billing → IT/Security |
| heldout | TC-009 | priority Low → Medium |
| heldout | TC-015 | priority Low → Medium |
| heldout | TC-017 | priority Low → Medium |
| heldout | TC-023 | priority Medium → High |
| heldout | TC-026 | priority Medium → High |
| heldout | TC-028 | priority Low → Medium |
| heldout | TC-029 | category Technical Question → Feature Request · priority Low → Medium · routing_destination IT/Security → Product |
| heldout | TC-030 | priority Low → Medium |
| heldout | TC-033 | priority Medium → High · routing_destination Human Escalation → Billing · escalation_flag True → False |
| heldout | TC-035 | priority Low → Medium |
| heldout | TC-037 | priority Medium → High |
| heldout | TC-042 | category Bug Report → Technical Question · routing_destination Engineering → IT/Security |
| heldout | TC-043 | priority Low → Medium |
| heldout | TC-054 | priority Low → Medium |
| heldout | TC-056 | priority Low → Medium |
| heldout | TC-057 | priority Low → Medium |
| heldout | TC-058 | priority Low → Medium |
| heldout | TC-059 | priority Medium → Low |
| heldout | TC-060 | priority Medium → Low |
| heldout | TC-068 | priority Low → Medium |
| heldout | TC-073 | priority Low → Medium |
| heldout | TC-076 | priority Medium → High |
| heldout | TC-079 | category Bug Report → Technical Question · routing_destination Engineering → IT/Security |
| heldout | TC-080 | priority Low → Medium |
| heldout | TC-083 | category Incident/Outage → Bug Report · routing_destination Human Escalation → Engineering · escalation_flag True → False |
| heldout | TC-087 | priority Low → Medium |
| heldout | TC-095 | priority Medium → Low |
| heldout | TC-096 | category Billing Issue → Technical Question · priority Medium → Low · routing_destination Billing → IT/Security |
| heldout | TC-098 | category Technical Question → Feature Request · priority Low → Medium · routing_destination IT/Security → Product |
| heldout | TC-099 | priority Low → Medium |
| heldout | TC-100 | category Feature Request → Bug Report · priority Low → Medium · routing_destination Product → Engineering |
| heldout | TC-101 | priority Low → Medium |
| heldout | TC-106 | category Feature Request → Technical Question · routing_destination Product → IT/Security |
| heldout | TC-110 | category Bug Report → Technical Question · routing_destination Engineering → IT/Security |
| heldout | TC-117 | priority Low → Medium |
| heldout | TC-119 | priority Low → Medium |
| heldout | TC-121 | priority Low → Medium |
| heldout | TC-122 | priority Medium → High |
| heldout | TC-125 | priority Low → Medium |
| heldout | TC-126 | priority Medium → High |
| heldout | TC-130 | category Incident/Outage → Bug Report |
| heldout | TC-132 | priority Medium → Low |
| heldout | TC-134 | category Billing Issue → Technical Question · priority Medium → Low · routing_destination Billing → IT/Security |
| heldout | TC-135 | category Feature Request → Bug Report · priority Low → Medium · routing_destination Product → Engineering |
| heldout | TC-147 | priority Low → Medium |
| heldout | TC-149 | priority Low → Medium |
| heldout | TC-151 | priority Medium → Low |
| heldout | TC-152 | priority Medium → High |
| heldout | TC-153 | priority Low → Medium |
| heldout | TC-157 | category Bug Report → Technical Question · priority Medium → Low · routing_destination Engineering → IT/Security |
| heldout | TC-159 | category Bug Report → Technical Question · priority Medium → Low · routing_destination Engineering → IT/Security |
| heldout | TC-163 | priority Low → Medium |
| heldout | TC-165 | priority Medium → High |
| heldout | TC-167 | priority Low → Medium |
| heldout | TC-169 | priority Medium → High |
| heldout | TC-170 | priority Medium → High |
| heldout | TC-171 | priority High → Low |
| heldout | TC-174 | priority Medium → Low |
| heldout | TC-179 | priority Medium → High |
| heldout | TC-181 | category Feature Request → Bug Report · priority Low → Medium · routing_destination Product → Engineering |
| heldout | TC-182 | priority Low → Medium |
| heldout | TC-183 | category Technical Question → Feature Request · priority Low → Medium · routing_destination IT/Security → Product |
| heldout | TC-185 | priority Medium → High |
| heldout | TC-187 | priority Low → Medium |
| heldout | TC-188 | category Billing Issue → Feature Request · routing_destination Billing → Product |
| heldout | TC-190 | priority Medium → Low |
| heldout | TC-192 | category Bug Report → Technical Question · priority Medium → Low · routing_destination Engineering → IT/Security |
| heldout | TC-194 | priority Low → Medium |
| heldout | TC-196 | priority Low → Medium |
| heldout | TC-203 | priority Low → Medium |
| heldout | TC-210 | priority Medium → Low |
| heldout | TC-214 | category Billing Issue → Technical Question · priority Medium → Low · routing_destination Billing → IT/Security |
| heldout | TC-215 | priority Medium → Low |
| heldout | TC-216 | priority Low → Medium |
| heldout | TC-217 | priority Low → Medium |
| heldout | TC-218 | category Feature Request → Technical Question · routing_destination Product → IT/Security |
| heldout | TC-219 | priority Low → Medium |
| heldout | TC-220 | priority Low → Medium |
| heldout | TC-223 | category Bug Report → Technical Question · routing_destination Engineering → IT/Security |
| heldout | TC-225 | priority Low → Medium |
| heldout | TC-227 | category Billing Issue → Technical Question · routing_destination Billing → IT/Security |
| heldout | TC-235 | priority Low → Medium |
| heldout | TC-237 | priority Medium → Low |
| heldout | TC-239 | category Feature Request → Bug Report · priority Low → Medium · routing_destination Product → Engineering |
| heldout | TC-245 | priority Low → Medium |
| heldout | TC-247 | priority Medium → Low |
| heldout | TC-251 | priority Medium → High |
| heldout | TC-252 | category Feature Request → Bug Report · priority Low → Medium · routing_destination Product → Engineering |
| heldout | TC-257 | category Bug Report → Technical Question · priority Medium → Low · routing_destination Engineering → IT/Security |
| heldout | TC-258 | category Billing Issue → Feature Request · routing_destination Billing → Product |
| heldout | TC-260 | priority Medium → Low |
| heldout | TC-261 | category Feature Request → Bug Report · priority Low → Medium · routing_destination Product → Engineering |
| heldout | TC-264 | category Feature Request → Bug Report · priority Low → Medium · routing_destination Product → Engineering |
| heldout | TC-265 | priority Medium → High |
| heldout | TC-268 | category Bug Report → Technical Question · routing_destination Engineering → IT/Security |
| heldout | TC-269 | routing_destination Human Escalation → Billing · escalation_flag True → False |
| heldout | TC-273 | category Bug Report → Technical Question · routing_destination Engineering → IT/Security |
| heldout | TC-274 | priority Medium → High |
| heldout | TC-276 | priority Low → Medium |
| heldout | TC-277 | category Billing Issue → Technical Question · routing_destination Billing → IT/Security |
| heldout | TC-280 | priority Low → Medium |
| heldout | TC-281 | category Billing Issue → Technical Question · priority Medium → Low · routing_destination Billing → IT/Security |
| heldout | TC-282 | priority Low → Medium |
| heldout | TC-292 | category Feature Request → Bug Report · priority Low → Medium · routing_destination Product → Engineering |
| heldout | TC-293 | category Incident/Outage → Bug Report |
| heldout | TC-294 | category Bug Report → Technical Question · priority Medium → Low · routing_destination Engineering → IT/Security |
| heldout | TC-299 | category Technical Question → Feature Request · routing_destination IT/Security → Product |
