# Anueron: Market Research

Desk research, 24 December 2026. No customer interviews yet. Vendor claims are labelled, and "not documented" means we did not find a feature described, not that it is missing.

## 1. Conclusion

Voice ordering for Indian shops is **already live**. Being first is not our claim.

Our position: **a small supplier's phone line that prepares the work and waits for approval.** The combination we focus on is:

1. One engine for different jobs, set up through playbooks
2. A person approves before an order or stock changes
3. An audio clip behind each captured value

We found no competitor documenting all three together. That is a gap in what we could read, not proof that nobody offers it.

## 2. Market

| Fact | Figure | Confidence |
|---|---|---|
| Neighbourhood (kirana) stores | About 1.3 to 1.4 crore | Medium: trade body and ONDC, no method found |
| General trade share of FMCG sales | 81%, Apr to Jun 2026 | Medium: secondary report citing NielsenIQ |
| FMCG distributors | 4.5 to 5 lakh | Low: competing trade-body claims |

These describe the sector, not our reachable market. ONDC describes retailers ordering through sales visits, phone, WhatsApp, brand apps and handwritten notes.

**Not found:** reliable data on missed calls, order errors or the cost of a sales visit. We will not quote numbers for these. Interviews with 5 to 10 shops and suppliers are the next step.

## 3. Alternatives

| Product | What it does | Voice orders | Approval before stock changes | Clip per value |
|---|---|---|---|---|
| Bizom + SquadStack | Calls shops a salesperson missed | Yes, outbound | Not documented | Not documented |
| BeatRoute TeleOrder | Calls shops and answers their calls | Yes, both | Not documented; describes recording orders without manual steps | Not documented |
| Edesy | Scheduled reorder calls | Yes | Partly: distributor's team confirms | Not documented |
| FieldAssist | AI ordering when sales staff are absent | Not stated | Not documented | Not documented |
| Sarvam Voice Agents | Agent builder, with an order-capture template | Yes | Not documented | Recordings per call |
| Bolna, Ringg AI, Smallest.ai | General voice agent platforms | Not documented | Not documented | Not documented |

Sarvam is our supplier and also offers part of this. Our value has to be in approval, evidence, stock and follow-up, not in the voice agent alone.

**Demand signal (vendor claim):** Bizom and SquadStack reported more than 1,500 orders from a one-month programme covering over 14,000 shops. We found no independent study.

## 4. Where it can be used

Ranked by demand evidence, ease of building and calling risk. The last two are our judgement.

| # | Use case | Who pays | Direction | A person approves | Evidence | Calling risk |
|---|---|---|---|---|---|---|
| 1 | **Shop orders by phone** | Distributor | Inbound | Order, stock | Vendor launches | Low |
| 2 | **Restock calls** | Distributor, brand | Outbound | Order | Several vendor launches | Medium |
| 3 | Delivery confirmation | Courier, online seller | Outbound | Address change, cancellation | Vendor content | Medium |
| 4 | Dealer stock survey | Manufacturer | Outbound | Purchase order | Vendor content | Medium |
| 5 | **Product feedback** | Consumer-goods maker | Outbound | Refund, replacement | Assumption | Medium |
| 6 | Vehicle service follow-up | Workshop, dealership | Outbound | Rework, discount | Vendor content | Medium |
| 7 | Appliance service visits | Service company | Both | Technician visit | Vendor content | Medium |
| 8 | Spare-parts enquiries | Hardware wholesaler | Inbound | Quote, order | Assumption | Low |

**We demo 1, 2 and 5.** The first shows the whole journey. The second reuses it in the other direction. The third has different questions and a different result, which proves the engine is flexible; its demand is unproven.

**Likely first customers, in order:** small distributors who take orders by phone and have no sales software; regional consumer-goods makers; hardware, electrical and spare-parts wholesalers.

## 5. Rules that shape the product

Not legal advice.

- **Outbound calls placed by software.** TRAI's amendment of 18 September 2026 requires every business using them to declare this, and the numbers used, to its telecom provider first. Undeclared calls are treated as spam. This includes artificial voices.
- **Promotional calls** must use the 140 number series, with registration and Do Not Disturb checks. The 1600 series is for regulated finance and government only.
- **Inbound calls** appear to fall outside that definition, because the caller starts them. This is our reading and needs confirmation.
- **WhatsApp** needs opt-in and approved templates for messages a business starts. Meta charges for them, and pricing changed on 1 October 2026. The test number reaches up to 5 pre-added recipients, which covers a demo.

**Effect on Anueron:** inbound leads the demo, and outbound phone calling stays off until the number's declaration is confirmed.

## 6. Why this could fail

1. Established sales platforms already hold the order data and customer relationships.
2. Sarvam or another platform could add approval and stock features.
3. Noise, dialects and brand names may cause too many corrections.
4. Suppliers may prefer a person to answer.

**What would change our mind:** if fewer than 3 of 10 suppliers interviewed say missed or mistaken phone orders are a weekly problem, we should lead with a different playbook.

## Sources

**Regulators and platforms:** [TRAI, 18 Sep 2026](https://www.trai.gov.in/sites/default/files/2026-09/PR_No119of2026.pdf) · [TRAI, 10 Jul 2026](https://trai.gov.in/sites/default/files/2026-07/PR_No91of2026.pdf) · [WhatsApp pricing](https://developers.facebook.com/documentation/business-messaging/whatsapp/pricing) · [WhatsApp policy](https://whatsappbusiness.com/policy/) · [WhatsApp test numbers](https://developers.facebook.com/docs/whatsapp/cloud-api/get-started/)

**Market:** [ONDC](https://ondc.org/pages/digidukaan.html) · [store count](https://www.outlookbusiness.com/explainers/kirana-stores-under-pressure-from-q-commerce-discounts-will-fmcg-giants-stem-the-tide) · [FMCG share](https://www.clickpost.ai/blog/online-fmcg-statistics-india) · [distributors](https://businesstoday.in/india/story/give-us-margin-support-or-risk-rural-stockouts-distributors-warn-indias-fmcg-giants-535639-2026-06-08)

**Vendors:** [Bizom and SquadStack](https://cxotoday.com/media-coverage/bizom-partners-with-squadstack-ai-to-bring-voice-ai-ordering-to-indias-kirana-stores/) · [BeatRoute](https://beatroute.io/news/teleorder-ai-agent-live-orders/) · [Edesy](https://edesy.in/blog/distributor-retailer-order-taking-ai-calls-2026) · [FieldAssist](https://www.microsoft.com/en-in/aifirstmovers/FY26FieldAssist) · [Sarvam](https://www.sarvam.ai/products/voice-agents.md) · [Bolna](https://www.bolna.ai/pricing) · [Ringg AI](https://www.ringg.ai/ai-voice-agent-pricing) · [Smallest.ai](https://smallest.ai/hi/pricing/agents) · [delivery](https://caller.digital/blog/voice-ai-last-mile-delivery-logistics-india-2026-playbook) · [manufacturing](https://caller.digital/blog/voice-ai-manufacturing-industrial-operations-india-2026) · [vehicle service](https://www.haptik.ai/blog/ai-voice-agents-for-automotive)
