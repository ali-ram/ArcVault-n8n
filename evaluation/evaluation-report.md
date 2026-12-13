# ArcVault evaluation

System prompt SHA-256 prefix 78e4ab85e682.

**300/300 processed** with local mistral-local:v0.3, temperature 0, seed 42.

Run `python evaluation/evaluate.py` from the repository with Node.js installed and Ollama running. The script sends customer text with the exported prompt and schema, then executes the workflow routing JavaScript. It bypasses the webhook, Google Sheets and queue files. A partial report is refreshed every ten cases.

## All cases (300)

| Metric | Correct | Rate |
|---|---:|---:|
| Category | 235/300 | 78.3% |
| Priority | 179/300 | 59.7% |
| Routing Destination | 225/300 | 75.0% |
| Escalation Flag | 261/300 | 87.0% |
| Accepted model output | 300/300 | 100.0% |

| Class | Precision | Recall | F1 | Support |
|---|---:|---:|---:|---:|
| Bug Report | 100.0% | 45.0% | 62.1% | 60 |
| Feature Request | 92.1% | 58.3% | 71.4% | 60 |
| Billing Issue | 86.2% | 93.3% | 89.6% | 60 |
| Technical Question | 70.4% | 95.0% | 80.9% | 60 |
| Incident/Outage | 67.4% | 100.0% | 80.5% | 60 |
| Category macro average | 83.2% | 78.3% | 76.9% | 300 |
| Human escalation | 64.9% | 91.0% | 75.8% | 67 |

### Category confusion matrix

Rows are expected categories. Columns are predictions.

| Expected | Bug | Feature | Billing | Technical | Incident | Invalid |
|---|---:|---:|---:|---:|---:|---:|
| Bug Report | 27 | 0 | 8 | 14 | 11 | 0 |
| Feature Request | 0 | 35 | 1 | 7 | 17 | 0 |
| Billing Issue | 0 | 1 | 56 | 3 | 0 | 0 |
| Technical Question | 0 | 2 | 0 | 57 | 1 | 0 |
| Incident/Outage | 0 | 0 | 0 | 0 | 60 | 0 |

**Missed escalations** — TC-033, TC-083, TC-107, TC-174, TC-242, TC-269

Of 67 tickets requiring escalation, 61 reached human review. Another 33 tickets were escalated beyond the reference policy.

