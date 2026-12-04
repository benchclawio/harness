#!/usr/bin/env python3
"""Read public records about Amazon Ergo, recompute the comparisons in the article, print one JSON document.

Standard library only, no account, nothing billed, no model downloaded or run, no model API called.
Reads:
  - the Hugging Face model card and licence (raw files) and the Hugging Face model API record
  - Amazon's launch post and AWS product page, TechCrunch's report and Artificial Analysis's model page
  - it parses the benchmark table in the model card (12 rows, 8 models) and recomputes every comparison the article makes: Ergo's rank per row,
    the rows each model wins, the internal and public split, and whether Ergo is ahead of every model except the leader on the seven coding rows
  - for each quoted phrase it checks that the phrase is present on the page we cite, after collapsing whitespace and normalising quotes

Usage: python3 check_amazon_ergo.py > out.json
"""
import datetime
import html
import json
import re
import sys
import urllib.error
import urllib.request

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36"


def get(url, headers=None, timeout=40):
    h = {"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9"}
    h.update(headers or {})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=timeout) as r:
                return r.status, r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if e.code < 500 or attempt == 2:
                return e.code, ""
        except Exception:
            if attempt == 2:
                return 0, ""
    return 0, ""


def text_of(page):
    page = re.sub(r"<script[\s\S]*?</script>|<style[\s\S]*?</style>|<svg[\s\S]*?</svg>", "", page)
    page = re.sub(r"</(p|li|h[1-6]|tr|div|pre)>", "\n", page)
    return html.unescape(re.sub(r"<[^>]+>", " ", page))


def norm(s):
    s = s.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    s = re.sub(r"[*_`]", "", s)
    s = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s)
    s = re.sub(r"\s+", " ", s).strip().lower()
    return re.sub(r" ([.,;:!?)])", r"\1", s).replace("( ", "(")


CARD = "https://huggingface.co/Amazon-FMR/Ergo/raw/main/README.md"
LIC = "https://huggingface.co/Amazon-FMR/Ergo/raw/main/LICENSE.md"
API = "https://huggingface.co/api/models/Amazon-FMR/Ergo"
AWS = "https://aws.amazon.com/products/ergo/"
BLOG = "https://www.aboutamazon.com/amazon-ergo"
AA = "https://artificialanalysis.ai/models/amazon-ergo"
TC = "https://techcrunch.com/2026/12/01/amazon-releases-its-first-open-weight-model-ergo-to-protect-enterprise-exhaust/"

raw = {}
for u in (CARD, LIC, AWS, BLOG, AA, TC):
    raw[u] = get(u)

# ---- Hugging Face API record ------------------------------------------------------------------------------------------------
st, body = get(API)
api = {"error": st}
if st == 200:
    m = json.loads(body)
    api = {"gated": m.get("gated"), "license_tag": (m.get("cardData") or {}).get("license") or m.get("license"), "downloads": m.get("downloads"),
           "likes": m.get("likes"), "created": (m.get("createdAt") or "")[:10], "last_modified": (m.get("lastModified") or "")[:16], "pipeline_tag": m.get("pipeline_tag")}

# ---- benchmark table in the model card ----------------------------------------------------------------------------------------
card = raw[CARD][1]
tbl = next((t for t in re.findall(r"<table>[\s\S]*?</table>", card) if "Benchmark" in t), "")
rows = re.findall(r"<tr>([\s\S]*?)</tr>", tbl)


def cells(row):
    return re.findall(r"<t[dh][^>]*>([\s\S]*?)</t[dh]>", row)


def plain(c):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", c))).strip()


models = [plain(c.replace("<br>", " ")) for c in cells(rows[0])[1:]] if rows else []
section, table = None, []
for r in rows[1:]:
    cs = cells(r)
    if len(cs) == 1:
        section = plain(cs[0])
        continue
    name = plain(cs[0].split("<br>")[0])
    metric = plain(cs[0].split("<br>", 1)[1]) if "<br>" in cs[0] else ""
    vals, dag, bold = [], [], []
    for c in cs[1:]:
        t = plain(c)
        dag.append("†" in t)
        bold.append("<b>" in c)
        vals.append(float(t.replace("†", "").strip()))
    table.append({"section": section, "benchmark": name, "metric": metric, "values": vals, "dagger": dag, "bold": bold})

