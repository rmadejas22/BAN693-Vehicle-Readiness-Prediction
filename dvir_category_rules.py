"""Draft DVIR rules calibrated against manually reviewed entries.

Run after you create 'Defect Type Clean' and 'Comment Clean'.
Does not change original DVIR columns or assign shifts.
"""
import re

# Narrow, issue-specific phrases reduce accidental matches in multi-issue comments.
PATTERNS = {
    "Air Conditioning": [r"\bair conditioning\b", r"\ba\s*/\s*c\b", r"\bair (?:doesn.t|does not|isn.t|not) work\b"],
    "Battery / Electrical System": [r"\b12\s*v battery\b", r"\blow battery\b", r"\bradio shuts off\b", r"\bcar click while driving\b"],
    "Body Damage": [r"\bdents?\b", r"\bscrat(?:ch|ches|ched)\b", r"\bscrap(?:e|ed)\b", r"\bchips? (?:in|on) paint\b", r"\bdamag(?:e|ed)\b", r"\bchips? on bumper\b", r"\bcollision\b", r"\bhit and run\b", r"\bside panel (?:still )?missing\b", r"\bpanel is missing\b", r"\bsmall depression\b"],
    "Brakes": [r"\bbrak\w*\b", r"\bbreaks?\b", r"\brotors?\b", r"\bsque(?:ak|ek|al|ez)\w*\b", r"\bgrind\w*\b", r"\bcrunch\w*\b"],
    "Car Seat Missing": [r"\b(?:no|missing) (?:baby |child |car\s*)?seats?\b", r"\bno baby carseat\b", r"\b(?:baby |child |car\s*)?seat(?:s)? (?:is |are )?missing\b"],
    "Cleaning": [r"\bdirty\b", r"\bsilty\b", r"\bwash(?:ing|ed|es)?\b", r"\bclean(?:ing|ed|s)?\b", r"\b(?:stain|trash|garbage|crumb|vomit|feces|poop|dust|vacuum|tissue|beer|weed|fingerprint)\w*\b", r"\bfilm on windshield\b", r"\bwash+[. !]*me\b", r"\bwhite mark\b", r"\bneeds bath\b", r"\bsick passenger\b", r"\buntidy\b"],
    "Cracked Windshield": [r"\b(?:windshield|windshields)\b.{0,50}\bcrack\w*\b", r"\bcrack\w*\b.{0,50}\b(?:windshield|windshields)\b"],
    "Driver-Assist System": [r"\b(?:lane|front|drive) assist\b", r"\bassist sensors?\b", r"\bfront sensors?\b"],
    "Engine / Drivetrain": [r"\bcheck engine\b", r"\bengine.s? light\b", r"\b(?:delayed )?shifting from park\b", r"\btransmission\b"],
    "Equipment & Accessories": [r"\b(?:phone|charging) (?:mount|holder|cable)\b", r"\b(?:mount|holder) (?:is |had |not |isn.t|doesn.t|came |detached|loose|needs)\b", r"\b(?:mount|holder)\b", r"\b(?:charging|replacement) cable\b", r"\b(?:does not|doesn.t) charge\b", r"\bno gas card\b", r"\bfire extinguisher\b", r"\b(?:hangin|hanging) cable\b", r"\bmale head\b"],
    "Exterior Lights": [r"\b(?:front|exterior) lights?\b", r"\bblinkers?\b", r"\bheadlights?\b"],
    "Locks / Keyless System": [r"\bkeyless\b", r"\bkey fob\b", r"\bkey warning\b", r"\bdoor doesn.t lock\b", r"\block continues to click\b", r"\blocked out\b"],
    "Oil / Maintenance": [r"\boil\b", r"\boil change\b"],
    "Tire Pressure": [r"\b(?:tire|tires|psi|flat tire|under.inflat\w*|wheel tire|slow leak)\b", r"\blosing air\b", r"\bair went back down\b"],
    "Wiper Fluid": [r"\b(?:washer|wiper|windshield)\s+(?:fluid|cleaner)\b", r"\b(?:needs?|low|no|add|refill|fill|liquid|fluid)\b.{0,30}\b(?:fluid|refill|windshiel\w*)\b"],
}

# Negations have precedence over car-seat positive/fallback rules.
CAR_SEAT_PRESENT = [
    r"\b(?:car\s*seat|child seat|seat) (?:is |are )?(?:not missing|available|present)\b", r"\bcar seat in trunk\b",
    r"\bnot missing\b", r"\bseat mot missing\b", r"\bhas var seat\b", r"\bcsr seat present\b",
]
NO_PROBLEM = [r"\bno problem\b", r"\bnothing wrong\b"]

TYPE_FALLBACK = {
    "missing car seat in trunk": "Car Seat Missing",
    "take a photo of car seat in trunk": "Car Seat Missing",  # ONLY when comment explicitly says missing
    "windshield wiper fluid": "Wiper Fluid",
    "windshield wipers": "Wiper Fluid",  # Current reviewed record concerns fluid, not blades
    "tire pressure": "Tire Pressure",
    "check engine light off": "Engine / Drivetrain",
    "engine": "Engine / Drivetrain",
    "lights, front": "Exterior Lights",
    "mirrors": "Exterior Lights",  # Source form's mirror entry describes indicator light
    "fire extinguisher": "Equipment & Accessories",
    "phone charging cable": "Equipment & Accessories",
    "windshield clean, intact": "Cleaning",
}


def standardize_text(value):
    """Normalize spaces and case, matching original notebook's cleaned columns."""
    return re.sub(r"\s+", " ", str(value or "").strip().lower())


def categorize_dvir_reviewed(defect_type, comment):
    """Return (list_of_categories, review_reason); never infer 'no defect' from no match."""
    t, c = standardize_text(defect_type), standardize_text(comment)
    tags = {name for name, pats in PATTERNS.items() if any(re.search(p, c) for p in pats)}
    seat_present = any(re.search(p, c) for p in CAR_SEAT_PRESENT)
    # "no car seat in trunk" must not be mistaken for "car seat in trunk".
    if re.search(r"\bno (?:baby |child |car\s*)?seat", c):
        seat_present = False
    if seat_present:
        tags.discard("Car Seat Missing")

    # "damaged" phone cable/plug is equipment, not vehicle body damage.
    if "Equipment & Accessories" in tags and "Body Damage" in tags and not re.search(r"\b(?:car|vehicle|door|panel|bumper|wheel well|paint|body)\b", c):
        tags.discard("Body Damage")
    if any(re.search(p, c) for p in NO_PROBLEM):
        return ["No Defect"], "Review - no defect statement"

    # Explicit 'no car seat' remains positive, unlike 'car seat not missing'.
    if seat_present and not tags:
        return ["No Defect"], "Review - seat present"

    # Wipers and fluid can produce false Cleaning matches from the word 'cleaner'.
    if "Wiper Fluid" in tags and re.fullmatch(r"(?:windshield cleaner|windshield)", c):
        tags.discard("Cleaning")

    # Original checklist is useful for sparse, vague comments; never override a specific comment.
    if not tags and t in TYPE_FALLBACK:
        fallback = TYPE_FALLBACK[t]
        if t == "take a photo of car seat in trunk":
            return [], "Review - photo prompt without missing-seat evidence"
        return [fallback], "Review - type fallback"

    if not tags:
        return [], "Review - unmatched"
    return sorted(tags), "Rule-labeled"
