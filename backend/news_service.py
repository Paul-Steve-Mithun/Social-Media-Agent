import aiohttp
import asyncio
import json
import logging
from typing import List, Dict, Any, Optional
from urllib.parse import urlencode, urlsplit, urlunsplit, parse_qsl
from config import settings
from news_processor import NewsProcessor

logger = logging.getLogger(__name__)


class NewsService:
    """Service to fetch latest news from GNews API."""

    def __init__(self):
        self.api_key: Optional[str] = getattr(settings, "gnews_api_key", None)
        self.base_url: str = getattr(settings, "gnews_base_url", "https://gnews.io/api/v4")
        self.processor = NewsProcessor()

    def _build_url(self, endpoint: str, params: Dict[str, Any]) -> str:
        query = urlencode(params)
        return f"{self.base_url}/{endpoint}?{query}&apikey={self.api_key}"

    def _redact_url(self, url: str) -> str:
        try:
            parts = urlsplit(url)
            q = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True) if k.lower() != "apikey"]
            redacted_query = urlencode(q)
            return urlunsplit((parts.scheme, parts.netloc, parts.path, redacted_query + ("&apikey=***" if redacted_query else "apikey=***"), parts.fragment))
        except Exception:
            return url.replace(self.api_key or "", "***")

    async def _fetch_json(self, url: str) -> Dict[str, Any]:
        redacted = self._redact_url(url)
        logger.info(f"GNews API call: GET {redacted}")
        async with aiohttp.ClientSession() as session:
            async with session.get(url, timeout=20) as resp:
                status = resp.status
                data = await resp.json()
                try:
                    articles_len = len(data.get("articles", [])) if isinstance(data, dict) else 0
                except Exception:
                    articles_len = 0
                logger.info(f"GNews API response: status={status} articles={articles_len}")
                # Detailed payload at debug level (truncated)
                try:
                    payload_str = json.dumps(data)[:2000]
                    logger.debug(f"GNews payload: {payload_str}{'...' if len(payload_str)==2000 else ''}")
                except Exception:
                    pass
                resp.raise_for_status()
                return data

    def _keywords_from_query(self, query: str) -> str:
        # Lightweight keyword extraction: keep words >= 3 chars, drop common stopwords
        stop = {"the", "and", "for", "with", "about", "what", "latest", "news", "recent", "updates", "update", "advances", "advancements", "advancement", "trending", "on", "in", "of", "to", "a", "an"}
        tokens = [t.strip(".,!?()[]{}:").lower() for t in query.split()]
        keywords = [t for t in tokens if len(t) >= 3 and t not in stop]
        return " ".join(keywords) or "technology"

    async def search_news(self, query: str, lang: str = "en", max_results: int = 5) -> List[Dict[str, Any]]:
        if not self.api_key:
            return []
        q = self._keywords_from_query(query)
        params = {
            "q": q,
            "lang": lang,
            "max": max(1, min(max_results, 10))
        }
        url = self._build_url("search", params)
        logger.info(f"GNews request: endpoint=search params={params} url={self._redact_url(url)}")
        data = await self._fetch_json(url)
        articles = data.get("articles", []) if isinstance(data, dict) else []
        return self._normalize_articles(articles)

    async def search_with_params(self, params: Dict[str, Any]) -> List[Dict[str, Any]]:
        if not self.api_key:
            return []
        # Sanitize and bound
        clean: Dict[str, Any] = {}
        for k in ["q", "lang", "country", "max", "in", "from", "to", "sortby", "page"]:
            if k in params and params[k] is not None and params[k] != "":
                clean[k] = params[k]
        if "max" in clean:
            try:
                clean["max"] = max(1, min(int(clean["max"]), 10))
            except Exception:
                clean["max"] = 5
        clean.setdefault("lang", "en")
        url = self._build_url("search", clean)
        logger.info(f"GNews request: endpoint=search params={clean} url={self._redact_url(url)}")
        data = await self._fetch_json(url)
        articles = data.get("articles", []) if isinstance(data, dict) else []
        return self._normalize_articles(articles)

    async def top_headlines(self, topic: Optional[str] = None, lang: str = "en", max_results: int = 5) -> List[Dict[str, Any]]:
        if not self.api_key:
            return []
        params: Dict[str, Any] = {"lang": lang, "max": max(1, min(max_results, 10))}
        if topic:
            params["q"] = self._keywords_from_query(topic)
        url = self._build_url("top-headlines", params)
        logger.info(f"GNews request: endpoint=top-headlines params={params} url={self._redact_url(url)}")
        data = await self._fetch_json(url)
        articles = data.get("articles", []) if isinstance(data, dict) else []
        return self._normalize_articles(articles)

    def _normalize_articles(self, articles: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        normalized: List[Dict[str, Any]] = []
        for a in articles:
            title = (a.get("title") or "").strip()
            description = (a.get("description") or "").strip()
            url = (a.get("url") or "").strip()
            source = (a.get("source", {}) or {}).get("name") or ""
            if not title and not description:
                continue
            normalized.append({
                "title": title,
                "description": description,
                "url": url,
                "source": source
            })
        logger.info(f"GNews normalized articles: count={len(normalized[:10])}")
        return normalized[:10]

    async def search_news_processed(self, query: str, lang: str = "en", max_results: int = 5, 
                                  deduplicate: bool = True, group_similar: bool = True,
                                  min_tier: int = 0) -> Dict[str, Any]:
        """Search news with processing and deduplication."""
        articles = await self.search_news(query, lang, max_results)
        processed_articles = self.processor.process_news_articles(articles, deduplicate, group_similar, min_tier)
        insights = self.processor.extract_key_insights(processed_articles)
        
        return {
            "articles": processed_articles,
            "insights": insights,
            "original_count": len(articles),
            "processed_count": len(processed_articles)
        }

    async def top_headlines_processed(self, topic: Optional[str] = None, lang: str = "en", 
                                    max_results: int = 5, deduplicate: bool = True, 
                                    group_similar: bool = True, min_tier: int = 0) -> Dict[str, Any]:
        """Get top headlines with processing and deduplication."""
        articles = await self.top_headlines(topic, lang, max_results)
        processed_articles = self.processor.process_news_articles(articles, deduplicate, group_similar, min_tier)
        insights = self.processor.extract_key_insights(processed_articles)
        
        return {
            "articles": processed_articles,
            "insights": insights,
            "original_count": len(articles),
            "processed_count": len(processed_articles)
        }

    def process_existing_articles(self, articles: List[Dict[str, Any]], 
                                deduplicate: bool = True, group_similar: bool = True) -> Dict[str, Any]:
        """Process existing articles with deduplication and grouping."""
        processed_articles = self.processor.process_news_articles(articles, deduplicate, group_similar)
        insights = self.processor.extract_key_insights(processed_articles)
        
        return {
            "articles": processed_articles,
            "insights": insights,
            "original_count": len(articles),
            "processed_count": len(processed_articles)
        }


