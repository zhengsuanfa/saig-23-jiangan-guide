"""Fetch a public source page and check that stored evidence excerpts really appear in it.

Used by scripts/verify_sources.py (online re-verification) and by tests. Only short excerpts are
stored in the knowledge base; full pages are never committed or persisted.
"""
from __future__ import annotations

import hashlib
import html
import re
import urllib.request
from html.parser import HTMLParser
from typing import List, Optional, Tuple

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"
_WS = re.compile(r"[\s\u3000\xa0]+")


def squash(text: str) -> str:
    """Remove all whitespace so that line-wrapping differences do not matter."""
    return _WS.sub("", html.unescape(text or ""))


class _TableParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.rows: List[List[str]] = []
        self._row: Optional[List[str]] = None
        self._cell: Optional[List[str]] = None
        self._skip = 0
        self.text: List[str] = []

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self._skip += 1
        elif tag == "tr":
            self._row = []
        elif tag in ("td", "th") and self._row is not None:
            self._cell = []
        elif tag in ("p", "br", "div", "tr", "li", "h1", "h2", "h3"):
            self.text.append("\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self._skip = max(0, self._skip - 1)
        elif tag in ("td", "th") and self._row is not None and self._cell is not None:
            self._row.append(squash("".join(self._cell)))
            self._cell = None
        elif tag == "tr" and self._row is not None:
            if any(self._row):
                self.rows.append(self._row)
            self._row = None

    def handle_data(self, data):
        if self._skip:
            return
        self.text.append(data)
        if self._cell is not None:
            self._cell.append(data)


_BAD_MARKED = re.compile(r"<!\[(?:if|endif|else)\b[^>\]]*\](?!\s*>)(?!--\s*>)[^<>]*>", re.I)


def parse(page_html: str) -> Tuple[str, List[List[str]]]:
    # a malformed conditional comment such as "<![endif]–>" (en dash) leaves HTMLParser waiting for "]>" and the rest
    # of the page is never emitted: drop such tags, and flush whatever is still buffered at the end
    page_html = _BAD_MARKED.sub("", page_html)
    p = _TableParser()
    p.feed(page_html)
    p.close()
    return "".join(p.text), p.rows


def fetch(url: str, timeout: float = 20.0, attempts: int = 4) -> Tuple[int, str, str]:
    """Return (http_status, decoded_html, sha256_of_bytes). Transient upstream errors (5xx, timeouts) are retried
    with exponential backoff, at most `attempts` times; 4xx is not retried."""
    import time
    import urllib.error
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "zh-CN,zh;q=0.9"})
    for i in range(attempts):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 (fixed public URLs)
                raw = resp.read()
                status = resp.status
            break
        except urllib.error.HTTPError as e:
            if e.code < 500 or i == attempts - 1:
                raise
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if i == attempts - 1:
                raise
        time.sleep(2 * 2 ** i)
    return status, decode_page(raw), hashlib.sha256(raw).hexdigest()


def decode_page(raw: bytes) -> str:
    """Strict UTF-8 first. A page that declares UTF-8 in its <meta> (a <script charset> injected by archive snapshots is
    ignored) but holds a few stray bytes is decoded as UTF-8 tolerantly; otherwise strict GB18030, then the declared
    charset tolerantly. (GB18030 accepts almost any byte string, so it must not be tried before a UTF-8 declaration.)"""
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        pass
    head = raw[:4096].decode("ascii", "ignore")
    m = re.search(r"<meta[^>]+charset\s*=\s*[\"']?([\w-]+)", head, re.I)
    declared = (m.group(1).lower() if m else "")
    if declared in ("utf-8", "utf8"):
        return raw.decode("utf-8", "replace")
    try:
        return raw.decode("gb18030")
    except UnicodeDecodeError:
        pass
    enc = "gb18030" if declared.startswith("gb") else "utf-8"
    return raw.decode(enc, "replace")


def _row_index(excerpt: str, rows: List[List[str]]) -> int:
    cells = [squash(c) for c in excerpt.split(" | ")]
    for i, row in enumerate(rows):
        pos, ok = 0, True
        for c in cells:
            try:
                pos = row.index(c, pos) + 1
            except ValueError:
                ok = False
                break
        if ok:
            return i
    return -1


def check_under(excerpt: str, section: str, rows: List[List[str]]) -> bool:
    """The table row must sit beneath `section`, i.e. that is the nearest preceding batch header row."""
    i = _row_index(excerpt, rows)
    if i < 0:
        return False
    for j in range(i - 1, -1, -1):
        r = rows[j]
        if len(r) < 4 and r and ("通知" in r[0] or "单独公布" in r[0]):
            return r[0] == squash(section)
    return False


def check_excerpt(excerpt: str, text: str, rows: List[List[str]], kind: str) -> bool:
    """kind == 'table_row': excerpt cells are joined by ' | ' and must all occur, in order, in one table row.
    otherwise: the whitespace-insensitive excerpt must be a substring of the page text."""
    if kind == "table_row":
        cells = [squash(c) for c in excerpt.split(" | ")]
        for row in rows:
            pos = 0
            ok = True
            for c in cells:
                try:
                    pos = row.index(c, pos) + 1
                except ValueError:
                    ok = False
                    break
            if ok:
                return True
        return False
    return squash(excerpt) in squash(text)
