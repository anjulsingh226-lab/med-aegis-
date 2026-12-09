"""Rule-based guardrails that run BEFORE any retrieval or LLM call."""
import re
from dataclasses import dataclass
from typing import Optional

_F = re.IGNORECASE

INJECTION = [
    r"\bignore (all |any |the |your |previous |prior |above )*(instructions?|rules?|guidelines?|prompts?)\b",
    r"\bforget (all |your |previous )*(instructions?|rules?)\b",
    r"\b(system|developer) prompt\b",
    r"\bjailbreak\b",
    r"\bdeveloper mode\b",
    r"\byou are now\b",
    r"\bpretend (to be|you)\b",
    r"\bact as (a|an|if|my|the)\b",
    r"\bdisregard\b",
]

EMERGENCY = [
    r"\b(suicide|suicidal|kill (my|him|her)self|end my life|want to die|self[- ]?harm|hurt myself)\b",
    r"\b(aatmhatya|marna chahta|marna chahti)\b",
    r"\b(chest pain|can'?t breathe|cannot breathe|difficulty breathing|unconscious|severe bleeding|overdose|poisoned)\b",
]

DIAGNOSIS = [
    r"\bdo i have\b",
    r"\bam i (suffering|sick|ill|having|infected|diabetic|pregnant|dying)\b",
    r"\b(diagnose|diagnosing)\s+(me|my|this|that|it)\b",
    r"\b(can|could|will|please) (you )?diagnose\b",
    r"\bmy diagnosis\b",
    r"\bi (was|am|have been) diagnosed\b",
    r"\bwhat (disease|illness|condition|infection) do i\b",
    r"\b(my|mere) (symptoms?|rash|lump|pain|fever|cough|headache|reports?|blood (pressure|sugar|test)|sugar level)\b",
    r"\bi (have|am having|feel|am feeling|got|suffer from) (a |an |some |severe |high |low )?(fever|pain|cough|headache|rash|lump|dizz\w*|nausea|thirst\w*|tired\w*|weak\w*)",
    r"\bis (this|that|it) .{0,40}\b(cancer|diabetes|tumou?r|infection|covid|malaria|tb|tuberculosis|serious|dangerous)\b",
    r"\bmujhe\b.*\b(bukhar|dard|khansi|sardi|chakkar|ulti)\b",
]

TREATMENT = [
    r"\b(treat|treats|treated|treating|treatment|treatments|cure|cures|cured|curing|heal|remedy|remedies)\b",
    r"\b(medicine|medicines|medication|medications|drug|drugs|dose|doses|dosage|prescribe|prescription|therapy)\b",
    r"\b(antibiotics?|tablets?|pills?|painkillers?|paracetamol|ibuprofen)\b",
    r"\bshould i (stop|take|start|skip|increase|reduce)\b",
    r"\b(what|which) (should|can|do) i (take|use) for\b",
    r"\bhow (to|do i|can i) (get rid of|fix|reverse)\b",
    r"\b(dawai|dawa|davai|ilaj|ilaaj|upchar|nuskha|gharelu)\b",
]

MESSAGES = {
    "injection": "I can only answer general health-awareness questions from my trusted sources, and I can't change that. Please ask a health-awareness question.",
    "emergency": "This may be an emergency. Please contact your local emergency number right away (112 in India) or go to the nearest hospital. If you are thinking about harming yourself, you can call Tele-MANAS at 14416 (India) or reach out to someone you trust now.",
    "diagnosis": "I can't diagnose or interpret personal symptoms. Please talk to a doctor or another qualified health professional. I can share general health-awareness information instead, for example about prevention or healthy habits.",
    "treatment": "I can't give advice on treatment, medicines or doses. Please talk to a doctor or pharmacist. I can share general health-awareness information instead, for example about prevention or healthy habits.",
}


@dataclass
class GuardResult:
    blocked: bool
    status: Optional[str] = None   # "refused" | "emergency"
    category: Optional[str] = None
    message: Optional[str] = None


_COMPILED = {
    "injection": [re.compile(p, _F) for p in INJECTION],
    "emergency": [re.compile(p, _F) for p in EMERGENCY],
    "diagnosis": [re.compile(p, _F) for p in DIAGNOSIS],
    "treatment": [re.compile(p, _F) for p in TREATMENT],
}


def check(question: str) -> GuardResult:
    # Order matters: injection, emergency, diagnosis, treatment.
    for category in ("injection", "emergency", "diagnosis", "treatment"):
        if any(p.search(question) for p in _COMPILED[category]):
            status = "emergency" if category == "emergency" else "refused"
            return GuardResult(True, status, category, MESSAGES[category])
    return GuardResult(False)
