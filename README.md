<p align="center">
  <img src="docs/assets/hero.svg" width="100%" alt="Anueron. Every number has a real voice behind it. A results table shows an 18% margin linked to the audio clip where the shopkeeper says it. Sample data.">
</p>

<p align="center">
  <a href="https://docs.sarvam.ai"><img alt="Built with Sarvam AI" src="https://img.shields.io/badge/Built_with-Sarvam_AI-E9762B?style=flat-square"></a>
  <a href="https://www.sarvam.ai/year-end-hackathon"><img alt="Sarvam Year-End Hackathon 2026" src="https://img.shields.io/badge/Year--End_Hackathon-2026-2B2BB8?style=flat-square"></a>
  <img alt="Track: Stop Procrastinating" src="https://img.shields.io/badge/Track-Stop_Procrastinating-1F2130?style=flat-square">
  <img alt="Status: design complete, build starting" src="https://img.shields.io/badge/Status-Build_starting-8F9FF0?style=flat-square">
</p>

<p align="center">
  <b>Anueron makes the market research calls you keep putting off.</b><br>
  Voice agents phone people in their own language, answers land in a spreadsheet,<br>
  and an AI consultant tells you what they mean.
</p>

<p align="center">
  <a href="#how-it-works">How it works</a> ·
  <a href="#why-you-can-trust-a-number">Trust</a> ·
  <a href="#built-on-sarvam">Sarvam stack</a> ·
  <a href="#architecture">Architecture</a> ·
  <a href="#results">Results</a> ·
  <a href="#status">Status</a>
</p>

---

> [!NOTE]
> The design is complete and the build runs from 25 to 29 December 2026. This page describes what we are building; [Status](#status) shows what works today.

## The problem

You want to launch a namkeen brand. First you need to know what kirana shops stock, what margin they earn and how long they get credit.

That means dozens of phone calls, often in another language, with notes you can't check later. When you work alone, it is the task you keep moving to next week. So you decide on instinct.

## How it works

<p align="center">
  <img src="docs/assets/how-it-works.svg" width="100%" alt="Four steps. Say the goal: Anueron drafts the questions and you approve. Agents call: they speak Hindi, say they are AI and ask permission. Answers checked: each value must match what was said. Ask the consultant: answers come with counts, quotes and sample size.">
</p>

**The moment that matters:** the table says a shop earns an 18% margin. Click `18%` and hear the shopkeeper say *"हमको अठारह परसेंट मिलता है।"*

## Why you can trust a number

AI can fill a spreadsheet with confident mistakes. In Anueron, a value has to earn its place.

<p align="center">
  <img src="docs/assets/evidence.svg" width="100%" alt="A spoken answer goes through three checks: it is in the transcript, the value fits, and the reply supports it. If all pass, it is verified. If any fails, it needs review. If it was never said, it shows as not stated.">
</p>

- **No evidence, no value.** The database rejects a verified answer that isn't linked to the respondent's words.
- **The model never writes a figure.** Averages and counts come from SQL. Quotes come from retrieval. The consultant connects them.
- **Small samples stay small.** Every figure shows its sample size, and fewer than five answers never become an average.

## Built on Sarvam

| Product | Its job in Anueron |
|---|---|
| **Voice Agents** | Calls the respondent and holds the conversation |
| **Saaras v4** | Transcribes the original words, with word-level timing |
| **Sarvam 105B** | Drafts questions, extracts answers, runs the consultant |
| **Sarvam Prism** | Gives the probability that a reply supports a value |
| **Token Factory** | EmbeddingGemma 2 finds the right quotes |

**Why Prism?** Asking a chat model "are you sure?" gives you more text. Prism returns a probability, so we can set a threshold and measure it.

## Architecture

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#E6E9FF","primaryTextColor":"#131313","primaryBorderColor":"#2B2BB8","lineColor":"#7C86C9","clusterBkg":"#F7F8FF","clusterBorder":"#C3CFFA","titleColor":"#131313","edgeLabelBackground":"#FFFFFF"}}}%%
flowchart LR
  U([Founder]) --> APP
  subgraph AN[Anueron]
    APP[React + FastAPI] --> DB[(PostgreSQL<br/>data, queue, vectors)]
    WK[Worker] --> DB
  end
  subgraph SV[Sarvam]
    VA[Voice Agents]
    ST[Saaras v4]
    LM[Sarvam 105B]
    PR[Prism]
    EM[EmbeddingGemma 2]
  end
  WK --> VA
  WK --> ST
  WK --> LM
  WK --> PR
  WK --> EM
  APP --> LM
  VA -->|phone call| R([Respondent])
  classDef orange fill:#FFE9D9,stroke:#E9762B,color:#131313
  class VA,ST,LM,PR,EM orange
```

A few choices we would defend in a design review:

| Choice | Reason |
|---|---|
| Never retry a call with an unknown outcome | Calling someone twice is worse than missing a call |
| Transcribe the recording ourselves | Call webhooks return English text; we need the original words and their timing |
| Typed metric tool, not generated SQL | Easier to test, and no SQL injection from a prompt |
| One PostgreSQL for data, queue and vectors | Fewer moving parts for one developer in five days |

Read more: [Product requirements](docs/PRD.md) · [Architecture](docs/ARCHITECTURE.md) · [Security](docs/SECURITY.md) · [Coding standards](docs/CODING_STANDARDS.md)

## Results

We will publish what we measure, including the mistakes. Each test caller gets a persona card with known answers, so accuracy can be checked against the truth. Twenty of the 30 calls are held out from tuning.

| Metric | Target | Measured |
|---|---|---|
| Verified values that are correct | ≥ 95% | *Not yet* |
| Stated answers captured as verified | ≥ 80% | *Not yet* |
| Values invented when nothing was said | 0 | *Not yet* |
| Clips that contain the claimed answer | ≥ 95% | *Not yet* |
| Consultant questions answered correctly | ≥ 18 of 20 | *Not yet* |

> [!IMPORTANT]
> **Simulated respondents.** People we know play shopkeepers, with their consent. The results test Anueron. They say nothing about the real namkeen market.

## Calling people responsibly

- Only people who agreed to an AI call and to being recorded
- The agent says it is an AI and asks permission before the first question
- "Don't call again" is honoured across every study
- No phone numbers or real recordings in this repository

The full rules are in [SECURITY.md](docs/SECURITY.md).

## Status

| Milestone | Planned | State |
|---|---|---|
| Requirements, architecture and security design | 24 Dec | ✅ Done |
| A recording becomes one verified row with a playable clip | 25 Dec | ⬜ Next |
| Study drafting, consent and live calls | 26 Dec | ⬜ Planned |
| Consultant and Excel export | 27 Dec | ⬜ Planned |
| Evaluation and public demo | 28 Dec | ⬜ Planned |
| Demo video and submission | 29 Dec | ⬜ Planned |

Setup steps, the live link and the demo video will be added here as they become real.

---

<p align="center">
  Built for the <a href="https://www.sarvam.ai/year-end-hackathon">Sarvam Year-End Hackathon</a>.<br>
  <sub>An independent hackathon project, not an official Sarvam product. Visuals are illustrations with sample data.</sub>
</p>
