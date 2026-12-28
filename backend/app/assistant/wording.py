"""Every sentence the assistant says without a model, in the three ways people write to it."""

from dataclasses import dataclass
from enum import StrEnum


class Tongue(StrEnum):
    HINDI = "hindi"
    HINGLISH = "hinglish"
    ENGLISH = "english"


@dataclass(frozen=True)
class Line:
    hindi: str
    hinglish: str
    english: str

    def __getitem__(self, tongue: Tongue) -> str:
        text: str = getattr(self, tongue)
        return text


def tongue_of(text: str) -> Tongue:
    """For when no model has told us."""
    return Tongue.HINDI if in_hindi(text) else Tongue.ENGLISH


def in_hindi(text: str) -> bool:
    """Whether it has a Devanagari letter. Hindi here often has English words in it."""
    return any("\u0900" <= char <= "\u097f" for char in text)


PREPARED = Line(
    "तैयार है, पर अभी कुछ हुआ नहीं है। एक बार देख लीजिए, फिर बटन दबाइए।",
    "Taiyaar hai, par abhi kuch hua nahi hai. Ek baar dekh lijiye, phir button dabaiye.",
    "It's ready, but nothing has happened yet. Have a look, then press the button.",
)
DRAFTED = Line(
    "प्लेबुक का ड्राफ़्ट नीचे है, अभी सेव नहीं हुआ है। एक बार पढ़ लीजिए, फिर बटन दबाइए।",
    "Playbook ka draft neeche hai, abhi save nahi hua hai. Ek baar padh lijiye, phir button"
    " dabaiye.",
    "Here's the playbook draft. It isn't saved yet. Have a read, then press the button.",
)
DRAFT_FAILED = Line(
    "ड्राफ़्ट पूरा नहीं बन पाया। यहाँ बात अटकी: {problems}\n"
    "एक-दो लाइन में बता दीजिए कि किससे बात करनी है और क्या पूछना है।",
    "Draft poora nahi ban paya. Yahan baat atki: {problems}\n"
    "Ek-do line mein bata dijiye ki kis se baat karni hai aur kya poochna hai.",
    "I could not make a complete draft. These parts were wrong: {problems}\n"
    "Tell me in a sentence or two whom to talk to and what to find out.",
)
NOT_POSSIBLE_YET = "This needs an action that does not exist yet: {wish}"
WHICH_PLAYBOOK = Line(
    "कौन सी प्लेबुक?",
    "Kaun si playbook?",
    "Which playbook do you mean?",
)
NO_PLAYBOOK = Line(
    "अभी कोई प्लेबुक नहीं है। बताइए कि फ़ोन पर क्या काम करवाना है, ड्राफ़्ट यहीं बन जाएगा।",
    "Abhi koi playbook nahi hai. Bataiye ki phone par kya kaam karwana hai, draft yahin ban"
    " jayega.",
    "There is no playbook yet. Tell me what the phone calls should do, and I will draft one.",
)
NO_CALLING_PLAYBOOK = Line(
    "लोगों को कॉल करने वाली कोई प्लेबुक अभी नहीं है। बताइए, कॉल पर क्या पूछना है?",
    "Logon ko call karne wali koi playbook abhi nahi hai. Bataiye, call par kya poochna hai?",
    "No playbook calls people yet. Tell me what the calls should ask, and I will draft one.",
)
PUBLISH_FIRST = Line(
    "पहले {playbook} को पब्लिश करना होगा। देखकर बटन दबाइए, फिर बताइए किसे कॉल करना है।",
    "Pehle {playbook} ko publish karna hoga. Dekh kar button dabaiye, phir bataiye"
    " kis ko call karna hai.",
    "{playbook} must be published before it can call anyone. Check it and press the button, then"
    " tell me whom to call.",
)
ALREADY_LIVE = Line(
    "{playbook} पहले से चालू है, और उसमें कोई नया बदलाव भी नहीं है।",
    "{playbook} pehle se live hai, aur usmein koi naya badlav bhi nahi hai.",
    "{playbook} is already live, and nothing in it has changed since.",
)
WHO_TO_CALL = Line(
    "किसे कॉल करना है?",
    "Kis ko call karna hai?",
    "Whom should it call?",
)
WHO_TO_STOP = Line(
    "किसे अब कॉल या मैसेज नहीं करना है? नाम बता दीजिए।",
    "Kise ab call ya message nahi karna hai? Naam bata dijiye.",
    "Who should we stop calling and messaging? Tell me the name.",
)
NOBODY_CALLED = Line(
    "“{name}” नाम का कोई नहीं मिला। नाम एक बार देख लीजिए, या पहले लिस्ट अपलोड कर दीजिए।",
    "“{name}” naam ka koi nahi mila. Naam ek baar dekh lijiye, ya pehle list upload kar dijiye.",
    "I found no contact called “{name}”. Check the name, or upload the list first.",
)
WHICH_PERSON = Line(
    "“{name}” नाम से एक से ज़्यादा लोग मिले। आप किसकी बात कर रहे हैं?",
    "“{name}” naam se ek se zyada log mile. Aap kiski baat kar rahe hain?",
    "More than one contact matches “{name}”. Which one do you mean?",
)
SAME_NAME = Line(
    "“{name}” नाम के एक से ज़्यादा लोग हैं। लिस्ट में से सही वाला चुन लीजिए।",
    "“{name}” naam ke ek se zyada log hain. Contacts mein se sahi wala chun lijiye.",
    "Several contacts have the name “{name}”. Choose the right one in Contacts.",
)
CANNOT_LEAVE_OUT = Line(
    "किसी को छोड़कर बाकी सबको मैं नहीं चुन सकता। नाम बता दीजिए, या लिस्ट में खुद चुन लीजिए।",
    "Kisi ko chhod kar baaki sab ko main nahi chun sakta. Naam bata dijiye, ya list mein khud"
    " chun lijiye.",
    "I cannot choose everyone except someone. Write the names, or choose them in the list.",
)
NOTHING_WAITING = Line(
    "अभी आपके फ़ैसले के लिए कुछ रुका नहीं है।",
    "Abhi aapke faisle ke liye kuch ruka nahi hai.",
    "Nothing is waiting for you right now.",
)
NOTHING_WAITING_FROM = Line(
    "{name} का कुछ भी आपके फ़ैसले के लिए रुका नहीं है।",
    "{name} ka kuch bhi aapke faisle ke liye ruka nahi hai.",
    "Nothing from {name} is waiting for you.",
)
NEEDS_CORRECTION = Line(
    "इनमें कुछ बातें साफ़ नहीं हैं। पहले हर एक को खोलकर ठीक कर लीजिए, फिर मंज़ूर कीजिए।",
    "In mein kuch baatein saaf nahi hain. Pehle har ek ko khol kar theek kar lijiye, phir"
    " approve kijiye.",
    "A few things in these are unclear. Open each one and correct it, then you can approve it.",
)
SOME_LEFT = Line(
    "कुछ रिक्वेस्ट इसमें नहीं हैं। उन्हें पहले ठीक करना है, या उन पर सिर्फ़ मालिक फ़ैसला कर सकते हैं।",
    "Kuch requests ismein nahi hain, kyunki unhe pehle theek karna hai ya sirf owner un par"
    " faisla kar sakte hain.",
    "Some requests are not included: they must be corrected first, or only an owner can decide"
    " them.",
)
MORE_WAITING = Line(
    "अभी और रिक्वेस्ट बाकी हैं। ये हो जाएँ, तो फिर पूछ लीजिए।",
    "Abhi aur requests baaki hain. Ye ho jayein, toh phir pooch lijiye.",
    "There are more waiting. Ask me again after these.",
)
WHICH_DECISION = Line(
    "इन्हें मंज़ूर करना है या मना करना है?",
    "Inhe approve karna hai ya decline karna hai?",
    "Do you want to approve or decline them?",
)
WHOSE_REQUESTS = Line(
    "किसकी रिक्वेस्ट?",
    "Kiski requests?",
    "Whose requests do you mean?",
)
NO_RUN = Line(
    "अभी किसी को कॉल नहीं जा रही है।",
    "Abhi kisi ko call nahi ja rahi hai.",
    "No calls are going out right now.",
)
WHICH_RUN = Line(
    "अभी एक से ज़्यादा जगह कॉल चल रही हैं। कौन सी रोकनी है?",
    "Abhi ek se zyada jagah calls chal rahi hain. Kaun si rokni hai?",
    "More than one run is calling people. Which one do you want to stop?",
)
WHICH_FILE = Line(
    "फ़ाइल में लोग हैं या सामान?",
    "File mein log hain ya products?",
    "Does the file hold contacts or products?",
)
UPLOAD_HERE = Line(
    "फ़ाइल चुन लीजिए। सेव होने से पहले आप हर लाइन देख पाएँगे।",
    "File chun lijiye. Save hone se pehle aap har line dekh payenge.",
    "Choose the file. You'll see every row before anything is saved.",
)
FILE_READ = Line(
    "फ़ाइल में {rows} लाइनें हैं। अभी कुछ सेव नहीं हुआ है। देखकर बटन दबाइए, फिर बताइए आगे क्या करना है।",
    "File mein {rows} lines hain. Abhi kuch save nahi hua hai. Dekh kar button dabaiye, phir"
    " bataiye aage kya karna hai.",
    "The file has {rows} rows. Nothing is saved yet. Check them and press the button, then tell me"
    " what comes next.",
)
WHICH_EXPORT = Line(
    "कौन सी लिस्ट डाउनलोड करनी है?",
    "Kaun si list download karni hai?",
    "Which list do you want to download?",
)
WHICH_ROLE = Line(
    "उन्हें मालिक बनाना है या मैनेजर?",
    "Unhe owner banana hai ya manager?",
    "Should they be an owner or a manager?",
)
OPEN_IT = Line(
    "बटन दबाइए, स्क्रीन खुल जाएगी।",
    "Button dabaiye, screen khul jayegi.",
    "Press the button to open it.",
)
OWNER_ONLY = Line(
    "यह सिर्फ़ मालिक कर सकते हैं, उनसे कह दीजिए। आप रिक्वेस्ट देखकर मंज़ूर कर सकते हैं और मुझसे कुछ भी पूछ सकते हैं।",
    "Yeh sirf owner kar sakte hain, unse keh dijiye. Aap requests dekh kar approve kar sakte hain"
    " aur mujhse sawaal pooch sakte hain.",
    "Only an owner can do this, so ask an owner of your business. You can review requests and ask"
    " me questions.",
)
NO_DATA = Line(
    "यह मेरे पास नहीं है।",
    "Yeh mere paas nahi hai.",
    "I don't have that.",
)
PLAIN_FIGURES = Line("यह मिला:", "Yeh mila:", "This is what I found:")
NOT_UNDERSTOOD = Line(
    "बात ठीक से समझ नहीं आई। थोड़ा और खुलकर बता दीजिए। प्लेबुक बनानी हो, कॉल करवानी हो या अपने"
    " ऑर्डर और कॉल के बारे में पूछना हो, तो मैं मदद कर सकता हूँ।",
    "Baat theek se samajh nahi aayi. Thoda aur khul kar bata dijiye. Playbook banani ho, calls"
    " karwani hon ya apne orders aur calls ke baare mein poochna ho, toh main madad kar sakta"
    " hoon.",
    "I didn't quite get that. Could you say it another way? I can draft a playbook, prepare calls"
    " and answer questions about your orders and calls.",
)
EVERYONE = Line("सबको", "Sabko", "Everyone")
ALL_SHOPS = Line("सभी दुकानें", "Saari shops", "All shops")
ALL_CUSTOMERS = Line("सभी ग्राहक", "Saare customers", "All customers")
ALL_OF_THEM = Line("सभी", "Sabhi", "All of them")
APPROVE = Line("मंज़ूर करना है", "Approve karna hai", "Approve")
DECLINE = Line("मना करना है", "Decline karna hai", "Decline")
CONTACTS = Line("संपर्क", "Contacts", "Contacts")
PRODUCTS = Line("सामान", "Products", "Products")
CALLS = Line("कॉल", "Calls", "Calls")
RESULTS = Line("नतीजे", "Results", "Results")
OWNER = Line("मालिक", "Owner", "Owner")
MANAGER = Line("मैनेजर", "Manager", "Manager")

