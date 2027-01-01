"""Intent -> structured component builder for the AI Learning Assistant.

Components are built only from the genuine approved corpus (sample papers
labelled, never presented as authentic PYQs). When the corpus cannot
support a chart/table/prediction, the reply says so instead of inventing
numbers. Free-form explanation stays as markdown text — cards and charts
are never forced.

Phase 2: component labels, honesty warnings and quick replies localize to
Hindi / Hinglish / Telugu (evidence text — question and paper titles — is
never translated or altered), plus three data-driven components:
``pdf_preview`` (existing approved papers, by id), ``math_graph``
(year-wise question counts from the corpus) and ``flowchart`` (revision
plan steps). All stay inside the closed validated registry.
"""
from __future__ import annotations

import re
from collections import Counter

from app.ai.analytics.repetition import load_corpus, repeat_groups, topic_coverage
from app.ai.schemas.structured import (
    ChartComponent,
    ChecklistComponent,
    ChecklistItem,
    FlashcardsComponent,
    Flashcard,
    FlowchartComponent,
    FlowchartEdge,
    FlowchartNode,
    MathGraphComponent,
    MathGraphPoint,
    MathGraphSeries,
    PdfPreviewComponent,
    PredictedPaperComponent,
    PredictedSection,
    ProgressComponent,
    QuestionCard,
    QuestionListComponent,
    QuickRepliesComponent,
    SourceCitation,
    StructuredReply,
    StudyPlanComponent,
    StudyPlanDay,
    TableComponent,
    TextComponent,
    WarningComponent,
)

INTENT_PATTERNS = [
    ("greeting", re.compile(r"^\s*(hi|hello|hey|namaste|assalam|good (morning|evening|afternoon))\b", re.I)),
    ("repeated", re.compile(r"\b(repeated|repeats|most (asked|important)|important questions|frequency)\b|बार.बार|మళ్లీ వచ్చిన", re.I)),
    ("weightage", re.compile(r"\b(weightage|marks distribution|topic.*marks|unit.*weight)\b|वेटेज|వెయిటేజ్", re.I)),
    ("graph", re.compile(r"\b(graph|plot|trend|year[- ]?wise|per year|over the years)\b", re.I)),
    ("paper", re.compile(r"\b(pdf|preview|show|find|open|download)\b.*\b(paper|papers|pyq|pyqs)\b|\b(paper|pyq)\b.*\b(pdf|preview|download)\b", re.I)),
    ("compare", re.compile(r"\b(compare|difference between|vs\.?|versus)\b", re.I)),
    ("predict", re.compile(r"\b(predict|predicted|prediction|model paper|expected questions|guess paper)\b|मॉडल पेपर|अनुमानित पेपर|ఊహించిన పేపర్", re.I)),
    ("plan", re.compile(r"\b(\d+\s*-?\s*day|study plan|revision plan|plan my exam|timetable|flowchart|flow chart|roadmap)\b|\d+\s*दिन|రివిజన్ ప్లాన్|रिवीजन योजना", re.I)),
    ("revise", re.compile(r"\b(revise|revision|flashcards?|checklist|last minute)\b", re.I)),
    ("progress", re.compile(r"\b(my (progress|preparation)|how (am i|prepared)|weak topics)\b", re.I)),
    ("code", re.compile(r"\b(code|program|python|java|c\+\+|sql query|algorithm)\b", re.I)),
    ("definition", re.compile(r"^\s*(what is|define|meaning of|explain)\b", re.I)),
]

LANGUAGES = ("en", "hi", "hinglish", "te")
_HINGLISH = re.compile(
    r"\b(kya|kaise|kyun|kyu|hai|hain|nahi|nahin|batao|samjhao|samjha|chahiye|"
    r"mujhe|mera|meri|padhai|pariksha|mein|karo|karna|hoga|wala|wali|"
    r"kitna|kitne|kab|kaun|aur|bhi|toh|matlab)\b", re.I)


def detect_language(text: str, requested: str = "en") -> str:
    """Explicit selector wins; otherwise script/keyword detection.

    Devanagari -> Hindi, Telugu script -> Telugu, Roman Hindi keywords ->
    Hinglish. Anything else stays English. Evidence titles are unaffected.
    """
    req = (requested or "en").strip().lower()
    if req in ("hi", "hinglish", "te"):
        return req
    if req not in ("en", "auto", ""):
        return "en"
    sample = text or ""
    if re.search(r"[\u0C00-\u0C7F]", sample):
        return "te"
    if re.search(r"[\u0900-\u097F]", sample):
        return "hi"
    if req == "auto" and _HINGLISH.search(sample):
        return "hinglish"
    return "en"


