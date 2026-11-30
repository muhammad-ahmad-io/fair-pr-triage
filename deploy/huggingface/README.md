---
title: Fair PR Triage
emoji: 🔀
colorFrom: blue
colorTo: gray
sdk: docker
app_port: 7860
pinned: false
license: mit
short_description: Rank pull requests by risk, fairly to first-time contributors
---

# Fair PR Triage

Paste a GitHub pull request to see the chance it won't be merged within 30 days, the model's exact reasons,
what-if suggestions for the contributor, and what two rule-based "anti-slop" filters would do. Rank a whole
repository's queue, explore the evaluation and the fairness trade-off, or ask questions about the project.

The ML model makes every score; an optional Gemini layer only rewords the model's output and is checked
for invented numbers. Fair PR Triage never closes a pull request.

Source: https://github.com/muhammad-ahmad-io/fair-pr-triage

Maintained by Malik Muhammad Ahmad ([GitHub](https://github.com/muhammad-ahmad-io), [LinkedIn](https://www.linkedin.com/in/malik-ahmad-758774299/)), with Faizan Ali.
