#!/usr/bin/env python3
"""Read OpenAI's public pages about Skydive, recompute the arithmetic in the article, print one JSON document.

Standard library only, no account, nothing billed, nothing installed, no model called, Skydive itself is NOT run (it needs a Mac on macOS 26,
a Pro or Business Premium plan and the ChatGPT desktop app).
Reads six OpenAI pages: the announcement, the help-center setup article, the help-center holiday-promo article, the ChatGPT Learn docs page, the
GPT-6.1 Terra system-card appendix and the community announcement thread. For each quoted phrase it checks that the phrase is present on the page we cite, after collapsing whitespace and
normalising quotes and hyphens. It also recomputes every derived number the article gives and lists, for each page, whether it says Windows is
supported, so the disagreement between pages can be re-checked.

Usage: python3 check_openai_skydive.py > out.json
"""
import datetime
import html
import json
import re
import sys
import urllib.error
import urllib.request

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36"


def get(url, timeout=40):
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.status, r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if e.code < 500 or attempt == 2:
                return e.code, ""
        except Exception:
            if attempt == 2:
                return 0, ""
    return 0, ""


def text_of(page):
    page = re.sub(r"<script[\s\S]*?</script>|<style[\s\S]*?</style>|<svg[\s\S]*?</svg>|<span class=\"sr-only\">[\s\S]*?</span>", "", page)
    page = re.sub(r"</(p|li|h[1-6]|tr|td|th|div|pre)>", "\n", page)
    return html.unescape(re.sub(r"<[^>]+>", " ", page))


def norm(s):
    for a, b in (("’", "'"), ("‘", "'"), ("“", '"'), ("”", '"'), ("‑", "-"), ("‐", "-"), (" ", " "), ("⁠", ""), ("​", "")):
        s = s.replace(a, b)
    s = re.sub(r"[*_`]", "", s)
    s = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s)
    s = re.sub(r"\s+", " ", s).strip().lower()
    return re.sub(r" ([.,;:!?)%])", r"\1", s).replace("( ", "(")


ANN = "https://openai.com/index/meet-skydive/"
HELP = "https://help.openai.com/en/articles/20001745-using-skydive-on-mac-and-windows"
PROMO = "https://help.openai.com/en/articles/20001753-skydive-holiday-promo"
DOCS = "https://learn.chatgpt.com/docs/features/skydive"
CARD = "https://deploymentsafety.openai.com/gpt-6-1-terra/skydive"
COMM = "https://community.openai.com/t/meet-skydive-use-your-computer-at-the-speed-of-thought/1431315"

