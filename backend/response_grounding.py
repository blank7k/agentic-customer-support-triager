"""Constrain generated store replies to verified facts and approved next steps."""
import re
from orders import ORDERS


def evidence(order, topics):
    if order not in ORDERS or "refund" in topics:
        return {}
    return {
        k: [sorted(_alternatives(fact)) for fact in _sections(order, k)[:-1]]
        for k in ("shipping", "billing") if not topics or k in topics
    }


def _sections(order, topic):
    return ORDERS[order]["sections"][topic]


def _alternatives(sentence):
    # Only allow substitutions anchored in a specific source sentence.
    variants = {sentence}
    for source, choices in (
        ("Your backpack is at", ("Your backpack is currently at", "The backpack is at")),
        ("Weather delayed delivery by a day", ("Weather caused a one-day delay", "Weather delayed delivery by one day")),
        ("The carrier expects it", ("The carrier expects delivery", "The carrier now expects it")),
        ("The carrier marked", ("The carrier recorded",)),
        ("The shoes were delivered", ("Your shoes were delivered",)),
        ("I found two settled", ("I see two settled", "Our records show two settled")),
        ("One $", ("A single $",)),
        ("payment cleared", ("payment has cleared",)),
    ):
        if source in sentence:
            variants.update(s.replace(source, choice) for s in tuple(variants) for choice in choices)
    return variants


def choices(record):
    """Group alternatives by fact. Only local text can reach the final response."""
    return {topic: [{f"{i}{chr(97+j)}": phrase for j, phrase in enumerate(group)}
                    for i, group in enumerate(groups, 1)] for topic, groups in record.items()}


def grounded_reply(order, topic, draft):
    """Accept complete fact clauses in the model's chosen order. Never trust new claims."""
    if not draft or len(draft) > 420 or topic not in ("shipping", "billing"):
        return ""
    sections = _sections(order, topic)
    if not sections:
        return ""
    remaining = [{v.casefold() for v in _alternatives(s)} for s in sections[:-1]]
    text = " ".join(draft.split()).removesuffix(".")
    if re.fullmatch(r"[1-9][a-z](?:[ ,]+[1-9][a-z])*", text, re.I):
        groups = choices(evidence(order, [topic]))[topic]
        lookup = {key: value for group in groups for key, value in group.items()}
        keys = re.split(r"[ ,]+", text.lower())
        if len(keys) != len(groups) or any(key not in lookup for key in keys):
            return ""
        text = ". ".join(lookup[key] for key in keys)
    for clause in re.split(r"(?:\. |, and | and )", text, flags=re.I):
        match = next((choices for choices in remaining if clause.casefold() in choices), None)
        if match is None:
            return ""
        remaining.remove(match)
    if remaining:
        return ""
    return text + ". " + sections[-1]
