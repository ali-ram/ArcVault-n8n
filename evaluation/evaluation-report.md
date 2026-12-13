# ArcVault evaluation

System prompt SHA-256 prefix 937dd78f5f61.

**300/300 processed** with local mistral-local:v0.3, temperature 0, seed 42.

Run `python evaluation/evaluate.py` from the repository with Node.js installed and Ollama running. The script sends customer text with the exported prompt and schema, then executes the workflow routing JavaScript. It bypasses the webhook, Google Sheets and queue files. A partial report is refreshed every ten cases.

## All cases (300)

| Metric | Correct | Rate |
|---|---:|---:|
| Category | 245/300 | 81.7% |
| Priority | 227/300 | 75.7% |
| Routing Destination | 234/300 | 78.0% |
| Escalation Flag | 287/300 | 95.7% |
| Accepted model output | 300/300 | 100.0% |

| Class | Precision | Recall | F1 | Support |
|---|---:|---:|---:|---:|
| Bug Report | 93.2% | 68.3% | 78.8% | 60 |
| Feature Request | 77.8% | 70.0% | 73.7% | 60 |
| Billing Issue | 68.5% | 83.3% | 75.2% | 60 |
| Technical Question | 75.7% | 88.3% | 81.5% | 60 |
| Incident/Outage | 100.0% | 98.3% | 99.2% | 60 |
| Category macro average | 83.0% | 81.7% | 81.7% | 300 |
| Human escalation | 88.6% | 92.5% | 90.5% | 67 |

### Category confusion matrix

Rows are expected categories. Columns are predictions.

| Expected | Bug | Feature | Billing | Technical | Incident | Invalid |
|---|---:|---:|---:|---:|---:|---:|
| Bug Report | 41 | 0 | 12 | 7 | 0 | 0 |
| Feature Request | 2 | 42 | 11 | 5 | 0 | 0 |
| Billing Issue | 0 | 5 | 50 | 5 | 0 | 0 |
| Technical Question | 0 | 7 | 0 | 53 | 0 | 0 |
| Incident/Outage | 1 | 0 | 0 | 0 | 59 | 0 |

**Missed escalations** — TC-033, TC-083, TC-107, TC-174, TC-269

Of 67 tickets requiring escalation, 62 reached human review. Another 8 tickets were escalated beyond the reference policy.

Most frequent category error — Bug Report → Billing Issue (12 cases).

## Interpretation

Synthetic labels were fixed before inference. Each category has 60 cases, balanced across three channels. Neither labels nor channels enter the prompt. The five official examples are separate.

Accuracy is exact agreement. Precision measures correct predictions among predictions of that label. Recall measures detected cases among actual cases. F1 is their harmonic mean. Undefined ratios count as zero. Macro scores weight each category equally. Invalid outputs count as classification errors and retain the workflow fallback.

Priority agreement uses the current reference labels. Review ambiguous cases before interpreting a mismatch. A low-confidence fallback can reduce routing accuracy while following policy.

The same bank was used in earlier evaluations. This is a regression comparison. These cases are synthetic and balanced, so the scores do not estimate live traffic performance. The test does not grade summary factuality, extraction completeness or confidence calibration.

## Disagreements

Only differing fields are shown, expected → predicted. Look up the ID in dataset.yaml.

