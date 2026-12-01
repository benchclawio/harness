#!/usr/bin/env python3
"""Read public records about the ARTEX AI penetration-testing framework, print one JSON document.

Standard library only, no account, nothing billed, nothing installed or run, no model called. ARTEX itself is NOT cloned, installed or executed.
Reads:
  - GitHub's API for the community repository BaaRai/ARTEX: description, licence, creation date, stars, last push, fork flag
  - the pages cited in the article. For each page it fetches the text and checks that each quoted phrase is present, so every quotation can be
    re-checked. A phrase is matched after collapsing whitespace and normalising quotes.
  - the FBI FLASH (a PDF) is decoded with a minimal stdlib text extractor (zlib plus text operators). The extractor splits some words, so FBI
    phrases are also matched with all whitespace removed.
  - Microsoft's and Cisco Talos's pages are read the same way; a browser-like User-Agent is sent, as some sites refuse the default one.

Usage: python3 check_artex_sources.py > out.json
"""
import datetime
import html
import json
import os
import re
import sys
import urllib.error
import urllib.request
import zlib

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36"


def get(url, headers=None, timeout=40, binary=False):
    h = {"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9"}
    h.update(headers or {})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=timeout) as r:
                body = r.read()
                return r.status, (body if binary else body.decode("utf-8", "replace"))
        except urllib.error.HTTPError as e:
            if e.code < 500 or attempt == 2:
                return e.code, (b"" if binary else "")
        except Exception:
            if attempt == 2:
                return 0, (b"" if binary else "")
    return 0, (b"" if binary else "")


def text_of(page):
    page = re.sub(r"<script[\s\S]*?</script>|<style[\s\S]*?</style>|<svg[\s\S]*?</svg>", "", page)
    page = re.sub(r"</(p|li|h[1-6]|tr|div|pre)>", "\n", page)
    return html.unescape(re.sub(r"<[^>]+>", " ", page))


def norm(s):
    s = s.replace("\u2019", "'").replace("\u2018", "'").replace("\u201c", '"').replace("\u201d", '"')
    s = re.sub(r"[*_`]", "", s)
    s = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s)
    s = re.sub(r"\s+", " ", s).strip().lower()
    return re.sub(r" ([.,;:!?)])", r"\1", s).replace("( ", "(")


def pdf_text(data):
    out = []
    for m in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", data, re.S):
        try:
            d = zlib.decompress(m.group(1))
        except Exception:
            continue
        if b"BT" not in d:
            continue
        for blk in re.findall(rb"BT(.*?)ET", d, re.S):
            parts = []
            for arr in re.findall(rb"\[(.*?)\]\s*TJ|\((.*?)(?<!\\)\)\s*Tj", blk, re.S):
                t = arr[0] or arr[1]
                for seg in re.findall(rb"\((.*?)(?<!\\)\)", t if arr[0] else b"(" + t + b")", re.S):
                    parts.append(seg)
            line = b"".join(parts).decode("latin-1", "replace")
            line = re.sub(r"\\(\d{3})", lambda x: chr(int(x.group(1), 8)), line)
            out.append(line.replace("\\(", "(").replace("\\)", ")").replace("\\\\", "\\"))
    return " ".join(out)


