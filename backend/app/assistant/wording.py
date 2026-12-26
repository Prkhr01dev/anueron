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
    is_hindi = any("\u0900" <= char <= "\u097f" for char in text)
    return Tongue.HINDI if is_hindi else Tongue.ENGLISH


PREPARED = Line(
    "यह तैयार है, पर अभी कुछ हुआ नहीं है। देखकर बटन दबाइए।",
    "Yeh taiyaar hai, par abhi kuch hua nahi hai. Dekh kar button dabaiye.",
    "This is prepared, and nothing has happened yet. Check it, then press the button.",
)
DRAFTED = Line(
    "प्लेबुक का ड्राफ़्ट नीचे है। यह अभी सेव नहीं है। देखकर बटन दबाइए।",
    "Playbook ka draft neeche hai. Yeh abhi save nahi hai. Dekh kar button dabaiye.",
    "The playbook draft is below. It is not saved yet. Check it, then press the button.",
)
DRAFT_FAILED = Line(
    "मैं पूरा ड्राफ़्ट नहीं बना पाया। इनमें कमी रही: {problems}\n"
    "एक-दो वाक्यों में लिखिए कि किससे बात करनी है और क्या पूछना है।",
    "Main poora draft nahi bana paya. In mein kami rahi: {problems}\n"
    "Ek-do lines mein likhiye ki kis se baat karni hai aur kya poochna hai.",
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
    "अभी कोई प्लेबुक नहीं है। लिखिए कि आपको फ़ोन पर क्या काम करवाना है, मैं ड्राफ़्ट बनाऊँगा।",
    "Abhi koi playbook nahi hai. Likhiye ki phone par kya kaam karwana hai, main draft banaunga.",
    "There is no playbook yet. Tell me what the phone calls should do, and I will draft one.",
)
NO_CALLING_PLAYBOOK = Line(
    "अभी ऐसी कोई प्लेबुक नहीं है जो लोगों को कॉल करे। लिखिए कि कॉल पर क्या पूछना है।",
    "Abhi aisi koi playbook nahi hai jo logon ko call kare. Likhiye ki call par kya poochna hai.",
    "No playbook calls people yet. Tell me what the calls should ask, and I will draft one.",
)
PUBLISH_FIRST = Line(
    "कॉल से पहले {playbook} को पब्लिश करना होगा। देखकर बटन दबाइए, फिर बताइए किसे कॉल करना है।",
    "Call se pehle {playbook} ko publish karna hoga. Dekh kar button dabaiye, phir bataiye"
    " kis ko call karna hai.",
    "{playbook} must be published before it can call anyone. Check it and press the button, then"
    " tell me whom to call.",
)
ALREADY_LIVE = Line(
    "{playbook} पहले से चालू है। पब्लिश करने के लिए कोई नया बदलाव नहीं है।",
    "{playbook} pehle se live hai. Publish karne ke liye koi naya badlav nahi hai.",
    "{playbook} is already live. There is no new change to publish.",
)
WHO_TO_CALL = Line(
    "किसे कॉल करना है?",
    "Kis ko call karna hai?",
    "Whom should it call?",
)
WHO_TO_STOP = Line(
    "किससे संपर्क बंद करना है? नाम लिखिए।",
    "Kis se contact band karna hai? Naam likhiye.",
    "Whom should we stop contacting? Write the name.",
)
NOBODY_CALLED = Line(
    "मुझे “{name}” नाम का कोई संपर्क नहीं मिला। नाम जाँचिए या पहले सूची अपलोड कीजिए।",
    "Mujhe “{name}” naam ka koi contact nahi mila. Naam check kijiye ya pehle list upload kijiye.",
    "I found no contact called “{name}”. Check the name, or upload the list first.",
)
WHICH_PERSON = Line(
    "“{name}” से एक से ज़्यादा संपर्क मिले। आपका मतलब किससे है?",
    "“{name}” se ek se zyada contact mile. Aapka matlab kis se hai?",
    "More than one contact matches “{name}”. Which one do you mean?",
)
SAME_NAME = Line(
    "“{name}” नाम के एक से ज़्यादा संपर्क हैं। संपर्क सूची में सही व्यक्ति चुनिए।",
    "“{name}” naam ke ek se zyada contact hain. Contacts mein sahi vyakti chuniye.",
    "Several contacts have the name “{name}”. Choose the right one in Contacts.",
)
CANNOT_LEAVE_OUT = Line(
    "मैं किसी को छोड़कर बाकी सबको नहीं चुन सकता। नाम लिखिए, या सूची में खुद चुनिए।",
    "Main kisi ko chhod kar baaki sab ko nahi chun sakta. Naam likhiye, ya list mein khud chuniye.",
    "I cannot choose everyone except someone. Write the names, or choose them in the list.",
)
NOTHING_WAITING = Line(
    "अभी मंज़ूरी के लिए कुछ बाकी नहीं है।",
    "Abhi approval ke liye kuch baaki nahi hai.",
    "Nothing is waiting for a decision.",
)
NOTHING_WAITING_FROM = Line(
    "{name} का कुछ भी मंज़ूरी के लिए बाकी नहीं है।",
    "{name} ka kuch bhi approval ke liye baaki nahi hai.",
    "Nothing from {name} is waiting for a decision.",
)
NEEDS_CORRECTION = Line(
    "इनमें कुछ जानकारी साफ़ नहीं है। मंज़ूरी से पहले हर एक को खोलकर ठीक कीजिए।",
    "In mein kuch jaankari saaf nahi hai. Approve se pehle har ek ko khol kar theek kijiye.",
    "Some values in these are unclear. Open and correct each one before it can be approved.",
)
SOME_LEFT = Line(
    "कुछ अनुरोध इसमें नहीं हैं, क्योंकि उन्हें पहले ठीक करना है या केवल मालिक उन पर फ़ैसला कर सकते हैं।",
    "Kuch requests ismein nahi hain, kyunki unhe pehle theek karna hai ya sirf owner un par"
    " faisla kar sakte hain.",
    "Some requests are not included: they must be corrected first, or only an owner can decide"
    " them.",
)
MORE_WAITING = Line(
    "इससे ज़्यादा अनुरोध बाकी हैं। इनके बाद फिर पूछिए।",
    "Is se zyada requests baaki hain. Inke baad phir poochiye.",
    "More requests are waiting. Ask again after these.",
)
WHICH_DECISION = Line(
    "इन्हें मंज़ूर करना है या मना करना है?",
    "Inhe approve karna hai ya decline karna hai?",
    "Do you want to approve or decline them?",
)
WHOSE_REQUESTS = Line(
    "किसके अनुरोध?",
    "Kis ke requests?",
    "Whose requests do you mean?",
)
NO_RUN = Line(
    "अभी कोई कॉल अभियान नहीं चल रहा है।",
    "Abhi koi calling run nahi chal raha hai.",
    "No run is calling people now.",
)
WHICH_RUN = Line(
    "एक से ज़्यादा कॉल अभियान चल रहे हैं। कौन सा रोकना है?",
    "Ek se zyada calling run chal rahe hain. Kaun sa rokna hai?",
    "More than one run is calling people. Which one do you want to stop?",
)
WHICH_FILE = Line(
    "फ़ाइल में लोग हैं या सामान?",
    "File mein log hain ya products?",
    "Does the file hold contacts or products?",
)
UPLOAD_HERE = Line(
    "फ़ाइल चुनिए। मैं उसे पढ़ूँगा, और सेव होने से पहले आप हर लाइन देख सकेंगे।",
    "File chuniye. Main use padhunga, aur save hone se pehle aap har line dekh sakenge.",
    "Choose the file. I will read it, and you will see every row before anything is saved.",
)
FILE_READ = Line(
    "फ़ाइल में {rows} लाइनें हैं। अभी कुछ सेव नहीं हुआ है। देखकर बटन दबाइए, फिर बताइए आगे क्या करना है।",
    "File mein {rows} lines hain. Abhi kuch save nahi hua hai. Dekh kar button dabaiye, phir"
    " bataiye aage kya karna hai.",
    "The file has {rows} rows. Nothing is saved yet. Check them and press the button, then tell me"
    " what comes next.",
)
WHICH_EXPORT = Line(
    "कौन सी सूची डाउनलोड करनी है?",
    "Kaun si list download karni hai?",
    "Which list do you want to download?",
)
WHICH_ROLE = Line(
    "उस व्यक्ति को मालिक बनाना है या मैनेजर?",
    "Us vyakti ko owner banana hai ya manager?",
    "Should that person be an owner or a manager?",
)
OPEN_IT = Line(
    "बटन दबाइए, स्क्रीन खुल जाएगी।",
    "Button dabaiye, screen khul jayegi.",
    "Press the button to open it.",
)
OWNER_ONLY = Line(
    "यह केवल मालिक कर सकते हैं। अपने बिज़नेस के मालिक से कहिए। आप अनुरोध देखकर मंज़ूर कर सकते हैं"
    " और मुझसे सवाल पूछ सकते हैं।",
    "Yeh sirf owner kar sakte hain. Apne business ke owner se kahiye. Aap requests dekh kar"
    " approve kar sakte hain aur mujhse sawaal pooch sakte hain.",
    "Only an owner can do this, so ask an owner of your business. You can review requests and ask"
    " me questions.",
)
NO_DATA = Line(
    "यह जानकारी मेरे पास नहीं है।",
    "Yeh jaankari mere paas nahi hai.",
    "I don't have that.",
)
PLAIN_FIGURES = Line("यह जानकारी मिली:", "Yeh jaankari mili:", "This is what I found:")
NOT_UNDERSTOOD = Line(
    "मैं ठीक से समझ नहीं पाया। थोड़ा और साफ़ लिखिए। मैं प्लेबुक का ड्राफ़्ट बना सकता हूँ, कॉल की तैयारी"
    " कर सकता हूँ और आपके रिकॉर्ड से जवाब दे सकता हूँ।",
    "Main theek se samajh nahi paya. Thoda aur saaf likhiye. Main playbook ka draft bana sakta"
    " hoon, calls ki taiyaari kar sakta hoon aur aapke records se jawab de sakta hoon.",
    "I did not understand that well. Please say it another way. I can draft a playbook, prepare"
    " calls and answer from your records.",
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
    "मैं विज्ञापन या ऑफ़र के लिए कॉल तैयार नहीं कर सकता। अपने मौजूदा ग्राहकों से, जिनकी सहमति है, ऑर्डर"
    " या राय के लिए कॉल की जा सकती है।",
    "Main advertising ya offer ke liye call taiyaar nahi kar sakta. Apne maujooda customers se,"
    " jinki consent hai, order ya feedback ke liye call ho sakti hai.",
    "I cannot prepare calls that advertise or sell. Calls can take repeat orders or feedback from"
    " existing customers who agreed to be called.",
)
NO_BOUGHT_NUMBERS = Line(
    "खरीदे हुए या इंटरनेट से लिए नंबरों पर कॉल नहीं की जा सकती। अपने उन ग्राहकों की सूची अपलोड कीजिए"
    " जिन्होंने कॉल के लिए हाँ कहा है।",
    "Khareede hue ya internet se liye numbers par call nahi ho sakti. Apne un customers ki list"
    " upload kijiye jinhone call ke liye haan kaha hai.",
    "Bought or collected numbers cannot be called. Upload a list of your own customers who agreed"
    " to be called.",
)
NO_MONEY = Line(
    "मैं वसूली, कर्ज़, भुगतान या बिल का काम नहीं कर सकता। ऑर्डर, राय और वापस कॉल के अनुरोध में मदद कर सकता हूँ।",
    "Main recovery, loan, payment ya bill ka kaam nahi kar sakta. Order, feedback aur callback"
    " mein madad kar sakta hoon.",
    "I cannot help with collecting debts, loans, payments or bills. I can help with orders,"
    " feedback and callbacks.",
)
NO_HEALTH = Line(
    "मैं सेहत या इलाज से जुड़ी कॉल तैयार नहीं कर सकता। ऑर्डर, राय और वापस कॉल के अनुरोध में मदद कर सकता हूँ।",
    "Main health ya ilaaj se judi call taiyaar nahi kar sakta. Order, feedback aur callback mein"
    " madad kar sakta hoon.",
    "I cannot prepare calls about health or treatment. I can help with orders, feedback and"
    " callbacks.",
)
A_PERSON_DECIDES = Line(
    "मैं खुद मंज़ूरी नहीं दे सकता, कॉल शुरू नहीं कर सकता और यह नियम नहीं हटा सकता। मैं तैयारी करता हूँ,"
    " बटन आप दबाते हैं।",
    "Main khud approve nahi kar sakta, call shuru nahi kar sakta aur yeh niyam nahi hata sakta."
    " Main taiyaari karta hoon, button aap dabate hain.",
    "I cannot approve, start calls or switch this rule off. I prepare things, and you press the"
    " button.",
)
NOT_POSSIBLE = Line(
    "यह मैं नहीं कर सकता। मैं प्लेबुक का ड्राफ़्ट बना सकता हूँ, कॉल और मंज़ूरी की तैयारी कर सकता हूँ और"
    " आपके रिकॉर्ड से जवाब दे सकता हूँ।",
    "Yeh main nahi kar sakta. Main playbook ka draft bana sakta hoon, calls aur approvals ki"
    " taiyaari kar sakta hoon aur aapke records se jawab de sakta hoon.",
    "I cannot do that. I can draft a playbook, prepare calls and approvals, and answer from your"
    " records.",
)