IDX = {n: i for i, n in enumerate(models)}
ERGO, KIMI = IDX.get("Ergo", 0), IDX.get("Kimi K3.1 Pro", 1)
analysis, md = [], []
for r in table:
    v = r["values"]
    rank = 1 + sum(1 for i, x in enumerate(v) if i != ERGO and x > v[ERGO])
    others = [(models[i], v[i], r["dagger"][i]) for i in range(len(v)) if i not in (ERGO, KIMI)]
    best_other = max(others, key=lambda o: o[1])
    coding = r["section"].startswith("FMR-Bench") or r["section"].startswith("Agentic coding")
    kind = "internal" if r["section"].startswith("FMR-Bench") else ("public, coding" if coding else "public, other")
    ahead_of_all_but_kimi = all(v[ERGO] > o[1] for o in others)
    fmt = "%d" if r["metric"] == "Elo" else "%.1f"
    d = lambda i: (fmt % v[i]) + ("†" if r["dagger"][i] else "")
    md.append("| %s (%s) | %s | %s | %s | %s %s | %d of 8 |" % (r["benchmark"], r["metric"], kind, d(ERGO), d(KIMI), best_other[0], (fmt % best_other[1]) + ("†" if best_other[2] else ""), rank))
    analysis.append({"benchmark": r["benchmark"], "kind": kind, "ergo": v[ERGO], "kimi": v[KIMI], "ergo_minus_kimi": round(v[ERGO] - v[KIMI], 2), "ergo_rank_of_8": rank,
                     "ergo_ahead_of_all_but_kimi": ahead_of_all_but_kimi, "bold_model": models[[i for i, b in enumerate(r["bold"]) if b][0]] if any(r["bold"]) else None,
                     "ergo_cell_is_dagger": r["dagger"][ERGO], "best_other": best_other[0], "best_other_value": best_other[1]})
coding_rows = [a for a in analysis if a["kind"] != "public, other"]
summary = {
    "models": models, "rows": len(table), "coding_rows": len(coding_rows),
    "ergo_first_rows": [a["benchmark"] for a in analysis if a["ergo_rank_of_8"] == 1],
    "kimi_bold_rows": [a["benchmark"] for a in analysis if a["bold_model"] == "Kimi K3.1 Pro"],
    "ergo_bold_rows": [a["benchmark"] for a in analysis if a["bold_model"] == "Ergo"],
    "coding_rows_ergo_first": [a["benchmark"] for a in coding_rows if a["ergo_rank_of_8"] == 1],
    "coding_rows_ergo_second": [a["benchmark"] for a in coding_rows if a["ergo_rank_of_8"] == 2],
    "coding_rows_ergo_ahead_of_all_but_kimi": sum(a["ergo_ahead_of_all_but_kimi"] for a in coding_rows),
    "internal_rows_ergo_first": sum(1 for a in analysis if a["kind"] == "internal" and a["ergo_rank_of_8"] == 1),
    "public_coding_rows_ergo_first": [a["benchmark"] for a in analysis if a["kind"] == "public, coding" and a["ergo_rank_of_8"] == 1],
    "public_coding_rows_kimi_ahead": [a["benchmark"] for a in analysis if a["kind"] == "public, coding" and a["kimi"] > a["ergo"]],
    "ergo_leads_over_kimi": {a["benchmark"]: a["ergo_minus_kimi"] for a in analysis if a["ergo_minus_kimi"] > 0},
    "biggest_ergo_deficit_to_kimi_excluding_elo": min(((a["ergo_minus_kimi"], a["benchmark"]) for r, a in zip(table, analysis) if r["metric"] != "Elo"), key=lambda x: x[0]),
    "ergo_cells_marked_independent": [a["benchmark"] for a in analysis if a["ergo_cell_is_dagger"]],
    "nemotron_zero_rows": [r["benchmark"] for r in table if r["values"][IDX.get("Nemotron 3 Ultra", 7)] == 0.0],
}
gd = next((a for a in analysis if a["benchmark"].startswith("GDPval")), None)
if gd:
    row = next(r for r in table if r["benchmark"].startswith("GDPval"))
    summary["gdpval_models_ahead_of_ergo"] = [models[i] for i, x in enumerate(row["values"]) if i != ERGO and x > row["values"][ERGO]]