# Localized component chrome only. {scope}/{n} etc. are filled by callers.
# Question text, paper titles and subject names (evidence) stay as stored.
STRINGS = {
    "en": {
        "greeting": "Hi! Ask me about a subject, repeated questions, or a revision plan.",
        "sample_warning": "Some evidence below comes from **sample papers** (kept for trying the site), not real Osmania University papers. It is labelled wherever it appears.",
        "no_corpus": "No approved papers with extracted questions are available for {scope} yet, so I cannot show evidence-based tables or charts. Share a paper via Contribute, or ask a general doubt.",
        "repeated_title": "Repeated questions — {scope}",
        "columns": ["Question", "Papers", "Years", "Source"],
        "sample": "Sample", "genuine": "Genuine",
        "repeated_note": "Exact/near repeats counted from approved papers only. Sample-derived rows are labelled.",
        "evidence": "Evidence",
        "repeated_fallback": "{n} repeated question groups found for {scope}.",
        "no_repeat": "No question is confirmed in two or more papers for {scope} yet.",
        "weightage_title": "Questions by topic — {scope}",
        "questions_unit": "questions",
        "weightage_note": "Counted from {papers} approved paper(s), {n} extracted questions.",
        "topic_counts": "Topic counts", "topic": "Topic", "questions": "Questions",
        "no_weightage": "Topic labels are not available for this selection yet, so no weightage chart can be shown honestly.",
        "weightage_fallback": "Topic weightage from {n} extracted questions.",
        "graph_title": "Questions per year — {scope}",
        "graph_note": "Extracted questions counted by paper year from approved papers only. Sample-paper questions are included only where labelled in the warning above.",
        "graph_fallback": "Year-wise counts from {n} extracted questions.",
        "no_graph": "Year information is not available for this selection yet, so no graph can be shown honestly.",
        "year": "Year",
        "predicted_title": "Predicted practice paper — {scope}",
        "predicted_label": "AI practice prediction — not a real Osmania University paper and not a guarantee.",
        "predicted_section": "Most-supported questions",
        "predicted_rationale": "Ranked by repetition across the approved papers available; no marking scheme is invented where the source papers do not state one.",
        "based_on": "{papers} approved paper(s), {n} extracted questions",
        "based_on_sample": " (includes labelled sample papers)",
        "predicted_fallback": "AI practice prediction based on available papers — not a real paper or a guarantee.",
        "plan_title": "{days}-day revision plan — {scope}",
        "day": "Day {n}",
        "plan_tasks": ["Revise {topic} notes", "Answer past questions on this topic", "Mark weak points for the final day"],
        "plan_note": "Topics ordered by how often they appear in the available papers.",
        "plan_fallback": "{days}-day plan covering {n} topics from available papers.",
        "flow_title": "Revision flow — {scope}",
        "flow_start": "Start", "flow_end": "Final revision",
        "checklist_title": "Revision checklist — {scope}",
        "flashcards_title": "Question flashcards (from papers)",
        "flashcard_back": "See the source paper for the full question and any teacher answer.",
        "checklist_fallback": "Revision checklist with {n} topics.",
        "progress_title": "What the library can tell us",
        "progress_rows": ["Approved papers in scope", "Extracted questions", "Subjects with papers"],
        "progress_note": "Personal progress is only shown from your real activity; nothing here is estimated.",
        "progress_fallback": "{papers} papers and {n} questions in scope.",
        "papers_found": "{n} paper(s) found for {scope}. Preview opens the existing PDF; sample papers keep their Sample tag.",
        "no_papers": "No approved papers found for {scope} yet.",
        "quick": ["Show repeated questions", "Topic weightage", "7-day revision plan", "Predicted paper"],
    },
    "hi": {
        "greeting": "नमस्ते! किसी विषय, बार-बार आने वाले प्रश्नों या रिवीजन योजना के बारे में पूछें।",
        "sample_warning": "नीचे का कुछ प्रमाण **सैंपल पेपरों** से है (साइट आज़माने के लिए रखे गए हैं), असली Osmania University पेपरों से नहीं। जहाँ भी यह आता है, वहाँ लेबल लगा है।",
        "no_corpus": "{scope} के लिए निकाले गए प्रश्नों वाले स्वीकृत पेपर अभी उपलब्ध नहीं हैं, इसलिए प्रमाण-आधारित तालिका या चार्ट नहीं दिखा सकता। Contribute से पेपर साझा करें, या सामान्य प्रश्न पूछें।",
        "repeated_title": "बार-बार आने वाले प्रश्न — {scope}",
        "columns": ["प्रश्न", "पेपर", "वर्ष", "स्रोत"],
        "sample": "सैंपल", "genuine": "असली",
        "repeated_note": "केवल स्वीकृत पेपरों से गिने गए सटीक/मिलते-जुलते दोहराव। सैंपल से आए पंक्तियों पर लेबल है।",
        "evidence": "प्रमाण",
        "repeated_fallback": "{scope} के लिए {n} दोहराए गए प्रश्न समूह मिले।",
        "no_repeat": "{scope} के लिए अभी कोई प्रश्न दो या अधिक पेपरों में पुष्ट नहीं है।",
        "weightage_title": "विषय अनुसार प्रश्न — {scope}",
        "questions_unit": "प्रश्न",
        "weightage_note": "{papers} स्वीकृत पेपरों, {n} निकाले गए प्रश्नों से गिना गया।",
        "topic_counts": "विषय गिनती", "topic": "विषय", "questions": "प्रश्न",
        "no_weightage": "इस चयन के लिए विषय लेबल अभी उपलब्ध नहीं हैं, इसलिए वेटेज चार्ट ईमानदारी से नहीं दिखाया जा सकता।",
        "weightage_fallback": "{n} निकाले गए प्रश्नों से विषय वेटेज।",
        "graph_title": "वर्ष अनुसार प्रश्न — {scope}",
        "graph_note": "केवल स्वीकृत पेपरों से, पेपर वर्ष के अनुसार निकाले गए प्रश्नों की गिनती। सैंपल पेपरों के प्रश्न केवल ऊपर की चेतावनी के साथ शामिल हैं।",
        "graph_fallback": "{n} निकाले गए प्रश्नों से वर्ष अनुसार गिनती।",
        "no_graph": "इस चयन के लिए वर्ष की जानकारी अभी उपलब्ध नहीं है, इसलिए ग्राफ़ ईमानदारी से नहीं दिखाया जा सकता।",
        "year": "वर्ष",
        "predicted_title": "अनुमानित अभ्यास पेपर — {scope}",
        "predicted_label": "AI अभ्यास अनुमान — यह असली Osmania University पेपर नहीं है और कोई गारंटी नहीं है।",
        "predicted_section": "सबसे अधिक समर्थित प्रश्न",
        "predicted_rationale": "उपलब्ध स्वीकृत पेपरों में दोहराव के आधार पर क्रम; जहाँ स्रोत पेपर अंक योजना नहीं बताते, वहाँ कोई योजना नहीं बनाई गई है।",
        "based_on": "{papers} स्वीकृत पेपर, {n} निकाले गए प्रश्न",
        "based_on_sample": " (लेबल वाले सैंपल पेपर शामिल)",
        "predicted_fallback": "उपलब्ध पेपरों पर आधारित AI अभ्यास अनुमान — असली पेपर या गारंटी नहीं।",
        "plan_title": "{days} दिन की रिवीजन योजना — {scope}",
        "day": "दिन {n}",
        "plan_tasks": ["{topic} के नोट्स दोहराएँ", "इस विषय के पुराने प्रश्न हल करें", "अंतिम दिन के लिए कमज़ोर बिंदु चिह्नित करें"],
        "plan_note": "विषय उपलब्ध पेपरों में उनकी आवृत्ति के क्रम में हैं।",
        "plan_fallback": "{days} दिन की योजना, उपलब्ध पेपरों से {n} विषय।",
        "flow_title": "रिवीजन क्रम — {scope}",
        "flow_start": "शुरू", "flow_end": "अंतिम रिवीजन",
        "checklist_title": "रिवीजन चेकलिस्ट — {scope}",
        "flashcards_title": "प्रश्न फ़्लैशकार्ड (पेपरों से)",
        "flashcard_back": "पूरे प्रश्न और शिक्षक के उत्तर के लिए स्रोत पेपर देखें।",
        "checklist_fallback": "{n} विषयों की रिवीजन चेकलिस्ट।",
        "progress_title": "लाइब्रेरी क्या बता सकती है",
        "progress_rows": ["चयन में स्वीकृत पेपर", "निकाले गए प्रश्न", "पेपर वाले विषय"],
        "progress_note": "व्यक्तिगत प्रगति केवल आपकी असली गतिविधि से दिखाई जाती है; यहाँ कुछ भी अनुमानित नहीं है।",
        "progress_fallback": "चयन में {papers} पेपर और {n} प्रश्न।",
        "papers_found": "{scope} के लिए {n} पेपर मिले। Preview मौजूदा PDF खोलता है; सैंपल पेपरों पर Sample टैग रहता है।",
        "no_papers": "{scope} के लिए अभी कोई स्वीकृत पेपर नहीं मिला।",
        "quick": ["बार-बार आने वाले प्रश्न दिखाएँ", "विषय वेटेज", "7 दिन की रिवीजन योजना", "अनुमानित पेपर"],
    },
    "hinglish": {
        "greeting": "Hi! Kisi subject, repeated questions ya revision plan ke baare mein poochho.",
        "sample_warning": "Neeche ka kuch evidence **sample papers** se hai (site try karne ke liye rakhe hain), real Osmania University papers se nahi. Jahan bhi aata hai, wahan label laga hai.",
        "no_corpus": "{scope} ke liye extracted questions wale approved papers abhi available nahi hain, isliye evidence-based table ya chart nahi dikha sakta. Contribute se paper share karo, ya general doubt poochho.",
        "repeated_title": "Repeated questions — {scope}",
        "columns": ["Question", "Papers", "Years", "Source"],
        "sample": "Sample", "genuine": "Genuine",
        "repeated_note": "Sirf approved papers se gine gaye exact/near repeats. Sample se aayi rows par label hai.",
        "evidence": "Evidence",
        "repeated_fallback": "{scope} ke liye {n} repeated question groups mile.",
        "no_repeat": "{scope} ke liye abhi koi question do ya zyada papers mein confirm nahi hai.",
        "weightage_title": "Topic ke hisaab se questions — {scope}",
        "questions_unit": "questions",
        "weightage_note": "{papers} approved paper(s), {n} extracted questions se gina gaya.",
        "topic_counts": "Topic counts", "topic": "Topic", "questions": "Questions",
        "no_weightage": "Is selection ke liye topic labels abhi available nahi hain, isliye weightage chart honestly nahi dikhaya ja sakta.",
        "weightage_fallback": "{n} extracted questions se topic weightage.",
        "graph_title": "Saal ke hisaab se questions — {scope}",
        "graph_note": "Sirf approved papers se, paper year ke hisaab se extracted questions ki ginti. Sample-paper questions sirf upar wali warning ke saath shaamil hain.",
        "graph_fallback": "{n} extracted questions se year-wise ginti.",
        "no_graph": "Is selection ke liye year ki jaankari abhi available nahi hai, isliye graph honestly nahi dikhaya ja sakta.",
        "year": "Year",
        "predicted_title": "Predicted practice paper — {scope}",
        "predicted_label": "AI practice prediction — yeh real Osmania University paper nahi hai aur koi guarantee nahi hai.",
        "predicted_section": "Sabse zyada supported questions",
        "predicted_rationale": "Available approved papers mein repetition ke hisaab se ranking; jahan source papers marking scheme nahi batate, wahan koi scheme invent nahi ki gayi hai.",
        "based_on": "{papers} approved paper(s), {n} extracted questions",
        "based_on_sample": " (label wale sample papers shaamil)",
        "predicted_fallback": "Available papers par based AI practice prediction — real paper ya guarantee nahi.",
        "plan_title": "{days}-day revision plan — {scope}",
        "day": "Day {n}",
        "plan_tasks": ["{topic} notes revise karo", "Is topic ke past questions solve karo", "Final day ke liye weak points mark karo"],
        "plan_note": "Topics available papers mein frequency ke order mein hain.",
        "plan_fallback": "{days}-day plan, available papers se {n} topics.",
        "flow_title": "Revision flow — {scope}",
        "flow_start": "Start", "flow_end": "Final revision",
        "checklist_title": "Revision checklist — {scope}",
        "flashcards_title": "Question flashcards (papers se)",
        "flashcard_back": "Poore question aur teacher answer ke liye source paper dekho.",
        "checklist_fallback": "{n} topics ki revision checklist.",
        "progress_title": "Library kya bata sakti hai",
        "progress_rows": ["Selection mein approved papers", "Extracted questions", "Papers wale subjects"],
        "progress_note": "Personal progress sirf tumhari real activity se dikhayi jaati hai; yahan kuch bhi estimate nahi hai.",
        "progress_fallback": "Selection mein {papers} papers aur {n} questions.",
        "papers_found": "{scope} ke liye {n} paper(s) mile. Preview existing PDF kholta hai; sample papers par Sample tag rehta hai.",
        "no_papers": "{scope} ke liye abhi koi approved paper nahi mila.",
        "quick": ["Repeated questions dikhao", "Topic weightage", "7-day revision plan", "Predicted paper"],
    },
    "te": {
        "greeting": "నమస్కారం! ఒక సబ్జెక్ట్, మళ్లీ వచ్చిన ప్రశ్నలు లేదా రివిజన్ ప్లాన్ గురించి అడగండి.",
        "sample_warning": "కింద ఉన్న కొంత ఆధారం **సాంపిల్ పేపర్ల** నుండి వచ్చింది (సైట్ ప్రయత్నించడానికి ఉంచినవి), నిజమైన Osmania University పేపర్ల నుండి కాదు. ఎక్కడ కనిపించినా లేబుల్ ఉంటుంది.",
        "no_corpus": "{scope} కోసం తీసిన ప్రశ్నలు ఉన్న ఆమోదించిన పేపర్లు ఇంకా అందుబాటులో లేవు, కాబట్టి ఆధారిత పట్టికలు లేదా చార్ట్‌లు చూపించలేను. Contribute ద్వారా పేపర్ పంచుకోండి, లేదా సాధారణ సందేహం అడగండి.",
        "repeated_title": "మళ్లీ వచ్చిన ప్రశ్నలు — {scope}",
        "columns": ["ప్రశ్న", "పేపర్లు", "సంవత్సరాలు", "మూలం"],
        "sample": "సాంపిల్", "genuine": "నిజమైనది",
        "repeated_note": "ఆమోదించిన పేపర్ల నుండి మాత్రమే లెక్కించిన ఖచ్చితమైన/దగ్గరి పునరావృత్తులు. సాంపిల్ నుండి వచ్చిన వరుసలకు లేబుల్ ఉంది.",
        "evidence": "ఆధారం",
        "repeated_fallback": "{scope} కోసం {n} పునరావృత్త ప్రశ్న సమూహాలు కనిపించాయి.",
        "no_repeat": "{scope} కోసం ఇంకా ఏ ప్రశ్నా రెండు లేదా అంతకంటే ఎక్కువ పేపర్లలో నిర్ధారించబడలేదు.",
        "weightage_title": "అంశం వారీగా ప్రశ్నలు — {scope}",
        "questions_unit": "ప్రశ్నలు",
        "weightage_note": "{papers} ఆమోదించిన పేపర్లు, {n} తీసిన ప్రశ్నల నుండి లెక్కించబడింది.",
        "topic_counts": "అంశాల లెక్క", "topic": "అంశం", "questions": "ప్రశ్నలు",
        "no_weightage": "ఈ ఎంపిక కోసం అంశ లేబుళ్లు ఇంకా అందుబాటులో లేవు, కాబట్టి వెయిటేజ్ చార్ట్ నిజాయితీగా చూపించలేము.",
        "weightage_fallback": "{n} తీసిన ప్రశ్నల నుండి అంశ వెయిటేజ్.",
        "graph_title": "సంవత్సరం వారీగా ప్రశ్నలు — {scope}",
        "graph_note": "ఆమోదించిన పేపర్ల నుండి మాత్రమే, పేపర్ సంవత్సరం వారీగా తీసిన ప్రశ్నల లెక్క. సాంపిల్ పేపర్ ప్రశ్నలు పైన హెచ్చరికతో మాత్రమే చేర్చబడ్డాయి.",
        "graph_fallback": "{n} తీసిన ప్రశ్నల నుండి సంవత్సరం వారీ లెక్క.",
        "no_graph": "ఈ ఎంపిక కోసం సంవత్సర సమాచారం ఇంకా అందుబాటులో లేదు, కాబట్టి గ్రాఫ్ నిజాయితీగా చూపించలేము.",
        "year": "సంవత్సరం",
        "predicted_title": "ఊహించిన ప్రాక్టీస్ పేపర్ — {scope}",
        "predicted_label": "AI ప్రాక్టీస్ ఊహ — ఇది నిజమైన Osmania University పేపర్ కాదు మరియు గ్యారెంటీ కాదు.",
        "predicted_section": "అత్యంత మద్దతు ఉన్న ప్రశ్నలు",
        "predicted_rationale": "అందుబాటులో ఉన్న ఆమోదించిన పేపర్లలో పునరావృత్తి ఆధారంగా ర్యాంకింగ్; మూల పేపర్లు మార్కుల విధానం చెప్పని చోట ఏదీ కల్పించలేదు.",
        "based_on": "{papers} ఆమోదించిన పేపర్లు, {n} తీసిన ప్రశ్నలు",
        "based_on_sample": " (లేబుల్ ఉన్న సాంపిల్ పేపర్లు చేర్చబడ్డాయి)",
        "predicted_fallback": "అందుబాటులో ఉన్న పేపర్ల ఆధారంగా AI ప్రాక్టీస్ ఊహ — నిజమైన పేపర్ లేదా గ్యారెంటీ కాదు.",
        "plan_title": "{days} రోజుల రివిజన్ ప్లాన్ — {scope}",
        "day": "రోజు {n}",
        "plan_tasks": ["{topic} నోట్స్ రివైజ్ చేయండి", "ఈ అంశంపై పాత ప్రశ్నలకు సమాధానం ఇవ్వండి", "చివరి రోజు కోసం బలహీన అంశాలు గుర్తించండి"],
        "plan_note": "అంశాలు అందుబాటులో ఉన్న పేపర్లలో ఎంత తరచుగా వస్తాయో ఆ క్రమంలో ఉన్నాయి.",
        "plan_fallback": "{days} రోజుల ప్లాన్, అందుబాటులో ఉన్న పేపర్ల నుండి {n} అంశాలు.",
        "flow_title": "రివిజన్ క్రమం — {scope}",
        "flow_start": "ప్రారంభం", "flow_end": "చివరి రివిజన్",
        "checklist_title": "రివిజన్ చెక్‌లిస్ట్ — {scope}",
        "flashcards_title": "ప్రశ్న ఫ్లాష్‌కార్డ్‌లు (పేపర్ల నుండి)",
        "flashcard_back": "పూర్తి ప్రశ్న మరియు ఉపాధ్యాయ సమాధానం కోసం మూల పేపర్ చూడండి.",
        "checklist_fallback": "{n} అంశాల రివిజన్ చెక్‌లిస్ట్.",
        "progress_title": "లైబ్రరీ ఏమి చెప్పగలదు",
        "progress_rows": ["ఎంపికలో ఆమోదించిన పేపర్లు", "తీసిన ప్రశ్నలు", "పేపర్లు ఉన్న సబ్జెక్ట్‌లు"],
        "progress_note": "వ్యక్తిగత పురోగతి మీ నిజమైన కార్యాచరణ నుండి మాత్రమే చూపబడుతుంది; ఇక్కడ ఏదీ అంచనా కాదు.",
        "progress_fallback": "ఎంపికలో {papers} పేపర్లు మరియు {n} ప్రశ్నలు.",
        "papers_found": "{scope} కోసం {n} పేపర్లు కనిపించాయి. Preview ఉన్న PDFని తెరుస్తుంది; సాంపిల్ పేపర్లపై Sample ట్యాగ్ ఉంటుంది.",
        "no_papers": "{scope} కోసం ఇంకా ఆమోదించిన పేపర్లు కనిపించలేదు.",
        "quick": ["మళ్లీ వచ్చిన ప్రశ్నలు చూపించండి", "అంశ వెయిటేజ్", "7 రోజుల రివిజన్ ప్లాన్", "ఊహించిన పేపర్"],
    },
}


