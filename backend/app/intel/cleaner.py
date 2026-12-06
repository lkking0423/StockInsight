"""Turn an upstream news fragment into safe, comparable plain text."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from html.parser import HTMLParser
from urllib.parse import urlsplit

from .eastmoney import RawIntelItem

SHANGHAI = timezone(timedelta(hours=8))
BLOCK_TAGS = {"p", "div", "section", "br", "li", "blockquote", "h1", "h2", "h3", "tr", "td"}
BOILERPLATE = re.compile(
    r"(?m)(?:^|(?<=[。！？]))[^\S\n]*"
    r"(?:免责声明|风险提示|本文(?:仅供参考|不构成投资建议)|"
    r"仅供参考[，,；;。]|投资有风险[，,；;。]|"
    r"(?:责任编辑|编辑|推荐阅读|相关阅读)\s*[:：]|"
    r"[（(](?:文章来源|责任编辑|来源)\s*[:：])"
    r"[^\n]*"
)


class _TextParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.hidden: list[str] = []

    def handle_starttag(self, tag: str, attrs: list) -> None:
        if tag in {"script", "style", "template"}:
            self.hidden.append(tag)
        elif tag in BLOCK_TAGS and not self.hidden:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if self.hidden and self.hidden[-1] == tag:
            self.hidden.pop()
        elif tag in BLOCK_TAGS and not self.hidden:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if not self.hidden:
            self.parts.append(data)


def plain_text(value: str) -> str:
    parser = _TextParser()
    parser.feed(value)
    parser.close()
    return "".join(parser.parts)


@dataclass(frozen=True)
class CleanIntelItem:
    source: str
    source_id: str
    media_name: str
    url: str
    published_at: str | None
    raw_title: str
    raw_content: str
    clean_title: str
    clean_content: str
    content_hash: str


def clean_item(raw: RawIntelItem) -> CleanIntelItem | None:
    try:
        url = urlsplit(raw.url)
        if (
            url.scheme not in {"https", "http"}
            or not url.hostname
            or url.username is not None
            or url.password is not None
            or any(char.isspace() or char == "\\" for char in raw.url)
        ):
            return None
        url.port  # Reject malformed ports.
    except ValueError:
        return None

    title = " ".join(plain_text(raw.title).split())
    content = " ".join(BOILERPLATE.sub("", plain_text(raw.raw_content)).split())
    if not title or not content:
        return None

    published_at = None
    if raw.published_at.strip():
        try:
            parsed = datetime.fromisoformat(raw.published_at.strip().replace("Z", "+00:00"))
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=SHANGHAI)
            published_at = parsed.astimezone(SHANGHAI).isoformat(timespec="seconds")
        except (ValueError, OverflowError):
            pass

    return CleanIntelItem(
        source=raw.source,
        source_id=raw.source_id,
        media_name=" ".join(plain_text(raw.media_name).split()),
        url=url._replace(fragment="").geturl(),
        published_at=published_at,
        raw_title=raw.title,
        raw_content=raw.raw_content,
        clean_title=title,
        clean_content=content,
        content_hash=sha256(content.encode("utf-8")).hexdigest(),
    )
