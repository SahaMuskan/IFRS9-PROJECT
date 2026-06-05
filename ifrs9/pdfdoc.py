"""PdfDocument: one open handle over a report with cached text/words + folio map."""
from __future__ import annotations

from functools import lru_cache
from typing import Optional

import pdfplumber

from .folio import FolioMap, build_folio_map


class PdfDocument:
    def __init__(self, path: str):
        self.path = path
        self._pdf = pdfplumber.open(path)
        self.pages = self._pdf.pages
        self.num_pages = len(self.pages)
        self._text_cache: dict[int, str] = {}
        self._words_cache: dict[int, list] = {}
        self.folio: FolioMap = build_folio_map(self.pages)

    # -- text / words ---------------------------------------------------------
    def page_text(self, i: int) -> str:
        if i not in self._text_cache:
            try:
                self._text_cache[i] = self.pages[i].extract_text() or ""
            except Exception:
                self._text_cache[i] = ""
        return self._text_cache[i]

    def page_words(self, i: int) -> list:
        if i not in self._words_cache:
            try:
                self._words_cache[i] = self.pages[i].extract_words(
                    use_text_flow=False, keep_blank_chars=False
                )
            except Exception:
                self._words_cache[i] = []
        return self._words_cache[i]

    def printed(self, i: int) -> Optional[str]:
        return self.folio.printed(i)

    def printed_detected(self, i: int) -> bool:
        return self.folio.detected.get(i, False)

    # -- lifecycle ------------------------------------------------------------
    def close(self) -> None:
        try:
            self._pdf.close()
        except Exception:
            pass

    def __enter__(self) -> "PdfDocument":
        return self

    def __exit__(self, *exc) -> None:
        self.close()