def _t(language: str) -> dict:
    return STRINGS.get(language, STRINGS["en"])


def detect_intent(query: str) -> str:
    for name, pattern in INTENT_PATTERNS:
        if pattern.search(query or ""):
            return name
    return "text"


def _demo_warning(questions, language="en") -> WarningComponent | None:
    if any(q.is_demo for q in questions):
        return WarningComponent(markdown=_t(language)["sample_warning"])
    return None


def _question_card(q, frequency=1, relation="source") -> QuestionCard:
    return QuestionCard(
        question_id=q.db_id,
        text=q.text[:3000],
        subject=q.subject or "",
        year=q.year,
        marks=q.marks,
        frequency=frequency,
        relation=relation,
        is_demo=bool(q.is_demo),
        citation=SourceCitation(
            paper_id=q.paper_id, paper_title=q.paper_title or "",
            subject=q.subject or "", semester=q.semester or "",
            year=q.year, is_demo=bool(q.is_demo),
        ),
    )


async def _paper_previews(db, subject=None, semester=None, stream=None,
                          specialization=None, year=None, limit=5):
    """Existing approved papers as pdf_preview components, real first."""
    from sqlalchemy import select

    from app.models.paper import Paper, PaperStatus
    from app.services.paper_provenance import DEMO_NOTICE, is_demo_paper

    conditions = [Paper.status == PaperStatus.APPROVED]
    if subject:
        conditions.append(Paper.subject.ilike(f"%{subject}%"))
    if semester:
        conditions.append(Paper.semester.ilike(f"%{semester}%"))
    if stream:
        conditions.append(Paper.stream.ilike(f"%{stream}%"))
    if specialization:
        conditions.append(Paper.specialization.ilike(f"%{specialization}%"))
    if year:
        conditions.append(Paper.year == year)
    rows = (await db.execute(
        select(Paper).where(*conditions)
        .order_by(Paper.year.desc(), Paper.id.asc()).limit(60)
    )).scalars().all()
    rows.sort(key=lambda p: (is_demo_paper(p), -(p.year or 0), p.id))
    return [
        PdfPreviewComponent(
            paper_id=p.id, title=(p.title or "")[:300], subject=p.subject or "",
            semester=p.semester or "", year=p.year, is_demo=is_demo_paper(p),
            notice=DEMO_NOTICE if is_demo_paper(p) else "",
        )
        for p in rows[:limit]
    ]


