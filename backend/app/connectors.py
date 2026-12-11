"""Live ingestion connectors for Reddit, Hacker News, RSS/Atom, and manual capture."""

from __future__ import annotations

import html
import re
from datetime import datetime, timezone
from typing import Any
from urllib.parse import quote_plus

import feedparser
import httpx

USER_AGENT = "pagent-PrivateAgent/1.0 (+https://github.com/pagent)"
TAG_RE = re.compile(r"<[^>]+>")
WHITESPACE_RE = re.compile(r"\s+")


def clean_html(text: str | None) -> str:
    """Strip HTML tags and normalize whitespace."""
    if not text:
        return ""
    unescaped = html.unescape(text)
    stripped = TAG_RE.sub(" ", unescaped)
    return WHITESPACE_RE.sub(" ", stripped).strip()


def parse_reddit_payload(payload: dict[str, Any], subreddit: str) -> list[dict[str, Any]]:
    """Parse Reddit hot.json response payload into normalized conversation dicts."""
    items: list[dict[str, Any]] = []
    children = payload.get("data", {}).get("children", [])
    for child in children:
        post = child.get("data") or {}
        if post.get("stickied"):
            continue
        post_id = str(post.get("id") or "")
        title = clean_html(post.get("title"))
        selftext = clean_html(post.get("selftext"))
        permalink = post.get("permalink") or ""
        url = f"https://www.reddit.com{permalink}" if permalink else post.get("url")
        author = post.get("author") or "unknown"
        if author in ("[deleted]", "AutoModerator"):
            author = None
        created_utc = post.get("created_utc")
        published_at = (
            datetime.fromtimestamp(float(created_utc), tz=timezone.utc).isoformat()
            if created_utc
            else None
        )
        content = selftext or f"[r/{subreddit}] {title}"
        items.append(
            {
                "external_id": f"reddit:{post_id}" if post_id else None,
                "platform": "reddit",
                "title": title,
                "content": content[:2500],
                "url": url,
                "author_name": author,
                "author_handle": f"u/{author}" if author else None,
                "score": int(post.get("score") or 0),
                "published_at": published_at,
                "source_label": f"r/{subreddit}",
            }
        )
    return items


def parse_hn_payload(payload: dict[str, Any], query: str) -> list[dict[str, Any]]:
    """Parse HN Algolia search payload into normalized conversation dicts."""
    items: list[dict[str, Any]] = []
    for hit in payload.get("hits", []):
        obj_id = str(hit.get("objectID") or "")
        title = clean_html(hit.get("title") or hit.get("story_title") or "")
        body = clean_html(hit.get("story_text") or hit.get("comment_text") or "")
        url = hit.get("url") or (f"https://news.ycombinator.com/item?id={obj_id}" if obj_id else None)
        author = hit.get("author") or None
        content = body or f"[HN: {query}] {title}"
        if not title and not content:
            continue
        items.append(
            {
                "external_id": f"hn:{obj_id}" if obj_id else None,
                "platform": "hn",
                "title": title or content[:100],
                "content": content[:2500],
                "url": url,
                "author_name": author,
                "author_handle": author,
                "score": int(hit.get("points") or 0),
                "published_at": hit.get("created_at"),
                "source_label": f"HN:{query}",
            }
        )
    return items


def parse_rss_feed(raw_xml: str, feed_url: str, limit: int = 8) -> list[dict[str, Any]]:
    """Parse RSS/Atom XML string using feedparser into normalized conversation dicts."""
    parsed = feedparser.parse(raw_xml)
    feed_title = clean_html(getattr(parsed.feed, "title", "") or feed_url)
    items: list[dict[str, Any]] = []
    for entry in parsed.entries[:limit]:
        entry_id = entry.get("id") or entry.get("link") or entry.get("title") or ""
        title = clean_html(entry.get("title"))
        summary = clean_html(entry.get("summary") or entry.get("description") or "")
        if not summary and entry.get("content"):
            summary = clean_html(entry["content"][0].get("value"))
        author = clean_html(entry.get("author")) or None
        link = entry.get("link") or feed_url
        content = summary or f"[{feed_title}] {title}"
        if not title and not content:
            continue
        items.append(
            {
                "external_id": f"rss:{entry_id[:180]}" if entry_id else None,
                "platform": "rss",
                "title": title or feed_title,
                "content": content[:2500],
                "url": link,
                "author_name": author,
                "author_handle": author,
                "score": 0,
                "published_at": entry.get("published") or entry.get("updated"),
                "source_label": feed_title,
            }
        )
    return items