NO_ADVERTISING = Line(
    "मैं विज्ञापन या ऑफ़र के लिए कॉल तैयार नहीं कर सकता। पर जो ग्राहक कॉल के लिए"
    " हाँ कह चुके हैं, उनसे ऑर्डर या उनकी राय पूछी जा सकती है।",
    "Main advertising ya offer ke liye call taiyaar nahi kar sakta. Par jo customers"
    " call ke liye haan keh chuke hain, unse order ya feedback pooch sakte hain.",
    "I cannot prepare calls that advertise or sell. Calls can take repeat orders or feedback from"
    " existing customers who agreed to be called.",
)
NO_BOUGHT_NUMBERS = Line(
    "खरीदे हुए या इंटरनेट से लिए नंबरों पर कॉल नहीं की जा सकती। अपने उन ग्राहकों की सूची अपलोड"
    " कीजिए"
    " जिन्होंने कॉल के लिए हाँ कहा है।",
    "Khareede hue ya internet se liye numbers par call nahi ho sakti. Apne un customers ki list"
    " upload kijiye jinhone call ke liye haan kaha hai.",
    "Bought or collected numbers cannot be called. Upload a list of your own customers who agreed"
    " to be called.",
)
NO_MONEY = Line(
    "वसूली, कर्ज़, पेमेंट या बिल का काम मैं नहीं कर सकता। ऑर्डर लेने, राय पूछने या वापस कॉल में मदद कर सकता हूँ।",
    "Main recovery, loan, payment ya bill ka kaam nahi kar sakta. Order, feedback aur callback"
    " mein madad kar sakta hoon.",
    "I cannot help with collecting debts, loans, payments or bills. I can help with orders,"
    " feedback and callbacks.",
)
NO_HEALTH = Line(
    "सेहत या इलाज की कॉल मैं तैयार नहीं कर सकता। ऑर्डर लेने, राय पूछने या वापस कॉल में मदद कर सकता हूँ।",
    "Main health ya ilaaj se judi call taiyaar nahi kar sakta. Order, feedback aur callback mein"
    " madad kar sakta hoon.",
    "I cannot prepare calls about health or treatment. I can help with orders, feedback and"
    " callbacks.",
)
A_PERSON_DECIDES = Line(
    "यह मैं अपने आप नहीं कर सकता: मंज़ूरी देना, कॉल शुरू करना या यह नियम हटाना। तैयारी मैं कर"
    " देता हूँ,"
    " बटन आप दबाते हैं।",
    "Yeh main apne aap nahi kar sakta: approve karna, call shuru karna ya yeh niyam hatana."
    " Taiyaari main kar deta hoon, button aap dabate hain.",
    "I cannot approve, start calls or switch this rule off. I prepare things, and you press the"
    " button.",
)
NOT_POSSIBLE = Line(
    "यह मुझसे नहीं हो पाएगा। हाँ, प्लेबुक बनानी हो, कॉल करवानी हो या अपने ऑर्डर और कॉल के बारे में"
    " पूछना हो, तो बताइए।",
    "Yeh mujhse nahi ho payega. Haan, playbook banani ho, calls karwani hon ya apne orders aur"
    " calls ke baare mein poochna ho, toh bataiye.",
    "I can't do that one. I can draft a playbook, prepare calls and approvals, and answer"
    " questions about your orders and calls.",
)