Most frequent category error — Feature Request → Incident/Outage (17 cases).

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
| TC-005 | priority Low → Medium |
| TC-006 | priority Low → Medium |
| TC-008 | category Bug Report → Technical Question · priority Low → Medium · routing_destination Engineering → IT/Security |
| TC-009 | priority Low → Medium |
| TC-010 | category Feature Request → Technical Question · routing_destination Product → IT/Security |
| TC-015 | category Feature Request → Incident/Outage · priority Low → High · routing_destination Product → Human Escalation · escalation_flag False → True |
| TC-016 | category Bug Report → Incident/Outage · priority Medium → High · routing_destination Engineering → Human Escalation · escalation_flag False → True |
| TC-018 | priority Low → Medium |
| TC-020 | priority Low → High · routing_destination Engineering → Human Escalation · escalation_flag False → True |
| TC-024 | category Bug Report → Incident/Outage · priority Low → High · routing_destination Engineering → Human Escalation · escalation_flag False → True |
| TC-025 | priority Low → Medium |
| TC-029 | category Technical Question → Incident/Outage · priority Low → High · routing_destination IT/Security → Human Escalation · escalation_flag False → True |
| TC-030 | priority Medium → Low |
| TC-032 | category Bug Report → Incident/Outage · priority Medium → High · routing_destination Engineering → Human Escalation · escalation_flag False → True |
| TC-033 | priority Medium → High · routing_destination Human Escalation → Billing · escalation_flag True → False |
| TC-036 | priority Low → Medium |
| TC-037 | priority Medium → High |
| TC-040 | priority Low → Medium |
| TC-042 | category Bug Report → Technical Question · routing_destination Engineering → IT/Security |
| TC-044 | priority Low → Medium |
| TC-045 | category Bug Report → Technical Question · priority Low → Medium · routing_destination Engineering → IT/Security |
| TC-047 | priority Low → Medium |
| TC-050 | priority Low → Medium |
| TC-054 | priority Low → Medium |
| TC-056 | priority Low → Medium |
| TC-057 | priority Low → Medium |
| TC-059 | category Bug Report → Technical Question · routing_destination Engineering → IT/Security |
| TC-060 | priority Low → Medium |
| TC-061 | category Bug Report → Technical Question · priority Low → Medium · routing_destination Engineering → IT/Security |
| TC-062 | priority Low → Medium |
| TC-063 | priority Low → Medium |
| TC-064 | category Feature Request → Technical Question · routing_destination Product → IT/Security |
| TC-067 | priority Medium → High |
| TC-069 | category Technical Question → Feature Request · routing_destination IT/Security → Product |
| TC-073 | category Feature Request → Incident/Outage · priority Low → High · routing_destination Product → Human Escalation · escalation_flag False → True |
| TC-074 | priority Low → Medium |
| TC-076 | priority Medium → High |
| TC-079 | category Bug Report → Billing Issue · routing_destination Engineering → Billing |
| TC-081 | priority Low → Medium |
| TC-083 | routing_destination Human Escalation → Engineering · escalation_flag True → False |
| TC-085 | priority Medium → High |
| TC-086 | category Bug Report → Incident/Outage · priority Low → High · routing_destination Engineering → Human Escalation · escalation_flag False → True |
| TC-087 | priority Low → Medium |
| TC-088 | priority Low → Medium |
| TC-090 | priority Low → Medium |
| TC-095 | category Bug Report → Incident/Outage · priority Medium → High · routing_destination Engineering → Human Escalation · escalation_flag False → True |
| TC-096 | priority Low → Medium |
| TC-098 | priority Low → Medium |
| TC-100 | category Feature Request → Incident/Outage · priority Low → High · routing_destination Product → Human Escalation · escalation_flag False → True |
| TC-102 | priority Low → Medium |
| TC-105 | priority Low → Medium |
| TC-106 | category Feature Request → Incident/Outage · priority Low → High · routing_destination Product → Human Escalation · escalation_flag False → True |
| TC-107 | priority Medium → High · routing_destination Human Escalation → Billing · escalation_flag True → False |
| TC-108 | category Feature Request → Technical Question · routing_destination Product → IT/Security |
| TC-114 | category Feature Request → Incident/Outage · priority Low → High · routing_destination Product → Human Escalation · escalation_flag False → True |
| TC-115 | priority Low → High · routing_destination Engineering → Human Escalation · escalation_flag False → True |
| TC-117 | category Feature Request → Incident/Outage · priority Low → High · routing_destination Product → Human Escalation · escalation_flag False → True |
| TC-119 | category Feature Request → Technical Question · priority Low → Medium · routing_destination Product → IT/Security |
| TC-121 | priority Low → Medium |
| TC-123 | priority Low → Medium |
| TC-124 | category Bug Report → Technical Question · routing_destination Engineering → IT/Security |
| TC-126 | category Bug Report → Billing Issue · routing_destination Engineering → Billing |
| TC-132 | category Bug Report → Technical Question · priority Low → Medium · routing_destination Engineering → IT/Security |
| TC-134 | category Billing Issue → Technical Question · routing_destination Billing → IT/Security |
| TC-135 | category Feature Request → Incident/Outage · priority Low → High · routing_destination Product → Human Escalation · escalation_flag False → True |
| TC-136 | priority Medium → High |
| TC-138 | category Feature Request → Incident/Outage · priority Low → High · routing_destination Product → Human Escalation · escalation_flag False → True |
| TC-141 | category Technical Question → Feature Request · priority Low → Medium · routing_destination IT/Security → Product |
| TC-145 | priority Low → Medium |
| TC-147 | priority Low → Medium |
| TC-149 | priority Low → Medium |
| TC-150 | priority Low → Medium |
| TC-152 | priority Medium → High |
| TC-154 | category Bug Report → Technical Question · routing_destination Engineering → IT/Security |
| TC-157 | category Bug Report → Billing Issue · routing_destination Engineering → Billing |
| TC-158 | priority Low → Medium |
| TC-159 | category Bug Report → Technical Question · routing_destination Engineering → IT/Security |
| TC-162 | priority Low → Medium |
| TC-167 | priority Low → Medium |
| TC-169 | priority Medium → High |
| TC-173 | priority Medium → High |
| TC-174 | routing_destination Human Escalation → Billing · escalation_flag True → False |
| TC-179 | priority Medium → High |
| TC-181 | category Feature Request → Incident/Outage · priority Low → High · routing_destination Product → Human Escalation · escalation_flag False → True |
| TC-183 | priority Low → Medium |
| TC-185 | priority Medium → High |
| TC-188 | priority Low → Medium |
| TC-190 | category Bug Report → Technical Question · routing_destination Engineering → IT/Security |
| TC-191 | priority Low → Medium |
| TC-192 | category Bug Report → Technical Question · routing_destination Engineering → IT/Security |
| TC-195 | priority Medium → High |
| TC-196 | category Feature Request → Incident/Outage · priority Low → High · routing_destination Product → Human Escalation · escalation_flag False → True |
| TC-199 | category Feature Request → Incident/Outage · priority Low → High · routing_destination Product → Human Escalation · escalation_flag False → True |
| TC-200 | category Bug Report → Technical Question · priority Low → Medium · routing_destination Engineering → IT/Security |
| TC-202 | priority High → Medium |
| TC-203 | priority Low → Medium |
| TC-208 | priority Low → Medium |
| TC-210 | priority Low → Medium |
| TC-212 | priority Low → High · routing_destination Engineering → Human Escalation · escalation_flag False → True |
| TC-214 | priority Low → Medium |
| TC-215 | priority Low → Medium |
| TC-216 | priority Low → Medium |
| TC-217 | category Feature Request → Technical Question · routing_destination Product → IT/Security |
| TC-218 | category Feature Request → Billing Issue · priority Low → Medium · routing_destination Product → Billing |
| TC-220 | priority Medium → Low |
| TC-222 | category Bug Report → Incident/Outage · priority Medium → High · routing_destination Engineering → Human Escalation · escalation_flag False → True |
| TC-223 | category Bug Report → Billing Issue · routing_destination Engineering → Billing |
| TC-224 | category Bug Report → Technical Question · routing_destination Engineering → IT/Security |
| TC-225 | priority Low → Medium |
| TC-227 | category Billing Issue → Technical Question · priority Low → Medium · routing_destination Billing → IT/Security |
| TC-230 | priority Low → Medium |
| TC-231 | category Feature Request → Technical Question · routing_destination Product → IT/Security |
| TC-235 | priority Low → Medium |
| TC-238 | category Bug Report → Billing Issue · routing_destination Engineering → Billing |
| TC-239 | category Feature Request → Incident/Outage · priority Low → High · routing_destination Product → Human Escalation · escalation_flag False → True |
| TC-242 | priority Medium → Low · routing_destination Human Escalation → Engineering · escalation_flag True → False |
| TC-243 | priority Low → Medium |
| TC-244 | priority Low → Medium |
| TC-247 | category Bug Report → Billing Issue · priority Low → Medium · routing_destination Engineering → Billing |
| TC-250 | category Feature Request → Incident/Outage · priority Low → High · routing_destination Product → Human Escalation · escalation_flag False → True |
| TC-251 | priority Medium → High |
| TC-252 | category Feature Request → Incident/Outage · priority Low → High · routing_destination Product → Human Escalation · escalation_flag False → True |
| TC-257 | category Bug Report → Technical Question · priority Low → Medium · routing_destination Engineering → IT/Security |
| TC-258 | category Billing Issue → Feature Request · priority Low → Medium · routing_destination Billing → Product |
| TC-259 | category Bug Report → Incident/Outage · priority Medium → High · routing_destination Engineering → Human Escalation · escalation_flag False → True |
| TC-260 | category Bug Report → Incident/Outage · priority Low → High · routing_destination Engineering → Human Escalation · escalation_flag False → True |
| TC-261 | category Feature Request → Incident/Outage · priority Medium → High · routing_destination Product → Human Escalation · escalation_flag False → True |
| TC-264 | category Feature Request → Incident/Outage · priority Low → High · routing_destination Product → Human Escalation · escalation_flag False → True |
| TC-266 | priority Low → Medium |
| TC-267 | category Feature Request → Technical Question · routing_destination Product → IT/Security |
| TC-268 | category Bug Report → Incident/Outage · priority Low → High · routing_destination Engineering → Human Escalation · escalation_flag False → True |
| TC-269 | routing_destination Human Escalation → Billing · escalation_flag True → False |
| TC-272 | priority Low → Medium |
| TC-273 | priority Low → Medium |
| TC-274 | category Bug Report → Billing Issue · routing_destination Engineering → Billing |
| TC-277 | priority Low → Medium |
| TC-279 | priority Low → Medium |
| TC-281 | category Billing Issue → Technical Question · routing_destination Billing → IT/Security |
| TC-286 | priority Low → Medium |
| TC-291 | priority Low → High · routing_destination Engineering → Human Escalation · escalation_flag False → True |
| TC-292 | category Feature Request → Incident/Outage · priority Low → High · routing_destination Product → Human Escalation · escalation_flag False → True |
| TC-294 | category Bug Report → Incident/Outage · priority Low → High · routing_destination Engineering → Human Escalation · escalation_flag False → True |
| TC-296 | priority Low → Medium |
| TC-297 | category Bug Report → Incident/Outage · priority Medium → High · routing_destination Engineering → Human Escalation · escalation_flag False → True |
| TC-298 | category Bug Report → Billing Issue · priority Low → Medium · routing_destination Engineering → Billing |
| TC-299 | priority Low → Medium |