def normalize_manual_post(
    platform: str,
    content: str,
    url: str | None = None,
    author_name: str | None = None,
    author_handle: str | None = None,
    title: str | None = None,
) -> dict[str, Any]:
    """Normalize a manually captured LinkedIn/X/other post."""
    clean_platform = (platform or "other").strip().lower()
    if clean_platform not in ("reddit", "hn", "rss", "github", "news", "devto", "arxiv", "linkedin", "x", "other"):
        clean_platform = "other"
    clean_content = content.strip()
    derived_title = (title or "").strip()
    if not derived_title:
        first_line = clean_content.splitlines()[0].strip() if clean_content else ""
        derived_title = (first_line[:90] + "...") if len(first_line) > 90 else first_line
    handle = (author_handle or "").strip() or None
    name = (author_name or "").strip() or handle
    return {
        "external_id": f"manual:{clean_platform}:{abs(hash((url or '', clean_content[:120])))}",
        "platform": clean_platform,
        "title": derived_title or f"{clean_platform.capitalize()} Post",
        "content": clean_content[:4000],
        "url": url.strip() if url else None,
        "author_name": name,
        "author_handle": handle,
        "score": 0,
        "published_at": datetime.now(timezone.utc).isoformat(),
    }


async def fetch_reddit_subreddit(
    client: httpx.AsyncClient, subreddit: str, limit: int = 8
) -> list[dict[str, Any]]:
    sub = subreddit.strip().lstrip("r/")
    if not sub:
        return []
    url = f"https://www.reddit.com/r/{sub}/hot.json?limit={limit}"
    resp = await client.get(url, headers={"User-Agent": USER_AGENT})
    resp.raise_for_status()
    return parse_reddit_payload(resp.json(), sub)


async def fetch_hn_query(
    client: httpx.AsyncClient, query: str, limit: int = 8
) -> list[dict[str, Any]]:
    q = query.strip()
    if not q:
        return []
    url = f"https://hn.algolia.com/api/v1/search?query={quote_plus(q)}&tags=story&hitsPerPage={limit}"
    resp = await client.get(url, headers={"User-Agent": USER_AGENT})
    resp.raise_for_status()
    return parse_hn_payload(resp.json(), q)


async def fetch_rss_feed(
    client: httpx.AsyncClient, feed_url: str, limit: int = 8
) -> list[dict[str, Any]]:
    url = feed_url.strip()
    if not url:
        return []
    resp = await client.get(url, headers={"User-Agent": USER_AGENT}, follow_redirects=True)
    resp.raise_for_status()
    return parse_rss_feed(resp.text, url, limit=limit)


def parse_github_payload(payload: dict[str, Any], query: str) -> list[dict[str, Any]]:
    """Parse GitHub search/repositories response into normalized conversation dicts."""
    items: list[dict[str, Any]] = []
    for repo in payload.get("items", []):
        repo_id = str(repo.get("id") or "")
        full_name = repo.get("full_name") or repo.get("name") or ""
        desc = clean_html(repo.get("description") or "")
        topics = [str(t) for t in (repo.get("topics") or [])[:5]]
        lang = repo.get("language") or ""
        owner = repo.get("owner") or {}
        author = owner.get("login") or None
        stars = int(repo.get("stargazers_count") or 0)
        content_parts = [p for p in [desc, f"Language: {lang}" if lang else "", f"Topics: {', '.join(topics)}" if topics else ""] if p]
        content = " | ".join(content_parts) or f"[GitHub: {query}] {full_name}"
        items.append(
            {
                "external_id": f"github:{repo_id}" if repo_id else None,
                "platform": "github",
                "title": full_name or f"GitHub Repo ({query})",
                "content": content[:2500],
                "url": repo.get("html_url"),
                "author_name": author,
                "author_handle": f"@{author}" if author else None,
                "profile_url": owner.get("html_url"),
                "score": stars,
                "published_at": repo.get("updated_at") or repo.get("created_at"),
                "source_label": f"GitHub:{query}",
            }
        )
    return items


