"""Bounded, polite crawler for a public website → clean text for the AI corpus.

Same-host BFS from a seed URL: fetches HTML with httpx (no JS execution) and
extracts the main content with trafilatura (strips nav/sliders/boilerplate).
Honors robots.txt, a per-request politeness delay, and page/depth caps. Pure
helpers are unit-tested; the crawler takes an injectable httpx client.
"""

import asyncio
import hashlib
import re
import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass
from urllib.parse import urldefrag, urljoin, urlparse
from urllib.robotparser import RobotFileParser

import httpx

from app.logging import get_logger

logger = get_logger(__name__)

# Deterministic ids so re-crawls overwrite a page's own points (not duplicate).
_WEB_NAMESPACE = uuid.UUID("1b671a64-40d5-491e-99b0-da01ff1f3341")

# Below this many characters a page is a JS-only shell or an image/nav page — skip.
_MIN_PAGE_CHARS = 200

_SKIP_EXTENSIONS = (
    ".pdf",
    ".jpg",
    ".jpeg",
    ".png",
    ".gif",
    ".svg",
    ".webp",
    ".ico",
    ".css",
    ".js",
    ".zip",
    ".rar",
    ".doc",
    ".docx",
    ".xls",
    ".xlsx",
    ".mp4",
    ".mp3",
    ".woff",
    ".woff2",
    ".ttf",
)
_LINK_RE = re.compile(r'href=["\']([^"\'#]+)["\']', re.IGNORECASE)


def normalize_url(url: str) -> str:
    """Canonical form: no fragment, lowercase host, no trailing slash (except root)."""
    url, _frag = urldefrag(url)
    parsed = urlparse(url)
    host = parsed.netloc.lower()
    path = parsed.path or "/"
    if len(path) > 1:
        path = path.rstrip("/")
    return f"{parsed.scheme}://{host}{path}" + (f"?{parsed.query}" if parsed.query else "")


def same_site(url: str, seed: str) -> bool:
    """Same exact host as the seed, http(s) only. Keeps ibank./jobs./mail.
    subdomains out — we only want the public marketing/info site."""
    u, s = urlparse(url), urlparse(seed)
    return u.scheme in ("http", "https") and u.netloc.lower() == s.netloc.lower()


def is_crawlable(url: str) -> bool:
    path = urlparse(url).path.lower()
    return not path.endswith(_SKIP_EXTENSIONS)


def _extract_links(html: str, base_url: str) -> list[str]:
    return [normalize_url(urljoin(base_url, m.group(1))) for m in _LINK_RE.finditer(html)]


def extract_page(html: str, url: str) -> tuple[str, str] | None:
    """(title, main_text) or None when there's too little readable content.

    Title falls back through trafilatura metadata → <title> → the URL path.
    """
    import trafilatura

    text = trafilatura.extract(html, favor_precision=True, include_links=False, url=url)
    if not text:
        return None
    text = text.strip()
    if len(text) < _MIN_PAGE_CHARS:
        return None
    title = _page_title(html, url)
    return title, text


def _page_title(html: str, url: str) -> str:
    match = re.search(r"<title[^>]*>(.*?)</title>", html, re.IGNORECASE | re.DOTALL)
    if match:
        title = re.sub(r"\s+", " ", match.group(1)).strip()
        if title:
            return title[:200]
    slug = urlparse(url).path.rstrip("/").rsplit("/", 1)[-1] or urlparse(url).netloc
    return slug.replace("-", " ").replace("_", " ").title()[:200]


def web_document_id(url: str) -> uuid.UUID:
    return uuid.uuid5(_WEB_NAMESPACE, normalize_url(url))


@dataclass(frozen=True)
class CrawledPage:
    url: str
    title: str
    text: str
    content_hash: str
    document_id: uuid.UUID


class WebCrawler:
    def __init__(
        self,
        client: httpx.AsyncClient,
        *,
        max_pages: int,
        max_depth: int,
        delay_seconds: float,
        user_agent: str,
    ) -> None:
        self._client = client
        self._max_pages = max_pages
        self._max_depth = max_depth
        self._delay = delay_seconds
        self._user_agent = user_agent
        self._robots: RobotFileParser | None = None

    async def _load_robots(self, seed: str) -> None:
        parsed = urlparse(seed)
        robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
        parser = RobotFileParser()
        try:
            resp = await self._client.get(robots_url, timeout=15.0)
            parser.parse(resp.text.splitlines() if resp.status_code == 200 else [])
        except (httpx.HTTPError, ValueError):
            parser.parse([])  # no robots → allow all
        self._robots = parser

    def _allowed(self, url: str) -> bool:
        return self._robots is None or self._robots.can_fetch(self._user_agent, url)

    async def crawl(self, seed: str) -> AsyncIterator[CrawledPage]:
        """Async-generate CrawledPage for each qualifying page (BFS, bounded)."""
        seed = normalize_url(seed)
        await self._load_robots(seed)
        seen: set[str] = {seed}
        queue: list[tuple[str, int]] = [(seed, 0)]
        emitted = 0

        while queue and emitted < self._max_pages:
            url, depth = queue.pop(0)
            if not (self._allowed(url) and is_crawlable(url)):
                continue
            try:
                resp = await self._client.get(
                    url, headers={"User-Agent": self._user_agent}, timeout=20.0
                )
            except httpx.HTTPError as exc:
                logger.warning("web_crawl_fetch_failed", url=url, reason=str(exc))
                continue
            if resp.status_code != 200 or "html" not in resp.headers.get("content-type", ""):
                continue
            html = resp.text

            if depth < self._max_depth:
                for link in _extract_links(html, url):
                    if link not in seen and same_site(link, seed) and is_crawlable(link):
                        seen.add(link)
                        queue.append((link, depth + 1))

            page = extract_page(html, url)
            if page is None:
                continue
            title, text = page
            emitted += 1
            yield CrawledPage(
                url=url,
                title=title,
                text=text,
                content_hash=hashlib.sha256(text.encode("utf-8")).hexdigest(),
                document_id=web_document_id(url),
            )
            if self._delay > 0:
                await asyncio.sleep(self._delay)