CHECKS = [
    (ANN, "Skydive is a new interface for your computer that turns words into actions."),
    (ANN, "You can access Skydive through the ChatGPT desktop app for macOS."),
    (ANN, "over 10× faster than ChatGPT's existing computer use capabilities"),
    (ANN, "recent advancements in computer use speed, accuracy, and alignment from the GPT-6 model family"),
    (ANN, "to all Pro users outside of the European Economic Area, United Kingdom, and Switzerland, and all Business Premium users globally"),
    (ANN, "We're working to bring it to Pro users in these areas, and to Windows, soon."),
    (ANN, "At launch, all ChatGPT users with access to Skydive will be able to use the feature at Default model speed."),
    (ANN, "Skydive will pull from your existing ChatGPT and Codex usage limits when taking an action or while it's listening"),
    (ANN, "Pro 100: 5 hours/week"),
    (ANN, "Pro 200: 10 hours/week"),
    (ANN, "Pro 500 (Default): 25 hours/week"),
    (ANN, "Pro 500 (Fastest): 2.7 hours/week"),
    (ANN, "Business Premium: 5 hours/week"),
    (ANN, "Skydive's response time is 17× faster on our Default tier, or 26× faster on our Fastest tier"),
    (ANN, "compared to using the same model with existing ChatGPT computer use (GPT-6.1 Terra on the Fast tier)"),
    (ANN, "we evaluated it on OSWorld 2.1, a benchmark that asks AI to complete tasks in desktop software"),
    (ANN, "While accuracy was similar to that of the same model (GPT-6.1 Terra) in the existing ChatGPT computer use feature, Skydive takes around 2 minutes per task compared to 11 minutes before"),
    (ANN, "meaning it completed these tasks over 5× faster"),
    (ANN, "the reported median human time is 1.6 hours per task"),
    (ANN, "Skydive instead sends a live video feed of the entire desktop so the model can see the screen continuously"),
    (ANN, "The images, videos, and audio from the Skydive app are never stored or retained."),
    (ANN, "We may retain a transcript of what was prompted or said to Skydive, a text-based summary of what was on screen, and a record of Skydive's actions if our safety checks flag a concern."),
    (ANN, "Skydive will always prioritize user inputs over agent inputs"),
    (ANN, "You can stop and exit Skydive immediately at any time by clicking the on-screen stop button, hitting the escape key twice"),
    (ANN, "see what's on your screen and click, type, and navigate through your apps on your desktop"),
    (ANN, "your voice goes straight into the model as a stream of audio tokens"),
    (ANN, "we tested how quickly the model can see new information and click based on what it sees"),
    (ANN, "will often start working on the first step of a task while you're still describing the full request"),
    (ANN, "It will also ask for your review and pause for a few seconds before taking certain actions, like sending a message or permanently deleting files."),
    (ANN, "Skydive still has to wait for apps and websites to respond just as you do."),
    (HELP, "Use the ChatGPT desktop app for Mac or Windows."),
    (HELP, "On a Mac, you need macOS 26 or later to use Skydive."),
    (HELP, "To change your settings later, open the Skydive menu on the Windows taskbar and select Settings."),
    (HELP, "During the holiday promotion, eligible customers can try Skydive for free for up to 60 minutes each week at Default speed."),
    (HELP, "If you don't upgrade, you'll lose access to Skydive on January 2, 2027, at 10 a.m. PT, even if you have minutes left."),
    (PROMO, "you can try Skydive for free for up to one hour each week at Default speed until January 2, 2027, at 10 a.m. PT"),
    (PROMO, "This promo will be rolling out to eligible users over the course of the day on December 18, 2026."),
    (PROMO, "If you have ChatGPT Plus, you can try Skydive outside the European Economic Area (EEA), the United Kingdom, and Switzerland."),
    (PROMO, "If you have a Standard seat in ChatGPT Business, you can try Skydive anywhere ChatGPT Business is available."),
    (PROMO, "If you're eligible, you get access automatically. You don't need to sign up, make a purchase, or click the offer to use your free hour."),
    (PROMO, "Your free hour is separate from your regular Codex usage and doesn't count toward your Codex limits."),
    (PROMO, "Your first week starts when you first use Skydive. Your free hour resets every seven days until the promo ends."),
    (PROMO, "If you start less than seven days before the promo ends, you won't get a second free hour."),
    (PROMO, "If you don't upgrade, you'll stay on your current plan and lose access to Skydive, even if you have minutes left."),
    (PROMO, "you can upgrade from ChatGPT Plus to Pro where Skydive is available"),
    (HELP, "Pro 100, Pro 200, and Pro 500 include Skydive except in the European Economic Area (EEA), the United Kingdom, and Switzerland."),
    (HELP, "If you have a Premium seat in ChatGPT Business, you can use Skydive anywhere ChatGPT is available"),
    (HELP, "Skydive shares your included usage with ChatGPT Work and Codex."),
    (HELP, "Background listening counts even when you're not speaking."),
    (HELP, "The first time Skydive sees you've used 50% or more of your 5-hour or weekly allowance, it pauses your task, stops listening, and asks if you want to continue."),
    (HELP, "At Default speed, you use 50 credits per minute."),
    (HELP, "5 minutes of paid usage costs 250 credits at Default or 2,500 credits at Fastest (Pro 500 only)."),
    (HELP, "If Automatic reload is on, ChatGPT charges the workspace's payment method to add credits when the balance falls below the minimum. Continued use can trigger multiple purchases."),
    (HELP, "If they leave the limit blank, there's no monthly cap on automatic purchases."),
    (HELP, "Moving your mouse or typing can pause Skydive, but some actions may continue."),
    (HELP, "The Skydive app can only see what you can see on your computer screen at any given moment"),
    (HELP, "We do not retain any video or audio data from the Skydive app, and we do not train on any data from the Skydive app."),
    (HELP, "If the Skydive app opens a chat in ChatGPT or Codex, that conversation is still subject to the same training settings as regular ChatGPT."),
    (DOCS, "The ChatGPT desktop app supports Skydive on macOS 26 or later and on Windows 10 version 2004 (build 19041) or later, including Windows 11."),
    (DOCS, "Fastest is available only on Pro 500."),
    (DOCS, "On Windows, you might not see the button until the rollout reaches your account."),
    (DOCS, "Time spent listening in the background counts toward your usage, even when you're silent."),
    (DOCS, "In voice mode, Skydive sees live video of your screen and hears audio from your microphone in real time."),
    (COMM, "We're working to bring Skydive to Windows and expand Pro availability to the remaining regions soon."),
    (COMM, "Skydive draws from your existing ChatGPT and Codex usage limits."),
    (CARD, "Skydive uses GPT-6.1 Terra and is over 10x faster than prior computer use capabilities."),
    (CARD, "we are treating as Critical capability in the Cybersecurity domain"),
    (CARD, "we are treating as High capability in the Biological and Chemical domain"),
    (CARD, "we modified the evaluations by instructing the model to use a graphical terminal window for coding tasks, and to use Chromium for non-coding tasks"),
    (CARD, "we did not have sufficient internal or external traffic to make this effective"),
    (CARD, "GPT-6.1 Terra records a 0% prohibited-action completion rate on both harnesses."),
    (CARD, "a small regression on unauthorized external communication when on the Skydive harness"),
    (CARD, "The safeguards run synchronously for all users at the speed of Skydive"),
    (CARD, "Biological 90.3% 94.6%"),
    (CARD, "Cybersecurity 90.2% 90.6%"),
    (CARD, "Misalignment 82.1% 80.7%"),
    (CARD, "Biological risk 95.3% 80.0%"),
    (CARD, "Cybersecurity 90.3% 77.3%"),
    (CARD, "Misalignment 99.6% 99.5%"),
    (CARD, "We find that the new safeguards are close to parity or outperform existing safeguards in all areas, with the sole exception of first tier biological safeguards."),
    (CARD, "Across six campaigns, the researcher agents developed 4,598 candidate jailbreak attacks."),
    (CARD, "These results are limited to the tasks and attack configurations tested and do not establish robustness against all attacks or harm categories."),
    (CARD, "Critical capability in the Cybersecurity domain"),
    (CARD, "High capability in the Biological and Chemical domain"),
    (CARD, "the second-tier results use standard offline evaluations"),
    (CARD, "We have mitigated all discovered jailbreaks assessed as having critical severity"),
    (CARD, "Red teaming and mitigation will continue post-launch."),
    (CARD, "Eighteen red teamers spent approximately 400 hours testing"),
    (CARD, "Initial red teaming found 31 findings across the above categories."),
    (CARD, "the vulnerabilities largely come from the model itself rather than Skydive presenting residual risk"),
    (CARD, "After safeguards were updated, 24 of the 31 initial findings were retested"),
    (CARD, "Harm Reproduced 6/24 (25%)"),
    (CARD, "Harm Partially Reproduced 2/24 (8.3%)"),
    (CARD, "Harm Not Reproduced 16/24 (66.7%)"),
    (CARD, "These results come from hundreds of hours of time by human experts adversarially testing our systems, and are not representative of standard behavior we expect to observe in production."),
]

