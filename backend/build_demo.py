"""Rebuild the portable, network-free demo from the store fixtures."""
import json
from pathlib import Path
import orders

base = Path(__file__).resolve().parent
data = {key: getattr(orders, key.upper()) for key in
        ("guide", "orders", "rules", "help", "ask", "unknown", "multi", "approved", "declined")}
source = (base / "demo.template.html").read_text(encoding="utf-8")
(base.parent / "frontend/public/demo.html").write_text(
    source.replace("__DATA__", json.dumps(data).replace("<", "\\u003c")), encoding="utf-8")
