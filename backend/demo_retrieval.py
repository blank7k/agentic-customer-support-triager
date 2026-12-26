"""Local lexical retrieval for the fictional store. No embeddings or external index."""
import json
import math
import re
from collections import Counter
from functools import lru_cache
from pathlib import Path

from orders import ORDERS

FILE = Path(__file__).with_name("demo_policies.json")


def tokens(text):
    return re.findall(r"[a-z]+", text.casefold())


@lru_cache(maxsize=1)
def load_index():
    try:
        docs = json.loads(FILE.read_text(encoding="utf-8"))
        index = {}
        df = Counter()
        for doc in docs:
            if (not re.fullmatch("[RSB][0-9]+", doc["id"]) or doc["id"] in index
                    or not doc["clauses"] or not all(isinstance(x, str) and x.strip() for x in doc["clauses"])
                    or not isinstance(doc.get("items", []), list)):
                return {}, {}
            counts = Counter(tokens(doc["title"] + " " + doc["keywords"]))
            df.update(counts.keys())
            index[doc["id"]] = (doc, counts)
        return index, df
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return {}, {}


def retrieve(query, topic, order="", *, allowed=None, limit=2):
    """Rank matching sections using BM25 after product and topic filtering."""
    index, df = load_index()
    if not index or (order and order not in ORDERS):
        return []
    item = ORDERS.get(order, {}).get("item")
    words = set(tokens(query))
    avg = sum(sum(c.values()) for _, c in index.values()) / len(index)
    ranked = []
    for key, (doc, counts) in index.items():
        if doc["topic"] != topic or (allowed is not None and key not in allowed):
            continue
        if "items" in doc and item not in doc["items"]:
            continue
        if any(ORDERS.get(order, {}).get(k) != v for k, v in doc.get("requires", {}).items()):
            continue
        score = 0
        for word in words.intersection(counts):
            idf = math.log(1 + (len(index) - df[word] + 0.5) / (df[word] + 0.5))
            score += idf * counts[word] * 2.2 / (counts[word] + 1.2 * (0.25 + 0.75 * sum(counts.values()) / avg))
        if score:
            ranked.append((score, doc))
    return [doc for _, doc in sorted(ranked, key=lambda pair: -pair[0])[:limit]]


def passages(docs, order):
    return {doc["id"]: " ".join(doc["clauses"]).replace("{order}", order) for doc in docs}


def render(docs, order, lead="", selection=""):
    """The model can reorder retrieved passages but cannot invent or omit them."""
    if not docs:
        return "I couldn't verify that rule in the demo store policy. Please open a support ticket for confirmation."
    facts = passages(docs, order)
    ids = selection.upper().split()
    if len(ids) != len(facts) or set(ids) != set(facts):
        ids = list(facts)
    titles = {d["id"]: d["title"] for d in docs}
    answer = " ".join([lead, *(facts[key] for key in ids)]).strip()
    return answer + "\n\nDemo policy: " + ", ".join(f"{key} ({titles[key]})" for key in ids)


def guidance(key, query, topic, order, lead):
    docs = retrieve(query, topic, order, allowed={key})
    return render(docs, order, lead)


def return_docs(text, order):
    query = text + " return window"
    allowed = {"R1"}
    item = ORDERS.get(order, {}).get("item")
    if re.search(r"\b(manager|approval|review|threshold|approve)\b", text) or (order and ORDERS[order]["review"]):
        allowed.add("R2")
        query += " manager approval"
    if order and ORDERS[order]["transit"]:
        allowed.discard("R1")
        allowed.add("R3")
        query += " transit before"
    if item == "Running shoes":
        allowed.add("R4")
        query += " shoes unworn tags"
    docs = retrieve(query, "returns", order, allowed=allowed, limit=3)
    return docs if {d["id"] for d in docs} == allowed else []
