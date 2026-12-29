<p align="center">
  <img src="docs/assets/hero.svg" width="100%" alt="Anueron. The call is just the start. A new order for ten packets of washing powder waits for a manager, and the quantity links to the audio clip where the shopkeeper says it. Sample data.">
</p>

<p align="center">
  <a href="https://docs.sarvam.ai"><img alt="Built with Sarvam AI" src="https://img.shields.io/badge/Built_with-Sarvam_AI-7C5CE0?style=flat-square"></a>
  <a href="https://www.sarvam.ai/year-end-hackathon"><img alt="Sarvam Year-End Hackathon 2026" src="https://img.shields.io/badge/Year--End_Hackathon-2026-2B2BB8?style=flat-square"></a>
  <img alt="Track: Stop Procrastinating" src="https://img.shields.io/badge/Track-Stop_Procrastinating-1F2130?style=flat-square">
  <img alt="Status: in progress" src="https://img.shields.io/badge/Status-In_progress-8F9FF0?style=flat-square">
</p>

<p align="center">
  <b>Anueron is a voice agent that does a small business's phone work.</b><br>
  It makes and answers calls, writes down what was said and prepares the next step.<br>
  You approve it, and WhatsApp tells everyone.
</p>

<p align="center">
  <a href="#how-it-works">How it works</a> ·
  <a href="#one-engine-many-jobs">Use cases</a> ·
  <a href="#why-you-can-trust-it">Trust</a> ·
  <a href="#built-on-sarvam">Sarvam stack</a> ·
  <a href="#architecture">Architecture</a> ·
  <a href="#results">Results</a> ·
  <a href="#status">Status</a>
</p>

---

