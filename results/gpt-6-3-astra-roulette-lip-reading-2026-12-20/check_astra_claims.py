#!/usr/bin/env python3
"""Check what OpenAI's own pages say about GPT-6.3 Astra video and audio, and recompute the arithmetic behind the viral roulette and lip-reading claims.

Standard library only, no account, nothing billed, no model called. GPT-6.3 Astra is NOT run and no roulette or lip-reading test is performed.
Reads: OpenAI's launch post, its two help-center articles (video and audio understanding), the GPT-6.3 Astra system card, the 2012 roulette paper
(Small and Tse, arXiv 1204.6412) and Spectrum AI Labs's roundup of the viral tests. For each quoted phrase it checks the phrase is present on the page we
cite (whitespace, quotes and hyphens normalised). It also counts how often "lip reading" and "roulette" appear on each OpenAI page, and recomputes every
derived number on the article.

Not machine-checked: pasqualepillitteri.it answers scripted requests with HTTP 520, so the figures the article attributes to it (Alex Volkov's lip-reading
test and the frame-by-frame reading of the roulette clip) were read with a fetch tool on 2026-12-19, and only their internal arithmetic is checked below.

Usage: python3 check_astra_claims.py > out.json
"""
import datetime
import html
import json
import math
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
    page = re.sub(r"<math[\s\S]*?</math>", lambda m: " " + (re.search(r'alttext="([^"]*)"', m.group(0)) or [0, ""])[1] + " ", page)
    page = re.sub(r"<script[\s\S]*?</script>|<style[\s\S]*?</style>|<svg[\s\S]*?</svg>|<span class=\"sr-only\">[\s\S]*?</span>", "", page)
    page = re.sub(r"</(p|li|h[1-6]|tr|td|th|div|pre)>", "\n", page)
    return html.unescape(re.sub(r"<[^>]+>", " ", page))


def norm(s):
    for a, b in (("’", "'"), ("‘", "'"), ("“", '"'), ("”", '"'), ("‑", "-"), ("‐", "-"), (" ", " "), ("⁠", ""), ("​", "")):
        s = s.replace(a, b)
    s = re.sub(r"[*_`]", "", s)
    s = re.sub(r"\s+", " ", s).strip().lower()
    return re.sub(r" ([.,;:!?)%])", r"\1", s).replace("( ", "(")


ANN = "https://openai.com/index/introducing-gpt-6-3-astra/"
VID = "https://help.openai.com/en/articles/20001708-analyze-uploaded-videos-with-video-understanding"
AUD = "https://help.openai.com/en/articles/20001743-analyze-uploaded-audio-with-audio-understanding"
CARD = "https://deploymentsafety.openai.com/gpt-6-3-astra"
PAPER = "https://arxiv.org/html/1204.6412v2"
SPEC = "https://spectrumailab.com/blog/gpt-6-3-astra-capabilities-2026"

CHECKS = [
    (ANN, "And for the first time, Astra can perceive motion and sound directly."),
    (ANN, "This allows it to understand how speech, audio, and action fit together, picking up on details that a transcript or still frames would miss."),
    (ANN, "GPT-6.3 Astra can process sound directly as tokens, much as it does text and images"),
    (ANN, "In video, Astra can pick up on movements too subtle to notice in still frames and understand how sounds line up with the action on screen."),
    (ANN, "Astra can also decide when to revisit a few seconds of an hour-long video at a higher frame rate or listen again to a short exchange"),
    (ANN, "We gave GPT-6.3 Astra an AI-generated video of a tennis rally from a single camera angle behind the server."),
    (ANN, "By listening for each racket hit and watching the movements of the players and the ball, Astra reconstructed the ball's path in three dimensions"),
    (ANN, "from lip sync to speaker attribution and camera-motion analysis"),
    (ANN, "Our safety checks review transcripts of audio and video uploads, and selected video frames for biological and cyber-specific risks."),
    (ANN, "rolling out starting today in ChatGPT and Codex for all Plus, Pro, Business, Edu, and Enterprise users"),
    (ANN, "simply drop in a video or audio recording and ask Astra a question about it"),
    (VID, "Attach an MP4 or WebM video that you have permission to share. The file can be up to 512 MB."),
    (VID, "Check important details against the original recording."),
    (VID, "Answers, timestamps, speech recognition, and speaker identification can be incomplete or inaccurate."),
    (VID, "Video Understanding may inspect only parts of a recording. It can miss brief events, fast motion, or small text."),
    (VID, "A video without an audio track can still be analyzed visually."),
    (VID, "Do not assume the whole clip was analyzed."),
    (VID, "Video Understanding is unavailable in Temporary Chat"),
    (AUD, "Answers can miss quiet sounds or overlapping speech, and estimates about timing or who is speaking can be inaccurate."),
    (PAPER, "Predicting the outcome of roulette"),
    (PAPER, "successfully predict the half of the wheel in which the ball would stop in 13 of 22 trials (random with p<0.15)"),
    (PAPER, "700 trials of our automated image recognition software used to predict the outcome of independent spins of a roulette wheel"),
    (PAPER, "In all our trials we use a regulation casino-grade roulette wheel"),
    (PAPER, "mechanical count of rotation of the ball and the wheel"),
    (PAPER, "we conduct only limited experiments with this apparatus"),
    (PAPER, "we are more interested in determining how much of an edge can be achieved under ideal conditions"),
    (PAPER, "A determined gambler could certainly extend this analysis with a more substantial data set relating to their particular wheel of interest."),
    (SPEC, "I do not have access to GPT-6.3 Astra, so none of this is my own test. Every result below is what the person who ran it reported."),
    (SPEC, "Lip reading did badly in the one blind test I found, about one phrase in three, and the roulette claims have not held up."),
    (SPEC, "It got about one phrase in three right overall."),
    (SPEC, "For the speaker on screen in his clip it managed 2 of 12."),
    (SPEC, "Note Adobe's wording. It says lip sync, which means checking that mouths match the sound."),
    (SPEC, "Nothing on OpenAI's page claims lip reading, which is working out the words with no sound at all."),
    (SPEC, "reported 0 correct out of 16 spins"),
    (SPEC, "bets are closed early, modern wheels are built to defeat timing tricks, and filming or devices at the table are banned, often as a crime"),
    (SPEC, "used an animation that repeated the same spin every time, so Astra only had to learn the pattern"),
    (SPEC, "The clip of Astra naming a die hidden under a cup has been reposted by big accounts, but the reposts I found describe it as unverified"),
    (SPEC, "Astra had ten guesses per video and found the real code in four of the five."),
    (SPEC, "Nobody can check those against what was really said"),
]

