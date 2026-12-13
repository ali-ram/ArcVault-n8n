"""Run from the repository with Python 3.10+, Node.js and local Ollama."""
import hashlib
import json
import subprocess
from collections import Counter
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
REPORT = ROOT / "evaluation-report.md"
WORKFLOW = ROOT.parent / "workflows/arcvault-triage.json"
LABELS = ["Bug Report", "Feature Request", "Billing Issue", "Technical Question", "Incident/Outage"]
FIELDS = ["category", "priority", "routing_destination", "escalation_flag"]


def load_cases():
    # YAML block sequence with one JSON flow mapping per line, no YAML package needed.
    lines = (ROOT / "dataset.yaml").read_text(encoding="utf-8").splitlines()
    if not all(line.startswith("- ") for line in lines):
        raise ValueError("Expected one '- {JSON object}' per YAML line")
    cases = [json.loads(line[2:]) for line in lines]
    assert len(cases) == len({c["message"] for c in cases}) == len({c["id"] for c in cases}) == 300
    for split, count in [("dev", 4), ("heldout", 16)]:
        counts = Counter((c["expected"]["category"], c["source"]) for c in cases if c["split"] == split)
        assert counts == Counter({(label, src): count for label in LABELS
                                  for src in ["Email", "Support Portal", "Web Form"]})
    return sorted(cases, key=lambda c: c["split"])


def chat(body):
    req = Request("http://127.0.0.1:11434/api/chat", json.dumps(body).encode(),
                  {"Content-Type": "application/json"})
    with urlopen(req, timeout=180) as response:
        return json.load(response)


# Execute only the trusted project's actual routing code. Customer input stays data.
JS = """
const readline = require('node:readline');
const route = Function('$', '$json', process.argv[1]);
readline.createInterface({input: process.stdin}).on('line', line => {
  const [body, response] = JSON.parse(line);
  const output = route(() => ({first: () => ({json: {body}})}), response);
  console.log(JSON.stringify(output[0].json));
});
"""


