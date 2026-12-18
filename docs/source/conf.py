import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

project = "JARWAN ARENA"
author = "ChessArena"
release = "3.0"
language = "ru"
extensions = ["sphinx.ext.autodoc", "sphinx.ext.napoleon"]
napoleon_google_docstring = True
napoleon_numpy_docstring = False
autodoc_default_options = {
    "members": True,
    "member-order": "bysource",
}
html_theme = "alabaster"
exclude_patterns = []
