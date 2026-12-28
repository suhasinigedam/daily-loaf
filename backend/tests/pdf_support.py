"""Skip PDF tests on a Mac where WeasyPrint can't find Homebrew's Pango.

macOS removes DYLD_* variables from anything started through /bin/sh or uv, so
`uv run pytest` can't see /opt/homebrew/lib. Run the PDF tests with:

    DYLD_FALLBACK_LIBRARY_PATH=/opt/homebrew/lib .venv/bin/python -m pytest

On Linux (CI, Lambda) the tests always run: a missing library there is a real failure.
"""

import sys

import pytest


def _weasyprint_loads() -> bool:
    try:
        import weasyprint  # noqa: F401
    except OSError:
        return False
    return True


requires_weasyprint = pytest.mark.skipif(
    sys.platform == "darwin" and not _weasyprint_loads(),
    reason="WeasyPrint can't load Pango: run with DYLD_FALLBACK_LIBRARY_PATH=/opt/homebrew/lib "
    ".venv/bin/python -m pytest (see tests/pdf_support.py)",
)
