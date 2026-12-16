"""Small, auditable query-only vocabulary; never infers causes or changes vectors."""

import re

# Explicit wording substitutions only. No model, fuzzy guessing or network access.
REPLACEMENTS = {
    "spindel": "spindle",
    "vibratoin": "vibration",
    "vibrates": "vibration",
    "vibrating": "vibration",
    "vibrations": "vibration",
    "conveyer": "conveyor",
    "slipping": "slips",
    "hydralic": "hydraulic",
    "presure": "pressure",
    "compresor": "compressor",
    "atc": "tool changer",
    "photoeye": "photoelectric sensor",
    "photo eye": "photoelectric sensor",
}
PATTERN = re.compile(r"\b(?:" + "|".join(map(re.escape, REPLACEMENTS)) + r")\b", re.I)


def assist_query(query):
    adjustments = []

    def replace(match):
        replacement = REPLACEMENTS[match.group().lower()]
        adjustment = f"{match.group()} → {replacement}"
        if adjustment not in adjustments:
            adjustments.append(adjustment)
        return replacement

    return PATTERN.sub(replace, query), adjustments
