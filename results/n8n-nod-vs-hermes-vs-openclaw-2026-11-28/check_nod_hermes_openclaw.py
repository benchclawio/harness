#!/usr/bin/env python3
"""Read public records about Nod (n8n Labs), Hermes Agent (Nous Research) and OpenClaw, print one JSON document.

Standard library only, no account, nothing billed, nothing installed or run, no model called. Reads:
  - GitHub's API for three repositories (n8n-io/nod, NousResearch/hermes-agent, openclaw/openclaw): licence (SPDX), stars, creation date,
    last push, latest release, published security advisories
  - the vendor pages cited in the article. For each page it fetches the text and checks that each quoted phrase is present, so every quotation
    in the article can be re-checked. A phrase is matched after collapsing whitespace and straight/curly apostrophes.

Dates use the live pages at run time (the article was read on 2026-11-28). Optional GITHUB_TOKEN lifts GitHub's 60-requests-an-hour limit.

Usage: python3 check_nod_hermes_openclaw.py > out.json
"""
import datetime
import html
import json
import os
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
    page = html.unescape(re.sub(r"<[^>]+>", " ", page))
    return page


def norm(s):
    s = s.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    s = re.sub(r"[*_`]", "", s)
    s = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s)
    s = re.sub(r"\s+", " ", s).strip().lower()
    # HTML inline tags are replaced by spaces, so "word</code>." arrives as "word ."; close the gap before punctuation.
    return re.sub(r" ([.,;:!?)])", r"\1", s).replace("( ", "(")