def run():
    cases = load_cases()
    nodes = {n["name"]: n["parameters"] for n in json.loads(WORKFLOW.read_text(encoding="utf-8"))["nodes"]}
    template = nodes["Triage with Mistral"]["jsonBody"]
    body = json.loads(template[3:-2].replace("$json.body.message", '""'))
    assert body["messages"][-1] == {"role": "user", "content": ""}
    results = []
    with subprocess.Popen(["node", "-e", JS, nodes["Route and escalate"]["jsCode"]],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8") as js:
        for i, case in enumerate(cases, 1):
            request = {k: case[k] for k in ["source", "message"]}
            body["messages"][-1]["content"] = request["message"]
            reply = chat(body)
            js.stdin.write(json.dumps([request, reply]) + "\n")
            js.stdin.flush()
            result = json.loads(js.stdout.readline())
            results.append((case, result))
            if i % 10 == 0:
                print(i, "of", len(cases), "processed", flush=True)
                report(results, body)
    return results


def scores(rows, field, label):
    tp = sum(c["expected"][field] == r[field] == label for c,r in rows)
    actual = sum(c["expected"][field] == label for c,r in rows)
    predicted = sum(r[field] == label for c,r in rows)
    return (tp / (predicted or 1), tp / (actual or 1),
            2 * tp / (predicted + actual or 1), actual)


def section(rows, title):
    n = len(rows)
    out = [f"## {title} ({n})", "", "| Metric | Correct | Rate |", "|---|---:|---:|"]
    for field in FIELDS:
        hits = sum(c["expected"][field] == r[field] for c,r in rows)
        out.append(f"| {field.replace('_', ' ').title()} | {hits}/{n} | {hits/n:.1%} |")
    valid = sum(r["category"] is not None for c,r in rows)
    out += [f"| Accepted model output | {valid}/{n} | {valid/n:.1%} |", "",
            "| Class | Precision | Recall | F1 | Support |", "|---|---:|---:|---:|---:|"]
    metrics = {label:scores(rows, "category", label) for label in LABELS}
    avg = [sum(col)/len(metrics) for col in zip(*metrics.values())]
    metrics["Category macro average"] = (*avg[:3], n)
    metrics["Human escalation"] = scores(rows, "escalation_flag", True)
    for label,(p,r,f,s) in metrics.items():
        out.append(f"| {label} | {p:.1%} | {r:.1%} | {f:.1%} | {s} |")
    matrix = Counter((c["expected"]["category"], r["category"]) for c,r in rows)
    out += ["", "### Category confusion matrix", "", "Rows are expected categories. Columns are predictions.", "",
            "| Expected | Bug | Feature | Billing | Technical | Incident | Invalid |",
            "|---|---:|---:|---:|---:|---:|---:|"]
    for label in LABELS:
        out.append(f"| {label} | " + " | ".join(str(matrix[label,p]) for p in LABELS + [None]) + " |")
    missed = [c["id"] for c,r in rows if c["expected"]["escalation_flag"] and not r["escalation_flag"]]
    out += ["", "**Missed escalations** — " + (", ".join(missed) or "None"), ""]
    count = metrics["Human escalation"][3]
    if count:
        extra = sum(r["escalation_flag"] and not c["expected"]["escalation_flag"] for c,r in rows)
        out += [f"Of {count} tickets requiring escalation, {count-len(missed)} reached human review. "
                f"Another {extra} tickets were escalated beyond the reference policy.", ""]
    errors = Counter({pair: freq for pair,freq in matrix.items() if pair[0] != pair[1]})
    if errors:
        (expected, predicted), freq = errors.most_common(1)[0]
        out += [f"Most frequent category error — {expected} → {predicted or 'Invalid'} ({freq} cases).", ""]
    return out


def report(results, body):
    prompt_id = hashlib.sha256(body["messages"][0]["content"].encode()).hexdigest()[:12]
    out = ["# ArcVault evaluation", "", f"System prompt SHA-256 prefix {prompt_id}.", "", f"**{len(results)}/300 processed** with " +
           f'local {body["model"]}, temperature {body["options"]["temperature"]}, seed {body["options"]["seed"]}.',
           "", "Run `python evaluation/evaluate.py` from the repository with Node.js installed and Ollama running. "
           "The script sends customer text with the exported prompt and schema, then executes the workflow routing JavaScript. "
           "It bypasses the webhook, Google Sheets and queue files. A partial report is refreshed every ten cases.", ""]
    for split,title in [("heldout","Held-out results"),("dev","Development results")]:
        rows = [(c,r) for c,r in results if c["split"] == split]
        if rows:
            out.extend(section(rows, title))
    out += ["## Interpretation", "",
            "Synthetic labels were fixed before inference. Each category has 12 development and 48 held-out cases, "
            "balanced across three channels. Neither labels nor channels enter the prompt. The five official examples are separate.",
            "", "Accuracy is exact agreement. Precision measures correct predictions among predictions of that label. "
            "Recall measures detected cases among actual cases. F1 is their harmonic mean. Undefined ratios count as zero. "
            "Macro scores weight each category equally. Invalid outputs count as classification errors and retain the workflow fallback.",
            "", "The reference policy treats isolated failures and billing as Medium, guidance and suggestions as Low, "
            "and broad interruptions as High even if resolved. Active incidents and USD discrepancies above $500 require review. "
            "Priority agreement uses the original category-based labels. The revised prompt assesses impact independently, so a priority mismatch can reflect a policy difference. Reference labels assume clear intent. A low-confidence fallback can therefore reduce routing accuracy while following policy.",
            "", "The held-out split was also used in the earlier evaluation. This is a regression comparison. These cases are synthetic and balanced, so the scores do not estimate live traffic performance. "
            "The test does not grade summary factuality, extraction completeness or confidence calibration.",
            "", "## Disagreements", "", "Only differing fields are shown, expected → predicted. Look up the ID in dataset.yaml.", "",
            "| Split | ID | Differences |", "|---|---|---|"]
    for c,r in results:
        diffs = [f"{k} {c['expected'][k]} → {r[k]}" for k in FIELDS if c["expected"][k] != r[k]]
        if diffs:
            out.append(f"| {c['split']} | {c['id']} | " + " · ".join(diffs) + " |")
    REPORT.write_text("\n".join(out)+"\n", encoding="utf-8")


if __name__ == "__main__":
    run()

