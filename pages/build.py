"""Render the existing dashboard without loading Flask, secrets or a database."""
import ast
from pathlib import Path

from jinja2 import ChoiceLoader, DictLoader, Environment, FileSystemLoader, StrictUndefined

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "projem"
config = ast.parse((APP / "config.py").read_text(encoding="utf-8-sig"))
tickers = next(ast.literal_eval(node.value) for node in config.body
               if isinstance(node, ast.Assign)
               and any(getattr(t, "id", "") == "BIST30_TICKERS" for t in node.targets))
env = Environment(
    loader=ChoiceLoader([
        DictLoader({"_csrf.html": (ROOT / "pages/demo.html").read_text(encoding="utf-8-sig")}),
        FileSystemLoader(APP / "templates"),
    ]),
    undefined=StrictUndefined, autoescape=True,
)
html = env.get_template("index.html").render(
    user=dict(is_authenticated=True, is_admin=False, is_premium=False,
              email_verified=True, email="demo@example.com", created_at=None),
    bist30_list=tickers, csrf_token=lambda: "",
)
out = ROOT / "_site"
out.mkdir(exist_ok=True)
(out / "index.html").write_text(html, encoding="utf-8")