def _year_graph(questions, scope, language):
    s = _t(language)
    counts = Counter(q.year for q in questions if q.year)
    if not counts:
        return None
    points = [MathGraphPoint(x=float(year), y=float(counts[year]), label=str(year))
              for year in sorted(counts)]
    alt = "; ".join(f"{int(p.x)}: {int(p.y)}" for p in points)
    return MathGraphComponent(
        title=s["graph_title"].format(scope=scope),
        x_label=s["year"], y_label=s["questions"],
        series=[MathGraphSeries(name=s["questions"], points=points)],
        note=s["graph_note"], text_alternative=alt,
    )


def _plan_flowchart(topics, scope, language):
    s = _t(language)
    labels = [s["flow_start"]] + list(topics) + [s["flow_end"]]
    nodes = [
        FlowchartNode(id=f"n{i}", label=label[:200],
                      kind="start" if i == 0 else "end" if i == len(labels) - 1 else "step")
        for i, label in enumerate(labels)
    ]
    edges = [FlowchartEdge(source=f"n{i}", target=f"n{i + 1}")
             for i in range(len(labels) - 1)]
    return FlowchartComponent(
        title=s["flow_title"].format(scope=scope), nodes=nodes, edges=edges,
        note=s["plan_note"], text_alternative=" → ".join(labels),
    )


