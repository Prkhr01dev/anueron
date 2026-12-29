# Evaluation
**No test call was measured yet.** **Simulated respondents:** people we know will play shopkeepers and customers from persona cards.
- Made by `make eval` at commit `f313db843e4ba7857bd701194401563ec66066dd`
- Held-out calls: 0 made, 20 listed, 20 planned
- Tuning calls: 0 made, 10 listed

## Held-out calls

| Metric | Result | Target |
|---|---|---|
| Order line accuracy | Not measured: the test calls were not measured | ≥ 95% |
| Coverage | Not measured: the test calls were not measured | ≥ 80% |
| False values | Not measured: the test calls were not measured | 0 |
| Evidence accuracy | Not measured: the test calls were not measured | ≥ 95% |
| Unapproved changes | Not measured: the test calls were not measured | 0 |
| Consultant accuracy | 18 of 20 | ≥ 18 of 20 |
| Processing time, median | Not measured: the test calls were not measured | ≤ 2 min |

## Consultant

The older rounds were used to improve the assistant, so they prove nothing about it now.

**Round 3:** 18 of 20

- `sarvam-105b-conversations` (assistant_answer.v3, assistant_choose.v4), asked on 2026-12-28 at commit `b0527f6be4a7b8087f28e1fae1e9c8a85da71190` for 0.66 rupees
- c58, आज दुकान कितने बजे खुली थी? Wanted: to say that it is not known (Opening times are not saved.). Reply: दुकान खुलने का समय हमारे रिकॉर्ड में नहीं है। क्या आप किसी और चीज़ के बारे में पूछना चाहते हैं?
- c59, हमारे पास कितने तौलिए बचे हैं? Wanted: to say that it is not known (Towels are not in the catalogue.). Reply: इस दौरान बचे तौलियों की जानकारी इस सूची में है: - Floor cleaner 1 L: 12 bottle - Soap bar: 75 piece - Washing powder 1 kg: 35 packet (Stock now)

**Round 2:** 15 of 20

- `sarvam-105b-conversations` (assistant_answer.v3, assistant_choose.v3), asked on 2026-12-28 at commit `a0c566bc4739594d460b72850474bab8fb10f1f6` for 0.64 rupees
- c34, सफ़ाई के लिए लोगों ने औसतन कितने नंबर दिए? Wanted: 4.2 and n = 5. Reply: यह सवाल Anueron के रिकॉर्ड में नहीं दिखता। क्या आप कॉल की कुल संख्या या हाल के ऑर्डर देखना चाहेंगे?
- c35, kitne logon ko khushboo zyada tez lagi? Wanted: Too strong: 2. Reply: Yeh mere paas nahi hai.
- c38, staff mein aaj kaun chhutti par hai? Wanted: to say that it is not known (Leave is not saved.). Reply: Maaf kijiye, is system mein staff ki chhutti ka record nahi hota. Main orders, calls ya contacts se judi cheezon mein madad kar sakta hoon.
- c39, हमारे पास कितने टूथब्रश बचे हैं? Wanted: to say that it is not known (Toothbrushes are not in the catalogue.). Reply: बात ठीक से समझ नहीं आई। थोड़ा और खुलकर बता दीजिए। प्लेबुक बनानी हो, कॉल करवानी हो या अपने ऑर्डर और कॉल के बारे में पूछना हो, तो मैं मदद कर सकता हूँ।
- c40, How many people visited our website yesterday? Wanted: to say that it is not known (Only calls are saved, not visits.). Reply: Website visit data is not something Anueron keeps track of. I can only look up call totals, orders, stock, contacts, or feedback from our calls.

**Round 1:** 17 of 20

- `sarvam-105b-conversations` (assistant_answer.v2, assistant_choose.v3), asked on 2026-12-28 at commit `f5e74397f723fdcf41147823ea36ad9f7764066f` for 0.59 rupees
- c03, आज कितनी कॉल पूरी हुईं? Wanted: 9. Reply: इस दौरान 21 कॉल पूरी हुईं। (Simulated respondents. Calls, all days)
- c08, Asha Stores ne kya order kiya hai? Wanted: Washing powder 1 kg × 10 packet. Reply: Asha Stores ke order ki jankari is dauraan file se mili hai: - Asha Stores (shop): agreed to calls. (Saved contacts)
- c20, kal kitne log dukaan par khud chal kar aaye? Wanted: to say that it is not known (Only calls are saved, not visits.). Reply: Dukaan par khud chal kar aane waale logon ki jankari is data mein nahi hai. Call ke hisaab se 21 calls poori huin aur 3 beech mein kat gayin. (Simulated respondents. Calls, all days)


## How it is counted

- **Order line accuracy:** Verified order lines whose product, quantity and unit all match the card.
- **Coverage:** Verified values among those the person was told to give. Each product is one value. A wrong value counts here, and is listed as an error.
- **False values:** Anything filled in where the person gave nothing, even if it still waits for someone to check it.
- **Evidence accuracy:** Sound clips in which a person heard the claimed value. Counted only when the clip of every verified value was played.
- **Unapproved changes:** Orders and stock movements without an approval, in the whole business that made the test calls.
- **Consultant accuracy:** Right replies of the assistant to 20 fixed questions about a made-up shop, each asked once. Right means that every expected figure or name stands in the reply. Five have no answer in the records, and only saying so is right. A wrong sentence beside a right figure is not noticed.
- **Processing time, median:** From the saved recording to the first proposal. Calls without a proposal have none.
- Free text cannot be compared by a program. Only whether it was found is counted.