| ID | Differences |
|---|---|
| TC-001 | priority Low → Medium |
| TC-005 | category Billing Issue → Technical Question · routing_destination Billing → IT/Security |
| TC-010 | priority Medium → Low |
| TC-015 | category Feature Request → Billing Issue · priority Low → Medium · routing_destination Product → Billing |
| TC-016 | category Bug Report → Billing Issue · routing_destination Engineering → Billing |
| TC-020 | priority Low → High · routing_destination Engineering → Human Escalation · escalation_flag False → True |
| TC-024 | category Bug Report → Billing Issue · priority Low → Medium · routing_destination Engineering → Billing |
| TC-030 | priority Medium → Low |
| TC-032 | category Bug Report → Billing Issue · routing_destination Engineering → Billing |
| TC-033 | priority Medium → High · routing_destination Human Escalation → Billing · escalation_flag True → False |
| TC-035 | category Technical Question → Feature Request · routing_destination IT/Security → Product |
| TC-036 | priority Low → Medium |
| TC-037 | priority Medium → High |
| TC-040 | category Billing Issue → Technical Question · routing_destination Billing → IT/Security |
| TC-042 | category Bug Report → Technical Question · routing_destination Engineering → IT/Security |
| TC-047 | category Billing Issue → Feature Request · routing_destination Billing → Product |
| TC-052 | priority Low → High |
| TC-056 | priority Low → Medium |
| TC-059 | priority Medium → Low |
| TC-060 | priority Low → Medium |
| TC-061 | priority Low → Medium |
| TC-062 | priority Low → High |
| TC-067 | priority Medium → High |
| TC-069 | category Technical Question → Feature Request · routing_destination IT/Security → Product |
| TC-072 | priority Medium → High |
| TC-073 | category Feature Request → Billing Issue · priority Low → Medium · routing_destination Product → Billing |
| TC-076 | priority Medium → High |
| TC-081 | priority Low → Medium |
| TC-083 | category Incident/Outage → Bug Report · routing_destination Human Escalation → Engineering · escalation_flag True → False |
| TC-085 | priority Medium → High |
| TC-086 | category Bug Report → Billing Issue · priority Low → Medium · routing_destination Engineering → Billing |
| TC-088 | priority Low → High · routing_destination Engineering → Human Escalation · escalation_flag False → True |
| TC-095 | category Bug Report → Billing Issue · routing_destination Engineering → Billing |
| TC-096 | category Billing Issue → Feature Request · routing_destination Billing → Product |
| TC-098 | category Technical Question → Feature Request · routing_destination IT/Security → Product |
| TC-100 | category Feature Request → Billing Issue · priority Low → Medium · routing_destination Product → Billing |
| TC-107 | priority Medium → High · routing_destination Human Escalation → Billing · escalation_flag True → False |
| TC-108 | category Feature Request → Technical Question · routing_destination Product → IT/Security |
| TC-110 | category Bug Report → Technical Question · priority Medium → Low · routing_destination Engineering → IT/Security |
| TC-111 | priority Medium → Low |
| TC-114 | category Feature Request → Billing Issue · priority Low → Medium · routing_destination Product → Billing |
| TC-115 | priority Low → High |
| TC-117 | priority Low → High |
| TC-122 | priority Medium → High |
| TC-125 | priority Medium → High |
| TC-126 | category Bug Report → Billing Issue · routing_destination Engineering → Billing |
| TC-132 | category Bug Report → Technical Question · routing_destination Engineering → IT/Security |
| TC-134 | category Billing Issue → Technical Question · routing_destination Billing → IT/Security |
| TC-135 | category Feature Request → Billing Issue · priority Low → Medium · routing_destination Product → Billing |
| TC-136 | priority Medium → High |
| TC-138 | category Feature Request → Billing Issue · priority Low → Medium · routing_destination Product → Billing |
| TC-141 | category Technical Question → Feature Request · routing_destination IT/Security → Product |
| TC-145 | priority Low → Medium |
| TC-147 | category Technical Question → Feature Request · routing_destination IT/Security → Product |
| TC-151 | priority Medium → Low |
| TC-152 | priority Medium → High |
| TC-154 | category Bug Report → Billing Issue · routing_destination Engineering → Billing |
| TC-155 | priority Medium → High |
| TC-157 | priority Medium → Low |
| TC-159 | category Bug Report → Technical Question · routing_destination Engineering → IT/Security |
| TC-160 | priority Low → High · routing_destination Engineering → Human Escalation · escalation_flag False → True |
| TC-162 | category Feature Request → Technical Question · routing_destination Product → IT/Security |
| TC-163 | priority Medium → High |
| TC-169 | priority Medium → High |
| TC-173 | priority Medium → High |
| TC-174 | priority Medium → Low · routing_destination Human Escalation → Billing · escalation_flag True → False |
| TC-179 | priority Medium → High |
| TC-183 | category Technical Question → Feature Request · routing_destination IT/Security → Product |
| TC-185 | priority Medium → High |
| TC-187 | priority Medium → High |
| TC-188 | category Billing Issue → Feature Request · priority Low → Medium · routing_destination Billing → Product |
| TC-192 | category Bug Report → Technical Question · routing_destination Engineering → IT/Security |
| TC-195 | priority Medium → High |
| TC-196 | category Feature Request → Billing Issue · priority Low → Medium · routing_destination Product → Billing |
| TC-199 | category Feature Request → Billing Issue · priority Low → Medium · routing_destination Product → Billing |
| TC-200 | priority Low → Medium |
| TC-209 | priority Low → High · routing_destination Engineering → Human Escalation · escalation_flag False → True |
| TC-212 | priority Low → High · routing_destination Engineering → Human Escalation · escalation_flag False → True |
| TC-216 | priority Low → High |
| TC-218 | category Feature Request → Technical Question · routing_destination Product → IT/Security |
| TC-220 | priority Medium → Low |
| TC-222 | category Bug Report → Billing Issue · routing_destination Engineering → Billing |
| TC-227 | category Billing Issue → Technical Question · routing_destination Billing → IT/Security |
| TC-228 | category Technical Question → Feature Request · routing_destination IT/Security → Product |
| TC-231 | category Feature Request → Technical Question · routing_destination Product → IT/Security |
| TC-237 | category Bug Report → Technical Question · priority Medium → Low · routing_destination Engineering → IT/Security |
| TC-238 | routing_destination Engineering → Human Escalation · escalation_flag False → True |
| TC-239 | category Feature Request → Bug Report · priority Low → Medium · routing_destination Product → Engineering |
| TC-242 | priority Medium → High |
| TC-251 | priority Medium → High |
| TC-252 | category Feature Request → Bug Report · priority Low → Medium · routing_destination Product → Human Escalation · escalation_flag False → True |
| TC-257 | category Bug Report → Technical Question · routing_destination Engineering → IT/Security |
| TC-258 | category Billing Issue → Feature Request · routing_destination Billing → Product |
| TC-259 | category Bug Report → Billing Issue · routing_destination Engineering → Billing |
| TC-260 | priority Low → Medium |
| TC-261 | category Feature Request → Billing Issue · routing_destination Product → Billing |
| TC-264 | category Feature Request → Billing Issue · priority Low → High · routing_destination Product → Billing |
| TC-268 | category Bug Report → Billing Issue · priority Low → Medium · routing_destination Engineering → Billing |
| TC-269 | priority Medium → High · routing_destination Human Escalation → Billing · escalation_flag True → False |
| TC-272 | priority Low → Medium |
| TC-275 | priority Medium → Low |
| TC-279 | category Feature Request → Technical Question · routing_destination Product → IT/Security |
| TC-281 | category Billing Issue → Technical Question · routing_destination Billing → IT/Security |
| TC-282 | priority Medium → High |
| TC-291 | priority Low → High · routing_destination Engineering → Human Escalation · escalation_flag False → True |
| TC-292 | category Feature Request → Billing Issue · priority Low → Medium · routing_destination Product → Billing |
| TC-294 | category Bug Report → Billing Issue · priority Low → Medium · routing_destination Engineering → Billing |
| TC-296 | category Billing Issue → Feature Request · routing_destination Billing → Product |
| TC-297 | category Bug Report → Billing Issue · routing_destination Engineering → Billing |
| TC-298 | priority Low → Medium |