async def build_structured_reply(db, query: str, subject=None, semester=None,
                                 language="en", stream=None, specialization=None,
                                 year=None) -> StructuredReply:
    language = detect_language(query, language)
    s = _t(language)
    intent = detect_intent(query)
    components: list = []
    fallback = ""
    scope = subject or "the library"

    if intent == "greeting":
        text = s["greeting"]
        return StructuredReply(intent=intent, components=[TextComponent(markdown=text)],
                               fallback_text=text, language=language)

    if intent in ("text", "definition", "code", "compare"):
        # Free-form answers come from the chat model as markdown; the
        # structured layer does not force cards/charts onto them.
        return StructuredReply(intent=intent, components=[], fallback_text="", language=language)

    if intent == "paper":
        previews = await _paper_previews(
            db, subject=subject, semester=semester, stream=stream,
            specialization=specialization, year=year)
        if not previews:
            text = s["no_papers"].format(scope=scope)
            return StructuredReply(intent=intent,
                                   components=[WarningComponent(markdown=text)],
                                   fallback_text=text, language=language)
        if any(p.is_demo for p in previews):
            components.append(WarningComponent(markdown=s["sample_warning"]))
        components.extend(previews)
        fallback = s["papers_found"].format(n=len(previews), scope=scope)
        components.append(QuickRepliesComponent(options=s["quick"]))
        return StructuredReply(intent=intent, components=components,
                               fallback_text=fallback, language=language)

    corpus = await load_corpus(db, subject=subject, semester=semester,
                               years=[year] if year else None)
    questions = corpus.questions
    if not questions:
        text = s["no_corpus"].format(scope=scope)
        return StructuredReply(intent=intent,
                               components=[WarningComponent(markdown=text)],
                               fallback_text=text, language=language)

    warning = _demo_warning(questions, language)

    if intent == "repeated":
        groups = repeat_groups(corpus)
        rows, cards = [], []
        by_id = {q.question_id: q for q in questions}
        for group in groups[:15]:
            members = group.get("members") or []
            first = by_id.get(members[0]["question_id"]) if members else None
            years = sorted({m.get("year") for m in members if m.get("year")})
            rows.append([
                (group.get("canonical_question") or "")[:160],
                str(group.get("distinct_paper_count") or len(members)),
                ", ".join(map(str, years)) or "—",
                s["sample"] if group.get("is_demo") or (first and first.is_demo) else s["genuine"],
            ])
            if first:
                cards.append(_question_card(first, frequency=group.get("distinct_paper_count") or 1,
                                            relation="exact_repeat"))
        if rows:
            components.append(TableComponent(
                title=s["repeated_title"].format(scope=scope),
                columns=s["columns"], rows=rows, note=s["repeated_note"],
            ))
            components.append(QuestionListComponent(title=s["evidence"], questions=cards[:10]))
            fallback = s["repeated_fallback"].format(n=len(rows), scope=scope)
        else:
            text = s["no_repeat"].format(scope=scope)
            components.append(TextComponent(markdown=text))
            fallback = text

    elif intent == "weightage":
        coverage = topic_coverage(corpus)
        topics = coverage.get("topics") or []
        bars = [{"label": t.get("topic") or "Not detected", "value": t.get("questions") or t.get("count") or 0}
                for t in topics[:12]]
        bars = [b for b in bars if b["value"]]
        if bars:
            components.append(ChartComponent(
                title=s["weightage_title"].format(scope=scope), unit=s["questions_unit"], bars=bars,
                note=s["weightage_note"].format(papers=corpus.papers_total, n=len(questions)),
            ))
            components.append(TableComponent(
                title=s["topic_counts"], columns=[s["topic"], s["questions"]],
                rows=[[b["label"], str(b["value"])] for b in bars],
            ))
            fallback = s["weightage_fallback"].format(n=len(questions))
        else:
            text = s["no_weightage"]
            components.append(WarningComponent(markdown=text))
            fallback = text

    elif intent == "graph":
        graph = _year_graph(questions, scope, language)
        if graph:
            components.append(graph)
            fallback = s["graph_fallback"].format(n=len(questions))
        else:
            text = s["no_graph"]
            components.append(WarningComponent(markdown=text))
            fallback = text

    elif intent == "predict":
        groups = repeat_groups(corpus)
        top = [g.get("canonical_question") or "" for g in groups[:10] if g.get("canonical_question")]
        if not top:
            top = [q.text for q in questions[:10]]
        components.append(PredictedPaperComponent(
            title=s["predicted_title"].format(scope=scope),
            label=s["predicted_label"],
            sections=[PredictedSection(
                name=s["predicted_section"],
                questions=[t[:500] for t in top],
                rationale=s["predicted_rationale"],
            )],
            based_on=s["based_on"].format(papers=corpus.papers_total, n=len(questions))
                     + (s["based_on_sample"] if any(q.is_demo for q in questions) else ""),
        ))
        fallback = s["predicted_fallback"]

    elif intent in ("plan", "revise"):
        match = re.search(r"(\d+)\s*-?\s*(?:day|दिन|రోజు)", query or "", re.I)
        days_n = min(int(match.group(1)), 31) if match else 7
        topics = [t for t, _ in Counter(q.topic or q.subject for q in questions if q.topic or q.subject).most_common(days_n)]
        if intent == "plan":
            days = [StudyPlanDay(day=s["day"].format(n=i + 1), focus=topic,
                                 tasks=[task.format(topic=topic) for task in s["plan_tasks"]])
                    for i, topic in enumerate(topics)]
            components.append(StudyPlanComponent(
                title=s["plan_title"].format(days=days_n, scope=scope), days=days,
                note=s["plan_note"],
            ))
            if topics:
                components.append(_plan_flowchart(topics, scope, language))
            fallback = s["plan_fallback"].format(days=days_n, n=len(days))
        else:
            components.append(ChecklistComponent(
                title=s["checklist_title"].format(scope=scope),
                items=[ChecklistItem(label=t) for t in topics],
            ))
            cards = [Flashcard(front=q.text[:500], back=s["flashcard_back"])
                     for q in questions[:10]]
            if cards:
                components.append(FlashcardsComponent(title=s["flashcards_title"], cards=cards))
            fallback = s["checklist_fallback"].format(n=len(topics))

    elif intent == "progress":
        components.append(ProgressComponent(
            title=s["progress_title"],
            rows=[
                {"label": s["progress_rows"][0], "value": corpus.papers_total},
                {"label": s["progress_rows"][1], "value": len(questions)},
                {"label": s["progress_rows"][2], "value": len({q.subject for q in questions if q.subject})},
            ],
            note=s["progress_note"],
        ))
        fallback = s["progress_fallback"].format(papers=corpus.papers_total, n=len(questions))

    if warning:
        components.insert(0, warning)
    components.append(QuickRepliesComponent(options=s["quick"]))
    return StructuredReply(intent=intent, components=components,
                           fallback_text=fallback, language=language)