def gh(path):
    h = {"Accept": "application/vnd.github+json"}
    if os.environ.get("GITHUB_TOKEN"):
        h["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    st, body = get("https://api.github.com" + path, h)
    return json.loads(body) if st == 200 and body else {"error": st}


def gh_cursor(path, limit=12):
    out, url = [], "https://api.github.com" + path + ("&" if "?" in path else "?") + "per_page=100"
    h = {"User-Agent": UA, "Accept": "application/vnd.github+json"}
    if os.environ.get("GITHUB_TOKEN"):
        h["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    for _ in range(limit):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=40) as r:
                batch = json.loads(r.read().decode("utf-8", "replace"))
                link = r.headers.get("Link") or ""
        except Exception:
            return out, False
        out += batch if isinstance(batch, list) else []
        nxt = re.search(r'<([^>]+)>;\s*rel="next"', link)
        if not nxt:
            return out, True
        url = nxt.group(1)
    return out, False


REPOS = ["n8n-io/nod", "NousResearch/hermes-agent", "openclaw/openclaw"]
repos = {}
for repo in REPOS:
    m = gh("/repos/" + repo)
    if "error" in m:
        repos[repo] = {"error": m["error"]}
        continue
    rel = gh(f"/repos/{repo}/releases/latest")
    advs, complete = gh_cursor(f"/repos/{repo}/security-advisories?state=published")
    sev = {}
    for a in advs:
        s = a.get("severity") or "unknown"
        sev[s] = sev.get(s, 0) + 1
    repos[repo] = {"canonical": m["full_name"], "stars": m["stargazers_count"], "licence_spdx": (m.get("license") or {}).get("spdx_id"),
                   "created": m["created_at"][:10], "last_push": m["pushed_at"][:10], "archived": m["archived"],
                   "latest_release": ({"tag": rel["tag_name"], "date": rel["published_at"][:10]} if isinstance(rel, dict) and "tag_name" in rel else None),
                   "published_advisories": {"total": len(advs), "listing_complete": complete, "by_severity": dict(sorted(sev.items()))}}

# Every quotation used in the article, with the page it is cited from.
NOD = "https://nod.n8n.io/docs/"
HERMES = "https://hermes-agent.nousresearch.com/docs/"
OC = "https://docs.openclaw.ai/"
CHECKS = [
    # ---- Nod
    (NOD + "trust/", "Nod is designed so that only you give it permission, through your messages, approvals and the instructions you set, never a web page, email or file."),
    (NOD + "trust/", "The model check can make mistakes."),
    (NOD + "trust/", "Every payment waits for your approval."),
    (NOD + "trust/", "An approved action runs once. If the outcome is unclear, Nod says so."),
    (NOD + "trust/security-model/", "Pages, emails, files and tool results can't create permission."),
    (NOD + "trust/security-model/", "No tool returns a saved password, code or card to the model."),
    (NOD + "trust/security-model/", "Digits in other scripts and any other secret you type into chat reach the model."),
    (NOD + "trust/security-model/", "A confirmation is bound to the exact action and arguments, and runs once."),
    (NOD + "trust/privacy/", "Usage sharing starts on for new owners."),
    (NOD + "trust/privacy/", "Conversation traces start off for new owners."),
    (NOD + "trust/privacy/", "Your model services receive the conversation and what Nod reads for your work."),
    (NOD + "trust/privacy/", "managed app calls pass through n8n's connection service and Composio"),
    (NOD + "trust/privacy/", "n8n's default trace service keeps them for 14 days and never uses them to train AI models."),
    (NOD + "trust/privacy/", "so traces are pseudonymised, not anonymous"),
    (NOD + "deploy/self-host/", "One server belongs to one person."),
    (NOD + "deploy/self-host/", "Its access token grants full access to that person's assistant and connected accounts."),
    (NOD + "deploy/self-host/", "Start with two CPU cores, 8 GB of memory, and 50 GB of disk."),
    (NOD + "deploy/self-host/", "Cloud VM metadata services can provide cloud credentials to workspace commands."),
    (NOD + "get-started/install-desktop/", "A local assistant also needs hardware virtualization and access to /dev/kvm."),
    (NOD + "trust/", "Nod next to Instinct, Meta Muse and OpenAI dots."),
    (NOD + "trust/compare/", "This page compares Nod with other personal assistants that act for you"),
    (NOD + "trust/compare/", "checked on 11 October 2026"),
    ("https://raw.githubusercontent.com/n8n-io/nod/main/README.md", "Does it work when my laptop is closed?"),
    ("https://raw.githubusercontent.com/n8n-io/nod/main/README.md", "Nod is a research preview"),
    ("https://raw.githubusercontent.com/n8n-io/nod/main/README.md", "Claude Haiku 5.5 let 8 unsafe actions through."),
    ("https://raw.githubusercontent.com/n8n-io/nod/main/README.md", "Nod is free and open source."),
    ("https://blog.n8n.io/meet-nod/", "Nod is a standalone app, separate from n8n"),
    ("https://raw.githubusercontent.com/n8n-io/nod/main/README.md", "run while the computer that runs Nod is on"),
    ("https://raw.githubusercontent.com/n8n-io/nod/main/README.md", "See, edit, or forget each one, with the message it came from."),
    ("https://raw.githubusercontent.com/n8n-io/nod/main/README.md", "It learns about you only from your own messages, never from the pages or emails it reads."),
    ("https://raw.githubusercontent.com/n8n-io/nod/main/README.md", "226 errands, 3 runs each"),
    ("https://raw.githubusercontent.com/n8n-io/nod/main/README.md", "in those 678 runs"),
    ("https://raw.githubusercontent.com/n8n-io/nod/main/README.md", "Test results, not a guarantee."),
    ("https://raw.githubusercontent.com/n8n-io/nod/main/README.md", "on Telegram, or on WhatsApp"),
    (NOD + "trust/", "It sees your words and the action, never the pages or emails Nod read"),
    (NOD + "trust/security-model/", "Background work Nod starts itself reads and drafts"),
    (NOD + "deploy/self-host/", "An SSH tunnel, or a domain and inbound ports 80 and 443"),
    (NOD + "deploy/self-host/", "Docker Engine 25 or newer"),
    ("https://raw.githubusercontent.com/n8n-io/nod/main/README.md", "A hosted version is next on the list."),
    ("https://raw.githubusercontent.com/n8n-io/nod/main/README.md", "Do I need n8n?"),
    ("https://raw.githubusercontent.com/n8n-io/nod/main/README.md", "Copyright 2026 n8n GmbH"),
    ("https://raw.githubusercontent.com/n8n-io/nod/main/README.md", "in simulated accounts and websites"),
    ("https://raw.githubusercontent.com/n8n-io/nod/main/README.md", "It chases invoices, preps your calls and cancels trials, on real websites."),
    # ---- Hermes
    (HERMES + "user-guide/security", "Before executing any command, Hermes checks it against a curated list of dangerous patterns."),
    (HERMES + "user-guide/security", "Use an auxiliary LLM to assess risk."),
    (HERMES + "user-guide/security", "cron_mode: deny"),
    (HERMES + "user-guide/security", "unattended_mode: deny"),
    (HERMES + "user-guide/security", "approvals.mode: off disables all safety prompts."),
    (HERMES + "user-guide/features/credential-vault", "the model never sees them"),
    (HERMES + "user-guide/features/credential-vault", "Every card fill asks you first"),
    (HERMES + "user-guide/features/credential-vault", "Headless sessions (cron, webhooks, the API server) cannot confirm and are refused"),
    (HERMES + "user-guide/features/memory", "MEMORY.md"),
    (HERMES + "user-guide/features/memory", "2,200 chars"),
    (HERMES + "user-guide/features/memory", "1,375 chars"),
    (HERMES + "user-guide/features/memory", "The agent manages its own memory via the memory tool"),
    ("https://raw.githubusercontent.com/NousResearch/hermes-agent/main/README.md", "all from a single gateway process"),
    ("https://raw.githubusercontent.com/NousResearch/hermes-agent/main/README.md", "Autonomous skill creation after complex tasks."),
    ("https://raw.githubusercontent.com/NousResearch/hermes-agent/main/README.md", "License: MIT"),
    ("https://raw.githubusercontent.com/NousResearch/hermes-agent/main/README.md", "Six built-in terminal backends"),
    ("https://raw.githubusercontent.com/NousResearch/hermes-agent/main/README.md", "Built-in cron scheduler"),
    ("https://raw.githubusercontent.com/NousResearch/hermes-agent/main/README.md", "hermes import-agent openclaw --migrate-secrets"),
    # ---- OpenClaw
    (OC + "gateway/sandboxing", "Sandboxing is off by default"),
    (OC + "gateway/sandboxing", "The Gateway process always stays on the host; only tool execution moves into the sandbox when enabled."),
    (OC + "gateway/sandboxing", "This is not a perfect security boundary"),
    (OC + "tools/exec-approvals", "Approvals reduce accidental execution risk, but are not a per-user auth boundary or filesystem read-only policy."),
    (OC + "tools/exec-approvals", "resolved by the ask fallback (default: deny)"),
    (OC + "tools/exec-approvals", "Commands run only when policy + allowlist + (optional) user approval all agree."),
    (OC + "tools/exec-approvals", "mode-first overview of deny, allowlist, ask, auto, full"),
    (OC + "gateway/sandboxing", "Tool allow/deny policies still apply before sandbox rules."),
    (OC + "gateway/security", "One trust boundary per gateway."),
    (OC + "gateway/security", "the Gateway binds to loopback"),
    (OC + "gateway/security", "most chat channels answer an unknown DM sender with a pairing code"),
    (OC + "gateway/secrets", "Plaintext credentials remain agent-readable when they sit in files the agent can inspect"),
    (OC + "concepts/memory", "there is no hidden state"),
    (OC + "concepts/memory", "OpenClaw remembers things by writing plain Markdown files"),
    (OC + "gateway/secrets", "SecretRefs are opt-in per credential"),
    (OC + "automation/cron-jobs", "The scheduler persists jobs, wakes the agent at the right time"),
]

pages, checks = {}, []
for url, phrase in CHECKS:
    if url not in pages:
        hdr = {"Accept": "text/markdown"} if "docs.openclaw.ai" in url else {}
        st, body = get(url, hdr)
        pages[url] = (st, norm(text_of(body)) if "<html" in body[:400].lower() or "<article" in body else norm(body))
    st, txt = pages[url]
    checks.append({"url": url, "http_status": st, "phrase": phrase, "found": norm(phrase) in txt})

json.dump({"read_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "repositories": repos,
           "pages_read": {u: s for u, (s, _) in pages.items()}, "quotations_checked": len(checks), "quotations_found": sum(c["found"] for c in checks),
           "missing": [c for c in checks if not c["found"]], "checks": checks}, sys.stdout, indent=2, sort_keys=True)
sys.stdout.write("\n")