> [!NOTE]
> The build runs from 25 to 29 December 2026. This page describes what we are building; [Status](#status) shows what works today.

## The problem

A detergent maker supplies dozens of local shops. Shops call to order while the owner is driving. Orders go into a notebook. Stock gets updated later, if at all. When a shop says "I asked for 10, not 12", nobody can check.

And the feedback calls that would improve the product? Those are always for next week.

One person cannot be on every call. An AI can, but it should not change your stock because it misheard someone.

## How it works

<p align="center">
  <img src="docs/assets/how-it-works.svg" width="100%" alt="Four steps. Describe the job and review the playbook. Agents talk: they call out or pick up, and say they are AI. You approve after hearing the proof. Owner and shop get a WhatsApp confirmation.">
</p>

**One order, start to finish:** a shopkeeper calls and says *"दस पैकेट वॉशिंग पाउडर भेज दो।"* The agent checks the catalogue and reads the order back. The manager clicks `10`, hears those words and approves. The order is saved, stock is reserved, and the shop and the owner get a WhatsApp message.

## One engine, many jobs

<p align="center">
  <img src="docs/assets/playbooks.svg" width="100%" alt="Order desk, restock calls and product feedback are three playbooks. All run on one engine for voice, evidence, approval, WhatsApp and insights.">
</p>

Each job is a **playbook**: whom to talk to, what to ask, what the agent may propose and who must approve. To change the job, change the playbook.

```yaml
key: product-feedback
direction: outbound
goal: Learn what customers think of our washing powder
fields:
  - key: cleaning_score
    type: number
    ask: From 1 to 5, how well did it clean?
  - key: complaint
    type: text
    ask: Is there anything you would change?
actions:
  - use: log_feedback
```

The same approach could suit dealer surveys, delivery confirmation or service follow-ups. A job that needs a completely new kind of action still needs code, and we would rather say so.

## The day, on one screen

<p align="center">
  <img src="docs/assets/daily-summary.svg" width="100%" alt="Today's product feedback: 24 calls made, 18 completed, 2 ended early, 4 not reached. Cleaning score 4.1 out of 5 from 16 answers. Top complaint: fragrance is too strong, 7 of 18. Two items wait for a decision. Sample data.">
</p>

Every call is saved and organised: who was called, what they said and what happened next. At the end of the day, the owner sees how many calls were made, **what the answer turned out to be**, and what still needs a decision. Click any figure to open the calls behind it, or download everything to Excel.

## Why you can trust it

<p align="center">
  <img src="docs/assets/evidence.svg" width="100%" alt="A spoken quantity goes through three checks: it is in the transcript, the value fits, and the reply supports it. If all pass, it is verified. If any fails, it needs review. If it was never said, it shows as not stated.">
</p>

- **AI proposes, people approve.** No call, model or message can change an order or stock alone. The database enforces it.
- **No evidence, no value.** Every verified detail links to the moment it was said.
- **All or nothing.** Order, stock and messages are saved together, so they cannot disagree.
- **The consultant never invents a figure.** Numbers come from the database, quotes come from calls, and each answer shows its sample size.

## Built on Sarvam

| Product | Its job in Anueron |
|---|---|
| **Voice Agents** | Answers and makes calls, and looks up products while talking |
| **Saaras v4** | Transcribes the original words, with word-level timing |
| **Sarvam 105B** | Drafts playbooks, extracts details, runs the business consultant |
| **Sarvam Prism** | Gives the probability that a reply supports a value |
| **Token Factory** | EmbeddingGemma 2 finds the right quotes |

**Why Prism?** Asking a chat model "are you sure?" gives you more text. Prism returns a probability, so we can set a threshold and measure it.

## Architecture

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#E6E9FF","primaryTextColor":"#131313","primaryBorderColor":"#2B2BB8","lineColor":"#7C86C9","clusterBkg":"#F7F8FF","clusterBorder":"#C3CFFA","titleColor":"#131313","edgeLabelBackground":"#FFFFFF"}}}%%
flowchart LR
  C([Shop or customer]) <-->|call| VA[Voice Agents]
  subgraph SV[Sarvam]
    VA
    MD[Saaras, 105B,<br/>Prism, embeddings]
  end
  subgraph AN[Anueron]
    PB[Playbook engine] --> EV[Evidence checks]
    EV --> AP{Manager<br/>approves?}
    AP -->|yes| TX[(Order + stock<br/>saved together)]
  end
  VA --> PB
  EV <--> MD
  TX --> WA[WhatsApp]
  WA --> C
  WA --> O([Owner])
  classDef violet fill:#EDE7FF,stroke:#7C5CE0,color:#131313
  classDef gate fill:#1F2130,stroke:#1F2130,color:#FFFFFF
  class VA,MD violet
  class AP gate
```

A few choices we would defend in a design review:

| Choice | Reason |
|---|---|
| Build the order after the call, not during it | A mishearing never becomes an order |
| Approval is a database rule, not just a button | A bug elsewhere cannot skip it |
| Playbooks are checked data, not generated code | Easy to change, and unable to run anything unsafe |
| Browser calls go through our server | Sarvam's key never reaches the page |

Read more: [Requirements](docs/PRD.md) · [Market research](docs/MARKET.md) · [Architecture](docs/ARCHITECTURE.md) · [Security](docs/SECURITY.md) · [Deployment](docs/DEPLOYMENT.md) · [Coding standards](docs/CODING_STANDARDS.md)

## Results

We will publish what we measure, including the mistakes. Each test caller gets a persona card with known facts, so accuracy can be checked against the truth. Twenty of the 30 calls are held out from tuning.

| Metric | Target | Measured |
|---|---|---|
| Order lines fully correct | ≥ 95% | *Not yet* |
| Stated details captured as verified | ≥ 80% | *Not yet* |
| Values invented when nothing was said | 0 | *Not yet* |
| Clips that contain the claimed value | ≥ 95% | *Not yet* |
| Orders or stock changed without approval | 0 | *Not yet* |
| Consultant questions answered correctly | ≥ 18 of 20 | 18 of 20 on 28 Dec, in the third round. The first two gave 17 and 15 ([all three](eval/README.md#the-consultant)) |

The app shows the same figures, with every mistake, under Dashboard, "How accurate is Anueron?".

> [!IMPORTANT]
> **Simulated respondents.** People we know play shopkeepers and customers, with their consent. The results test Anueron, not demand for any product.

## Safety

- The agent says it is an AI and that the call is recorded
- We call only people who agreed, and "don't call again" applies everywhere
- Outgoing phone calls stay off until the number is declared to the telecom provider, as TRAI requires
- Several businesses can share one deployment. The database itself keeps their data apart
- Secret-scanning hooks check every commit and push once enabled
- No phone numbers, recordings or keys in this repository

The full rules are in [SECURITY.md](docs/SECURITY.md). What only a real call can prove is listed in [REAL_CHECKS.md](docs/REAL_CHECKS.md).

## Status

| Milestone | Planned | State |
|---|---|---|
| Market research, requirements, architecture and security design | 24 Dec | ✅ Done |
| Browser calls: a live conversation, then a saved recording and transcript | 25 Dec | ✅ Built, with the call screen in the app |
| A call becomes an order proposal with playable evidence | 25 Dec | ✅ Built. Accuracy is not measured yet |
| Approval, stock and WhatsApp confirmation | 26 Dec | 🟨 Works in the app; WhatsApp shows a preview until an account is connected |
| Incoming phone calls | 26 Dec | 🟨 The agent answers a real number. A whole order by phone is not measured yet |
| Restock and feedback playbooks, playbook builder, outgoing calls | 27 Dec | 🟨 Work in the app. Outgoing phone calls stay off until the telecom declaration; until then they run in the browser |
| Daily summary, consultant and Excel export | 28 Dec | ✅ Built |
| Evaluation | 28 Dec | 🟨 [Persona cards](eval/README.md), the report command and the accuracy page are ready. The calls are not made yet. The consultant's 20 questions were asked |
| Demo by private link | 28 Dec | 🟨 Built. It opens once calls are shared with the callers' consent |
| Demo video and submission | 29 Dec | ⬜ Planned |

**Contributing now:** install [gitleaks](https://github.com/gitleaks/gitleaks), then run `make hooks`. Copy `.env.example` to `.env` for your own keys; Git ignores it. Setup steps, the live link and the demo video will be added as they become real.

---

<p align="center">
  Built for the <a href="https://www.sarvam.ai/year-end-hackathon">Sarvam Year-End Hackathon</a>.<br>
  <sub>An independent hackathon project, not an official Sarvam product. Visuals are illustrations with sample data.</sub>
</p>