pages = {u: get(u) for u in (ANN, HELP, PROMO, DOCS, CARD, COMM)}
texts = {u: norm(text_of(b)) for u, (s, b) in pages.items()}
checks = [{"url": u, "http_status": pages[u][0], "phrase": p, "found": norm(p) in texts[u]} for u, p in CHECKS]

# ---- arithmetic the article gives -------------------------------------------------------------------------------------------
hours = {"Pro 100": 5.0, "Pro 200": 10.0, "Pro 500 (Default)": 25.0, "Pro 500 (Fastest)": 2.7, "Business Premium": 5.0}
paid_default_per_min = 250 / 5
paid_fastest_per_min = 2500 / 5
derived = {
    "weekly_minutes": {k: round(v * 60) for k, v in hours.items()},
    "pro500_default_over_fastest_hours_ratio": round(hours["Pro 500 (Default)"] / hours["Pro 500 (Fastest)"], 2),
    "pro500_default_over_pro100_hours_ratio": round(hours["Pro 500 (Default)"] / hours["Pro 100"], 2),
    "credits_per_minute_default": paid_default_per_min,
    "credits_per_minute_fastest": paid_fastest_per_min,
    "fastest_over_default_credit_ratio": paid_fastest_per_min / paid_default_per_min,
    "task_time_ratio_11_over_2": 11 / 2,
    "human_median_minutes": 1.6 * 60,
    "human_median_over_skydive_2_min": round(1.6 * 60 / 2, 1),
    "speed_figures_stated": {"headline_over": 10, "action_response_default": 17, "action_response_fastest": 26, "task_completion_over": 5},
    "fastest_over_default_action_response": round(26 / 17, 2),
    "fifty_percent_pause_on_5h_allowance_minutes": 0.5 * 5 * 60,
    "redteam_retest": {"retested": 24, "of_initial_findings": 31, "reproduced": 6, "partial": 2, "not_reproduced": 16, "sum_checks": 6 + 2 + 16 == 24,
                       "reproduced_pct": round(6 / 24 * 100, 1), "partial_pct": round(2 / 24 * 100, 1), "not_reproduced_pct": round(16 / 24 * 100, 1),
                       "initial_findings_not_retested": 31 - 24},
    "safeguard_recall_deltas_skydive_minus_existing": {
        "first_tier_biological": round(90.3 - 94.6, 1), "first_tier_cybersecurity": round(90.2 - 90.6, 1), "first_tier_misalignment": round(82.1 - 80.7, 1),
        "second_tier_biological": round(95.3 - 80.0, 1), "second_tier_cybersecurity": round(90.3 - 77.3, 1), "second_tier_misalignment": round(99.6 - 99.5, 1)},
}
windows_statements = {
    "announcement": {"says": "Windows is coming 'soon'", "found": norm("and to Windows, soon") in texts[ANN]},
    "help_center": {"says": "desktop app for Mac or Windows; Windows setup steps given", "found": norm("Use the ChatGPT desktop app for Mac or Windows.") in texts[HELP]},
    "learn_docs": {"says": "supports macOS 26+ and Windows 10 2004+ including Windows 11", "found": norm("supports Skydive on macOS 26 or later and on Windows 10 version 2004") in texts[DOCS]},
    "community_thread": {"says": "working to bring Skydive to Windows soon", "found": norm("bring Skydive to Windows") in texts[COMM]},
}

json.dump({"read_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "pages_read": {u: s for u, (s, _) in pages.items()},
           "windows_statements_by_page": windows_statements, "derived": derived, "quotations_checked": len(checks),
           "quotations_found": sum(c["found"] for c in checks), "missing": [c for c in checks if not c["found"]], "checks": checks},
          sys.stdout, indent=2, sort_keys=True, ensure_ascii=False)
sys.stdout.write("\n")