pages = {u: get(u) for u in (ANN, VID, AUD, CARD, PAPER, SPEC)}
texts = {u: norm(text_of(b)) for u, (s, b) in pages.items()}
checks = [{"url": u, "http_status": pages[u][0], "phrase": p, "found": norm(p) in texts[u]} for u, p in CHECKS]

# ---- does OpenAI say anything about lip reading or roulette? ----------------------------------------------------------------
def count(pattern, u):
    return len(re.findall(pattern, texts[u]))

mentions = {u: {"lip_reading": count(r"lip.?read", u), "lip_sync": count(r"lip sync", u), "roulette": count(r"roulette", u), "page_http_status": pages[u][0],
                "characters_read": len(texts[u])} for u in (ANN, VID, AUD, CARD)}

# ---- arithmetic ----------------------------------------------------------------------------------------------------------------
def binom_tail(n, p, k):
    return sum(math.comb(n, i) * p**i * (1 - p) ** (n - i) for i in range(k, n + 1))


p_exact = 1 / 37
derived = {
    "roulette_pockets": 37,
    "chance_exact_number_one_spin_pct": round(p_exact * 100, 2),
    "chance_three_adjacent_pockets_one_spin_pct": round(3 / 37 * 100, 2),
    "chance_at_least_one_exact_hit_in_25_random_guesses_pct": round((1 - (36 / 37) ** 25) * 100, 1),
    "expected_exact_hits_in_100_spins": round(100 * p_exact, 2),
    "chance_10_or_more_exact_hits_in_100_random_spins_pct": round(binom_tail(100, p_exact, 10) * 100, 4),
    "chance_15_or_more_exact_hits_in_100_random_spins_pct": round(binom_tail(100, p_exact, 15) * 100, 8),
    "house_edge_single_number_european_pct": round((1 - 36 / 37) * 100, 2),
    "paper_half_wheel_hits": {"hits": 13, "trials": 22, "hit_rate_pct": round(13 / 22 * 100, 1),
                              "expected_return_formula_36_over_18_times_13_over_22_minus_1_pct": round((36 / 18 * 13 / 22 - 1) * 100, 1),
                              "binomial_tail_13_or_more_of_22_at_p_half_pct": round(binom_tail(22, 0.5, 13) * 100, 1),
                              "paper_states_random_p_below": 0.15},
    "rebuild_0_of_16": {"spins": 16, "random_expected_exact_hits": round(16 * p_exact, 2), "chance_of_zero_hits_if_guessing_pct": round((36 / 37) ** 16 * 100, 1)},
    "reported_by_pillitteri_not_machine_checked": {
        "volkov_reference_words": 184, "astra_alone_words_correct_reported": 15, "astra_alone_pct_computed": round(15 / 184 * 100, 1), "astra_alone_pct_reported": 8.2,
        "with_four_models": {"right": 135, "wrong": 21, "skipped": 28, "made_up": 3, "sums_to_reference": 135 + 21 + 28 == 184,
                             "accuracy_counting_wrong_skipped_and_made_up_pct": round((184 - 21 - 28 - 3) / 184 * 100, 1),
                             "share_right_pct": round(135 / 184 * 100, 1), "pct_reported": 71.7},
        "guizang_40_of_90_characters_pct": round(40 / 90 * 100, 1)},
    "openai_claims_about_lip_reading": "none: see openai_page_mentions",
}

json.dump({"read_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "pages_read": {u: s for u, (s, _) in pages.items()},
           "openai_page_mentions": mentions, "derived": derived, "quotations_checked": len(checks), "quotations_found": sum(c["found"] for c in checks),
           "missing": [c for c in checks if not c["found"]], "checks": checks}, sys.stdout, indent=2, sort_keys=True, ensure_ascii=False)
sys.stdout.write("\n")
