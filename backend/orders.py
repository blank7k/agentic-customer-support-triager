"""Fictional store records. All amounts are USD. No payment side effects."""
import re

from demo_catalog import load_orders

ORDERS = load_orders()
RULES = {
    "shipping": r"\b(track\w*|where|(?:still )?on (?:the|its) way|in transit|out for delivery|late|ship\w*|delivery|delayed|parcel|package|eta|when|lost|hasn.t arrived|never arrived|not arrived)\b",
    "billing": r"\b(bill\w*|charg\w*|twice|double|invoice|paid|payment\w*|debit\w*|duplicate)\b",
    "refund": r"\b(refund\w*|return\w*|exchange|broke\w*|damage\w*|faulty|defective|replace\w*)\b",
}
ASK = "Which order is this about? Send just the order number, for example 1042. Please leave out payment details."
UNKNOWN = "I can't find that order in this demo. Check the number or try a demo number from 1042 through 1051."
HELP = "I can check delivery, billing or returns. What happened with your order?"
MULTI = "Let's check one order at a time. Which order should I look at first?"
APPROVED = ORDERS["1043"]["approved"]
DECLINED = ORDERS["1043"]["declined"]

def lookup(text, last="", waiting=None):
    ids = list(dict.fromkeys(re.findall(r"\b(?:ord[- ]?)?(\d{3,9})\b", text, re.I)))
    kinds = [k for k, pattern in RULES.items() if re.search(pattern, text, re.I)]
    if re.search(r"\b(refund status|status of (my )?refund|where.s (my )?refund|where is (my )?refund|when .*refund|no refund|don.t (want|need) (a )?refund)\b", text, re.I):
        return "", [], "I can't verify a refund payment in this demo. Check your ticket history for a manager decision. I haven't requested another return."
    if len(ids) > 1:
        return "", [], MULTI
    order = ids[0] if ids else last
    if order and order not in ORDERS:
        return "", kinds or waiting or [], UNKNOWN
    if not kinds and ids:
        kinds = waiting or []
    if not kinds:
        return order, [], HELP
    if not order:
        return "", kinds, ASK
    return order, kinds, ""

def resolve(order, kind):
    data = ORDERS[order]
    review = kind == "refund" and data["review"]
    return data[kind], review

# Shared by the offline demo and the store graph.
GUIDE = {
    "late": r"\b(what if|if it|if my|still not here|still waiting|past 8|not here|hasn't arrived|doesn't arrive|didn't arrive|never arrives|doesn't show up|not delivered)\b",
    "upset": r"\b(nobody is responding|(?:nobody|no one) (?:has )?(?:replied|responded)|hell|angry|frustrated|unacceptable|ridiculous|upset|waiting for .* days)\b",
    "question": r"\b(how|what|can i|could i|am i|would i|is it|is this|eligible|policy|window|requirements|do i|may i|can you explain)\b",
    "request": r"\b(please (?:issue |start |process |a )?|i (?:want|need|would like|'d like) (?:to |a |my )*|(?:request|start|process|issue|confirm) (?:a |my )*|^)(refund|return|exchange)\b",
    "negative": r"\b(no|don't|do not|never|not asking for|don't need|don't want|do not want|cancel|not requesting) (?:a |to |my |the )*(return|refund|exchange)\b",
    "empathy": "I'm sorry you've had to wait. ",
    "next": "If your backpack hasn't arrived by 8 pm tomorrow, open a shipping ticket for order 1042 and ask support to check the latest carrier scan. If that deadline has passed, you can open the ticket now.",
    "confirm": " I haven't started a return. To request one, reply 'Please refund' with the order number.",
}