# ---- quotations ---------------------------------------------------------------------------------------------------------------
CHECKS = [
    (CARD, "Amazon Ergo is a frontier open-weights model for software engineering and agentic workflows."),
    (CARD, "Ergo is designed to tackle complex, long-running tasks while being fast and cost efficient."),
    (CARD, "Ergo is a 1.1 trillion parameter mixture-of-experts model with 55 billion active parameters and a 1M-token context window."),
    (CARD, "Ergo is available on Amazon Bedrock at $1 per million input tokens, $0.03 per million cached input tokens, and $3 per million output tokens, at over 400 output tokens per second."),
    (CARD, "Zero data retention: Amazon does not store your prompts or outputs, and never uses them to train models."),
    (CARD, "SGLang and vLLM support Ergo from day one."),
    (CARD, "please use the BF16 checkpoint"),
    (CARD, "Turbo mode reaches 2,200 and is available in limited preview, with pricing to be announced later."),
    (CARD, "Text only: Amazon Ergo cannot read images, screenshots, or diagrams in this release."),
    (CARD, "Fixed reasoning effort: Amazon Ergo always reasons"),
    (CARD, "Trails the strongest closed models, so for long-running agentic work we recommend letting the agent test and verify its own changes."),
    (CARD, "Narrower focus: We focused this release on coding and agentic work, so expect lower relative scores on general knowledge and scientific reasoning benchmarks."),
    (CARD, "Review its changes before you merge them, especially in production systems."),
    (CARD, "an agent that can run commands can also delete files or expose credentials."),
    (CARD, "Ergo is trained to be resistant to malicious instructions planted in the content it reads."),
    (CARD, "our upcoming Frontier Model Safety Report"),
    (CARD, "customers who fine-tune or self-host Ergo are responsible for evaluating and safeguarding their own deployments"),
    (CARD, "† Result from an independently run public leaderboard. Unmarked cells: our runs."),
    (CARD, "Developer Amazon Frontier Model Research (FMR)"),
    (CARD, "Architecture Mixture-of-experts transformer"),
    (CARD, "Parameters 1.1T total, 55B active per token"),
    (CARD, "Context window 1M tokens"),
    (CARD, "Maximum output 128K tokens"),
    (CARD, "License Amazon Ergo Open-Weights License"),
    (CARD, "Release date December 1, 2026"),
    (CARD, "256 routed (8 active per token) + 1 shared"),
    (CARD, "Knowledge cutoff June 2026"),
    (CARD, "| MXFP4 | Amazon-FMR/Ergo | 626 GB |"),
    (CARD, "| MXFP8 | Amazon-FMR/Ergo-mxfp8 | 1.17 TB |"),
    (CARD, "| BF16 | Amazon-FMR/Ergo-bf16 | 2.22 TB |"),
    (LIC, "to use, run, deploy, copy, fine-tune or otherwise modify, merge, publish, distribute, sublicense, and/or sell copies of the Model"),
    (LIC, "the aggregate gross revenue of Licensee and its affiliates exceeds US$20,000,000"),
    (LIC, "Licensee must enter into a separate written agreement with Amazon before offering the Model or any customized versions as part of that Model as a Service business."),
    (LIC, "Licensee's use of the Model as a component to power features of the Licensee's own product or service that is not part of a Model as a Service business."),
    (LIC, "Licensee must not use, or facilitate others to use, Amazon Ergo to attempt to reverse engineer or reconstruct the data used to train Amazon Ergo"),
    (LIC, "Amazon Ergo is not intended for individuals under the age of 18."),
    (LIC, "is not intended, designed, or validated for any use classified as high-risk under Article 6 of the EU AI Act."),
    (LIC, "to intentionally circumvent safety measures or model alignment"),
    (LIC, "to violate the security, integrity, or availability of any user, network, computer or communications system"),
    (AWS, "Among U.S. open weight models, Ergo ranks first on all seven coding benchmarks."),
    (AWS, "Among all open weight models we compared, it ranks first on four of those seven benchmarks."),
    (AWS, "Amazon Bedrock also provides intellectual property indemnification for model outputs."),
    (AWS, "You can use it in agentic tools such as Claude Code, Codex, Kiro, and OpenCode while running inference on Amazon Bedrock."),
    (AWS, "Amazon Ergo delivers a low cost per task among models in its intelligence tier"),
    (AWS, "Fine-tune Amazon Ergo with your data on SageMaker AI"),
    (AWS, "In Turbo mode, available in limited preview, Ergo generates 2,200 output tokens per second."),
    (BLOG, "Today we are introducing Amazon Ergo, an agentic reasoning model built for real-world work."),
    (BLOG, "Published: December 01, 2026"),
    (BLOG, "It ranks first among U.S. open-weights models on all seven coding benchmarks we report, and first or second among all the open-weights models we compare against."),
    (BLOG, "On AI SWE, it averages 14.3 minutes and $1.41 per task: 50% faster than Kimi K3.1 Pro, at about 10% lower cost."),
    (AA, "Amazon Ergo is amongst the leading models in intelligence, but somewhat expensive compared to other open weights models with more than 150B parameters."),
    (AA, "Amazon Ergo scores 38 on the Artificial Analysis Intelligence Index, placing it well above average among other open weights models with more than 150B parameters (median: 24)."),
    (AA, "it generated 171M tokens, which is very verbose in comparison to the median of 106M."),
    (AA, "Pricing for Amazon Ergo is $1.00 per 1M input tokens (somewhat expensive, median: $0.51) and $3.00 per 1M output tokens (somewhat expensive, median: $1.84)."),
    (AA, "On average, it costs $1.67 per task to evaluate Amazon Ergo on the Intelligence Index."),
    (AA, "At 7.9 minutes per Intelligence Index task, Amazon Ergo is quicker than average compared with the median of 14.6 minutes for comparable models (lower is better)."),
    (AA, "297 tok/s"),
    (AA, "16.19s"),
    (TC, "Amazon on Tuesday announced Ergo, its first internally developed open-weight AI model."),
    (TC, "But it's a little unclear how easy that will be to do at first."),
    (TC, "Ergo has, perhaps unsurprisingly, been optimized to run on Amazon's homegrown chips and AI systems."),
    (TC, "run on AWS's homegrown Trainium3 chip"),
    (TC, "Amazon designed its first open-weight model to address the need for a U.S.-made model that allows enterprises to protect their prompts and data"),
    (TC, "there are cases where the time per task and cost per task are the main objective"),
    (TC, "AWS chips vice president Ron Diamant"),
]
texts = {u: norm(text_of(b)) for u, (s, b) in raw.items()}
checks = []
for url, phrase in CHECKS:
    st = raw[url][0]
    checks.append({"url": url, "http_status": st, "phrase": phrase, "found": norm(phrase) in texts[url]})

json.dump({"read_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "huggingface_api": api,
           "pages_read": {u: s for u, (s, _) in raw.items()}, "benchmark_summary": summary, "benchmark_table_markdown": md, "benchmark_rows": analysis,
           "quotations_checked": len(checks), "quotations_found": sum(c["found"] for c in checks), "missing": [c for c in checks if not c["found"]], "checks": checks},
          sys.stdout, indent=2, sort_keys=True, ensure_ascii=False)
sys.stdout.write("\n")