# ---- GitHub: the community repository ------------------------------------------------------------------------------------------
hdr = {"Accept": "application/vnd.github+json"}
if os.environ.get("GITHUB_TOKEN"):
    hdr["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
st, body = get("https://api.github.com/repos/BaaRai/ARTEX", hdr)
repo = {"error": st}
if st == 200:
    m = json.loads(body)
    repo = {"full_name": m["full_name"], "description": m.get("description"), "licence_spdx": (m.get("license") or {}).get("spdx_id"),
            "created": m["created_at"][:10], "last_push": m["pushed_at"][:10], "stars": m["stargazers_count"], "is_github_fork": m["fork"],
            "archived": m["archived"]}

# ---- quotations ---------------------------------------------------------------------------------------------------------------
CERT = "https://cert.europa.eu/blog/from-penetration-testing-to-cyber-threat-beware-of-artex"
CF = "https://blog.cloudflare.com/adapting-to-ai-penetration-testing-orchestrators"
FBI = "https://www.ic3.gov/CSA/2026/261113.pdf"
MS = "https://www.microsoft.com/en-us/security/blog/2026/11/25/what-defenders-need-to-know-artex-agentic-ai-framework-threat-actors-abuse/"
TALOS = "https://blog.talosintelligence.com/artex-and-beyond/"
README = "https://raw.githubusercontent.com/BaaRai/ARTEX/main/README.md"
CHECKS = [
    (CERT, "The tool relies on configurable rules and the model itself to respect scope and avoid destructive actions; there is no hard technical enforcement."),
    (CERT, "The publicly available versions are now independent forks rather than an official upstream release."),
    (CERT, "ARTEX does not include its own AI model; it integrates with external LLM providers"),
    (CERT, "Integrations and capabilities may differ between forks."),
    (CERT, "Retain all findings, including non-severe ones, in the remediation cycle"),
    (CERT, "Sanitise error responses from internet-facing devices"),
    (CERT, "Implement Multi-Factor Authentication (MFA) across all critical systems and services"),
    (CERT, "Identify internet-exposed IT assets and limit internet exposure to only those assets that require it."),
    (CF, "ARTEX was taken down by its creator Autumn-27 on October 8."),
    (CF, "The malicious exploitation of this tool runs entirely counter to its original intent"),
    (CF, "There are now over 12,000 repositories, with several hundred unique forks containing lineage from the original repository."),
    (CF, "ARTEX and its forks make up over 60% of currently known AI penetration testing orchestrators."),
    (CF, "Daily requests of AI penetration testing (pentesting) and exploitation tools has grown by 30x since October 1."),
    (CF, "we have seen over 50 framework families attempt to scan Cloudflare customers globally"),
    (CF, "We are currently tracking 50+ AI LLM agents."),
    (CF, "Each is extremely popular (1k+ GitHub stars) and fully autonomous."),
    (CF, "LuaN1aoAgent"), (CF, "Decepticon"), (CF, "Cairn"), (CF, "PentestGPT-Agent"),
    (CF, "Attackers repeatedly compromised static, non-expiring tokens running inside CI/CD pipelines"),
    (CF, "Implement a Web Application Firewall (WAF) with advanced rules such as rate limits."),
    (FBI, "removed the GitHub repository in October 2026"),
    (FBI, "made the repository unavailable on October 8, 2026"),
    (FBI, "a commercial version (ARTEX PRO)"),
    (FBI, "Since at least August 2026"),
    (FBI, "some intrusions progressing from initial targeting to privileged access in under three hours"),
    (FBI, "approximately 67,000 individuals"),
    (FBI, "more than 2,250 downstream tenants"),
    (FBI, "over 1,600 publicly exposed ARTEX console instances"),
    (FBI, "ARTEX does not include its own"),
    (FBI, "Move enterprise applications behind Zero Trust access solutions to eliminate external exposure where feasible."),
    (FBI, "Inventory all internet-facing applications"),
    (FBI, "Avoid returning detailed stack traces"),
    (FBI, "Notable campaigns include financially motivated attacks against South Korean financial institutions"),
    (FBI, "a supply chain compromise affecting ConnectWise Cloud Backup customers"),
    (FBI, "attempted sign-ins to more than 2,250 downstream tenants"),
    (FBI, "Following public disclosure of malicious usage, the original ARTEX developer removed the GitHub repository in October 2026."),
    (FBI, "rate limits"),
    (README, "every autonomous action passes through scope rules, approval gates and budgets"),
    (README, "self-hosted, LLM-driven penetration testing platform"),
]
CHECKS += [
    (MS, "ARTEX does not introduce new attack techniques; it uses common, pre-existing penetration testing tools and techniques."),
    (MS, "The most reliable and durable signal of ARTEX activity is behavioral"),
    (MS, "Since its release in July 2026, the AI-powered penetration testing framework ARTEX has been abused by many threat actors"),
    (MS, "enforce phishing-resistant MFA for administrators"),
    (MS, "Enable automatic attack disruption to contain compromised assets"),
    (TALOS, "ARTEX is an AI-enabled penetration testing framework developed under the pseudonym Autumn-27 and published on GitHub in July 2026."),
    (TALOS, "Talos found more than 700 instances of currently reachable PentAGI instances on the internet."),
    (TALOS, "Some, like Hephaestus, are command line tools which can be deployed with a single script on a VPS and are completely controllable via Telegram."),
    (TALOS, "HexStrike AI integrates with many different clients like Claude Code, VS Code, or any other client that supports MCP."),
    (TALOS, "treat tool signatures as leads, not the sole detection method"),
    (TALOS, "Protect exposed secrets: Scan public code repositories for credentials and API keys; revoke and rotate any exposed secrets immediately."),
    (TALOS, "Prepare for fast containment"),
]

pages, checks = {}, []
for url, phrase in CHECKS:
    if url not in pages:
        if url.endswith(".pdf"):
            st, raw = get(url, binary=True)
            txt = pdf_text(raw) if st == 200 else ""
            pages[url] = (st, norm(txt), re.sub(r"\s+", "", txt).lower())
        else:
            hdrs = {"Accept": "text/markdown"} if "blog.cloudflare.com" in url else {}
            st, body = get(url, hdrs)
            t = norm(text_of(body)) if "<html" in body[:400].lower() or "<article" in body else norm(body)
            pages[url] = (st, t, None)
    st, txt, nospace = pages[url]
    found = norm(phrase) in txt or (nospace is not None and re.sub(r"\s+", "", phrase).lower() in nospace)
    checks.append({"url": url, "http_status": st, "phrase": phrase, "found": found})

json.dump({"read_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "community_repository": repo,
           "pages_read": {u: s for u, (s, _, _) in pages.items()}, "quotations_checked": len(checks), "quotations_found": sum(c["found"] for c in checks),
           "missing": [c for c in checks if not c["found"]], "checks": checks}, sys.stdout, indent=2, sort_keys=True)
sys.stdout.write("\n")