async def fetch_github_repos(
    client: httpx.AsyncClient,
    query: str,
    limit: int = 6,
    token: str | None = None,
) -> list[dict[str, Any]]:
    q = query.strip()
    if not q:
        return []
    url = f"https://api.github.com/search/repositories?q={quote_plus(q)}&sort=updated&per_page={limit}"
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "application/vnd.github+json",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    resp = await client.get(url, headers=headers)
    resp.raise_for_status()
    return parse_github_payload(resp.json(), q)


def derive_search_queries(profile: dict[str, Any], max_queries: int = 4) -> list[str]:
    """Derive personalized search queries from profile queries, interests, skills, and role."""
    candidates: list[str] = []
    for key in ("hn_queries", "interests", "skills"):
        for val in profile.get(key) or []:
            s = str(val).strip()
            if s and s.lower() not in {c.lower() for c in candidates}:
                candidates.append(s)
    role = str(profile.get("role") or "").strip()
    if role and len(candidates) < max_queries:
        role_term = role.split("—")[0].split("&")[0].strip()
        if role_term and role_term.lower() not in {c.lower() for c in candidates}:
            candidates.append(role_term)
    if not candidates:
        candidates = ["AI agents", "developer tools"]
    return candidates[:max_queries]


def derive_devto_tags(profile: dict[str, Any], max_tags: int = 3) -> list[str]:
    """Derive clean Dev.to tag slugs from profile skills and interests."""
    tags: list[str] = []
    for raw in [*(profile.get("skills") or []), *(profile.get("interests") or [])]:
        slug = re.sub(r"[^a-z0-9]", "", str(raw).lower())
        if 2 <= len(slug) <= 20 and slug not in tags:
            tags.append(slug)
    return tags[:max_tags] or ["ai", "python"]


def parse_google_news_feed(raw_xml: str, query: str, limit: int = 6) -> list[dict[str, Any]]:
    """Parse Google News RSS XML into normalized conversation dicts (platform='news')."""
    parsed = feedparser.parse(raw_xml)
    items: list[dict[str, Any]] = []
    for entry in parsed.entries[:limit]:
        entry_id = entry.get("id") or entry.get("link") or entry.get("title") or ""
        title = clean_html(entry.get("title"))
        summary = clean_html(entry.get("summary") or entry.get("description") or "")
        source_obj = entry.get("source")
        source_title = clean_html(source_obj.get("title") if isinstance(source_obj, dict) else getattr(source_obj, "title", "")) or None
        link = entry.get("link")
        content = summary or f"[Google News: {query}] {title}"
        if not title and not content:
            continue
        items.append(
            {
                "external_id": f"news:{entry_id[:180]}" if entry_id else None,
                "platform": "news",
                "title": title or f"News: {query}",
                "content": content[:2500],
                "url": link,
                "author_name": source_title or "Google News",
                "author_handle": source_title,
                "score": 0,
                "published_at": entry.get("published") or entry.get("updated"),
                "source_label": f"News:{query}",
            }
        )
    return items


async def fetch_google_news(
    client: httpx.AsyncClient, query: str, limit: int = 6
) -> list[dict[str, Any]]:
    q = query.strip()
    if not q:
        return []
    url = f"https://news.google.com/rss/search?q={quote_plus(q)}&hl=en-US&gl=US&ceid=US:en"
    resp = await client.get(url, headers={"User-Agent": USER_AGENT}, follow_redirects=True)
    resp.raise_for_status()
    return parse_google_news_feed(resp.text, q, limit=limit)


