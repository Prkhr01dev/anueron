# Anueron: Checks that need a real call

Everything else about issues #5, #6, #7, #9, #12, #13 and #16 is covered by tests with fakes. These points need a person, a voice and a phone. **Five short calls cover all of them:** three in the browser, one in, one out. A call reserves ₹4.50 for each started minute, so five calls of 3 minutes cost about ₹68 at most.

Use synthetic names and your own phones, and never paste a number, key or recording into an issue. Before you start, run `make smoke-live` on the laptop: it asks first and costs less than ₹2. If it fails, fix that first, because no call can then be read.

## 1. Three browser calls: #6, #5

*Criteria: "An authorised tester can talk to any playbook"; "All three playbooks run from configuration".*

**Before:** under **Playbooks**, all three say "Published". The start button is there; otherwise the page says why not. Use headphones.

1. **Calls → Start a test call.** Under "Who should answer?" choose **Order desk**, then **Start the call** and allow the microphone.
2. Speak as in the table. Once, press **Mute**, say something, and press **Unmute**. Press **End call**, then **Open this call**.
3. **Start another** for **Restock calls**, then for **Product feedback**.

| Playbook | Say | Must be captured |
|---|---|---|
| Order desk | A product from **Stock**, "दस पैकेट… नहीं, बारह", and a day | 12, not 10, and the day |
| Restock calls | What runs low, and an order for it | What runs low, and the order |
| Product feedback | "चार", fragrance, price, one complaint | 4, both choices, the complaint |

**Must be seen and heard:** the agent first says that it is an AI and that the call is recorded. "Live captions" shows both sides. What you said while muted is not answered. After a few minutes the call page shows "Conversation" and "What was captured".

## 2. One call to our number: #13, #9, #7, #12

*Criteria: "The agent completes the playbook on a phone call"; "The order is read back, and the caller is told a manager will confirm"; "The agent can say whether a product is available"; the clip matches by ear; "Status shows sent, delivered or failed".*

The site has answered real calls since 27 Dec. If **Calls → Incoming** has one that shows a point below, note it and leave that point out here.

**Before:**

- **Playbooks → Order desk** says "Answers the number that ends in …".
- **Stock** has one product with plenty and one with 0.
- `python -m app.cli businesses` says that your business may reach people.
- WhatsApp is connected (`MESSAGES_ENABLED=true` and the four `WHATSAPP_` settings), and Meta has approved `order_confirmed` in English (`en`) and Hindi (`hi`) with exactly the words of `order.approved` in `backend/app/notifications/templates.py`.
- **Contacts** has the phone you call from and, with the type "Owner", another phone. Both agreed to WhatsApp, and really did.

1. Call the number. Ask if each of the two products is available. Order the one in stock: "दस पैकेट… नहीं, बारह". Let the agent finish.
   **Hear:** one is available and the other is not; 12 is read back; a manager will confirm.
2. Open the request in **Approvals**. Press the play button beside the words.
   **Hear:** your own voice saying "बारह", not cut off. The line says "Verified" and 12.
3. Check that "If you approve" names a WhatsApp message without "shown here only". Press **Approve**, then **Yes, approve**.
4. Open the order under **Orders** and look at "Who was told". It updates by itself.
   **See:** "Sent", then "Delivered" for both people, and the message on both phones with 12. If it stays "Sent", the webhook from Meta does not reach us (DEPLOYMENT, section 7).

## 3. One call from our number: #16

*All its criteria are covered by tests. A real outgoing call was made on 29 Dec: one person, 56 seconds, the notice spoken, the recording and transcript saved. For any other, **do this only after** the telecom provider has confirmed the declaration in writing (SECURITY C11).*

**Before:** `OUTBOUND_NUMBER_DECLARED=true`, `CALLS_ENABLED=true` and the outgoing number are set. It is between 10 AM and 7 PM. The person is in **Contacts** as "Can be called", and really agreed to an AI call, the recording and its use here.

1. **Call people → New call round.** Choose **Restock calls**, **Chosen people** and this one person.
2. Read "Check and launch": 1 person, the highest cost, and the first words. If it says that no phone rings, stop: a setting is missing.
3. Press **Call 1 person**, tick that it is not advertising, and press **Call 1 person** again. Stay on the page of the round.

**Must be seen and heard:** the phone rings once. The agent says that it is an AI, that the call is recorded, and asks if now is a good time. The round goes from "Under way" to "Finished", and **Open the call**, in the menu of the person's row, shows the conversation. "Outcome unknown" is a failure to note, never a reason to launch again.

Afterwards set `OUTBOUND_NUMBER_DECLARED=false` again if no more calls are planned.

## If something fails

Do not repeat the call at once. Add a comment to the issue with the date and time, the step, what you expected, what happened, and the end of the call page's address (its ID). Leave out names, numbers and what a person said. Tick a criterion, and close its issue, only after you saw or heard it.