def parse_devto_payload(payload: list[dict[str, Any]], tag: str) -> list[dict[str, Any]]:
    """Parse Dev.to /api/articles JSON list into normalized conversation dicts (platform='devto')."""
    items: list[dict[str, Any]] = []
    for art in payload:
        art_id = str(art.get("id") or "")
        title = clean_html(art.get("title"))
        desc = clean_html(art.get("description") or "")
        tags = [str(t) for t in (art.get("tag_list") or [])[:5]]
        user = art.get("user") or {}
        author = user.get("name") or user.get("username") or None
        handle = user.get("username") or None
        content = desc or (f"Tags: {', '.join(tags)} — {title}" if tags else title)
        if not title and not content:
            continue
        items.append(
            {
                "external_id": f"devto:{art_id}" if art_id else None,
                "platform": "devto",
                "title": title,
                "content": content[:2500],
                "url": art.get("url"),
                "author_name": author,
                "author_handle": f"@{handle}" if handle else None,
                "score": int(art.get("public_reactions_count") or art.get("positive_reactions_count") or 0),
                "published_at": art.get("published_at"),
                "source_label": f"dev.to/{tag}",
            }
        )
    return items


async def fetch_devto_articles(
    client: httpx.AsyncClient, tag: str, limit: int = 6
) -> list[dict[str, Any]]:
    t = re.sub(r"[^a-z0-9]", "", tag.strip().lower())
    if not t:
        return []
    url = f"https://dev.to/api/articles?tag={quote_plus(t)}&per_page={limit}"
    resp = await client.get(url, headers={"User-Agent": USER_AGENT})
    resp.raise_for_status()
    data = resp.json()
    if not isinstance(data, list):
        return []
    return parse_devto_payload(data, t)


def parse_arxiv_feed(raw_xml: str, query: str, limit: int = 5) -> list[dict[str, Any]]:
    """Parse arXiv Atom XML into normalized conversation dicts (platform='arxiv')."""
    parsed = feedparser.parse(raw_xml)
    items: list[dict[str, Any]] = []
    for entry in parsed.entries[:limit]:
        entry_id = entry.get("id") or entry.get("link") or entry.get("title") or ""
        title = clean_html(entry.get("title"))
        summary = clean_html(entry.get("summary") or "")
        author = clean_html(entry.get("author")) or None
        link = entry.get("link")
        if not title and not summary:
            continue
        items.append(
            {
                "external_id": f"arxiv:{entry_id[:180]}" if entry_id else None,
                "platform": "arxiv",
                "title": title or f"arXiv: {query}",
                "content": (summary or title)[:2500],
                "url": link,
                "author_name": author,
                "author_handle": author,
                "score": 0,
                "published_at": entry.get("published") or entry.get("updated"),
                "source_label": f"arXiv:{query}",
            }
        )
    return items


async def fetch_arxiv_papers(
    client: httpx.AsyncClient, query: str, limit: int = 5
) -> list[dict[str, Any]]:
    q = query.strip()
    if not q:
        return []
    url = f"https://export.arxiv.org/api/query?search_query=all:{quote_plus(q)}&max_results={limit}"
    resp = await client.get(url, headers={"User-Agent": USER_AGENT}, follow_redirects=True)
    resp.raise_for_status()
    return parse_arxiv_feed(resp.text, q, limit=limit)


def parse_gnews_payload(payload: dict[str, Any], query: str) -> list[dict[str, Any]]:
    """Parse GNews.io JSON response into normalized conversation dicts (platform='news')."""
    items: list[dict[str, Any]] = []
    for art in payload.get("articles", []):
        title = clean_html(art.get("title"))
        desc = clean_html(art.get("description") or art.get("content") or "")
        url = art.get("url")
        source_name = (art.get("source") or {}).get("name") or "GNews"
        if not title and not desc:
            continue
        items.append(
            {
                "external_id": f"gnews:{url[:180]}" if url else None,
                "platform": "news",
                "title": title,
                "content": (desc or title)[:2500],
                "url": url,
                "author_name": source_name,
                "author_handle": source_name,
                "score": 0,
                "published_at": art.get("publishedAt"),
                "source_label": f"GNews:{query}",
            }
        )
    return items


async def fetch_gnews(
    client: httpx.AsyncClient, query: str, api_key: str, limit: int = 5
) -> list[dict[str, Any]]:
    q = query.strip()
    if not q or not api_key:
        return []
    url = f"https://gnews.io/api/v4/search?q={quote_plus(q)}&lang=en&max={limit}&apikey={quote_plus(api_key)}"
    resp = await client.get(url, headers={"User-Agent": USER_AGENT})
    resp.raise_for_status()
    return parse_gnews_payload(resp.json(), q)
