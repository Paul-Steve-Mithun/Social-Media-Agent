import re
import hashlib
from typing import List, Dict, Any, Tuple
from difflib import SequenceMatcher
import logging

logger = logging.getLogger(__name__)


class NewsProcessor:
    """Service to process and deduplicate news articles."""
    
    def __init__(self):
        self.similarity_threshold = 0.8  # 80% similarity threshold for deduplication
        
    def normalize_text(self, text: str) -> str:
        """Normalize text for comparison by removing special characters and converting to lowercase."""
        if not text:
            return ""
        # Remove special characters, extra spaces, and convert to lowercase
        normalized = re.sub(r'[^\w\s]', '', text.lower())
        normalized = re.sub(r'\s+', ' ', normalized).strip()
        return normalized
    
    def calculate_similarity(self, text1: str, text2: str) -> float:
        """Calculate similarity between two texts using SequenceMatcher."""
        if not text1 or not text2:
            return 0.0
        
        normalized1 = self.normalize_text(text1)
        normalized2 = self.normalize_text(text2)
        
        if not normalized1 or not normalized2:
            return 0.0
            
        return SequenceMatcher(None, normalized1, normalized2).ratio()
    
    def generate_content_hash(self, title: str, description: str = "") -> str:
        """Generate a hash for content deduplication."""
        content = f"{title} {description}".strip()
        normalized = self.normalize_text(content)
        return hashlib.md5(normalized.encode()).hexdigest()
    
    def is_duplicate(self, article1: Dict[str, Any], article2: Dict[str, Any]) -> bool:
        """Check if two articles are duplicates based on title and content similarity."""
        title1 = article1.get("title", "")
        title2 = article2.get("title", "")
        desc1 = article1.get("description", "")
        desc2 = article2.get("description", "")
        
        # Check title similarity
        title_similarity = self.calculate_similarity(title1, title2)
        
        # Check content hash (exact match)
        hash1 = self.generate_content_hash(title1, desc1)
        hash2 = self.generate_content_hash(title2, desc2)
        
        # Consider duplicate if either exact hash match or high title similarity
        return hash1 == hash2 or title_similarity >= self.similarity_threshold
    
    def deduplicate_articles(self, articles: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Remove duplicate articles from a list."""
        if not articles:
            return []
        
        unique_articles = []
        seen_hashes = set()
        
        for article in articles:
            title = article.get("title", "")
            description = article.get("description", "")
            content_hash = self.generate_content_hash(title, description)
            
            # Skip if we've seen this exact content before
            if content_hash in seen_hashes:
                logger.debug(f"Skipping duplicate article: {title[:50]}...")
                continue
            
            # Check for similar articles
            is_duplicate = False
            for unique_article in unique_articles:
                if self.is_duplicate(article, unique_article):
                    logger.debug(f"Found similar article, skipping: {title[:50]}...")
                    is_duplicate = True
                    break
            
            if not is_duplicate:
                unique_articles.append(article)
                seen_hashes.add(content_hash)
        
        logger.info(f"Deduplication: {len(articles)} -> {len(unique_articles)} unique articles")
        return unique_articles
    
    def group_similar_articles(self, articles: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Group similar articles together and return the best representative from each group."""
        if not articles:
            return []
        
        groups = []
        
        for article in articles:
            added_to_group = False
            
            for group in groups:
                # Check if article is similar to any article in this group
                for group_article in group:
                    if self.is_duplicate(article, group_article):
                        group.append(article)
                        added_to_group = True
                        break
                
                if added_to_group:
                    break
            
            if not added_to_group:
                groups.append([article])
        
        # Select the best representative from each group
        representative_articles = []
        for group in groups:
            if not group:
                continue
                
            # Sort by source reliability and content length
            best_article = max(group, key=lambda x: (
                self._get_source_reliability_score(x.get("source", "")),
                len(x.get("description", "")),
                len(x.get("title", ""))
            ))
            
            # Add metadata about the group
            best_article["similar_articles_count"] = len(group) - 1
            best_article["similar_sources"] = list(set([a.get("source", "") for a in group if a.get("source")]))
            
            representative_articles.append(best_article)
        
        logger.info(f"Grouped {len(articles)} articles into {len(representative_articles)} groups")
        return representative_articles
    
    def _get_source_reliability_score(self, source: str) -> int:
        """Get reliability score for news sources (higher is better)."""
        if not source:
            return 0
        
        source_lower = source.lower()
        
        # Tier 1: Major news outlets
        tier1_sources = [
            "reuters", "ap news", "associated press", "bbc", "cnn", "nbc", "abc", "cbs",
            "wall street journal", "new york times", "washington post", "usa today",
            "bloomberg", "forbes", "techcrunch", "the verge", "ars technica"
        ]
        
        # Tier 2: Industry publications
        tier2_sources = [
            "engadget", "mashable", "wired", "gizmodo", "cnet", "zdnet", "pcmag",
            "venturebeat", "recode", "axios", "the information"
        ]
        
        # Tier 3: Regional/local news
        tier3_sources = [
            "mercury news", "reading eagle", "norfolk virginian-pilot", 
            "boulder daily camera", "st. paul pioneer press"
        ]
        
        for tier1 in tier1_sources:
            if tier1 in source_lower:
                return 3
        
        for tier2 in tier2_sources:
            if tier2 in source_lower:
                return 2
        
        for tier3 in tier3_sources:
            if tier3 in source_lower:
                return 1
        
        return 0
    
    def process_news_articles(self, articles: List[Dict[str, Any]], 
                            deduplicate: bool = True, 
                            group_similar: bool = True,
                            min_tier: int = 0) -> List[Dict[str, Any]]:
        """Main method to process news articles with deduplication, optional tier filtering, and grouping.

        min_tier: 0 (no filter), 1 (tier ≥1), 2 (tier ≥2), 3 (tier ≥3)
        """
        if not articles:
            return []
        
        processed_articles = articles.copy()
        
        if deduplicate:
            processed_articles = self.deduplicate_articles(processed_articles)
        
        # Apply source tier filter if requested
        try:
            required_tier = max(0, min(int(min_tier), 3))
        except Exception:
            required_tier = 0
        if required_tier > 0:
            processed_articles = [
                a for a in processed_articles
                if self._get_source_reliability_score(a.get("source", "")) >= required_tier
            ]
        
        if group_similar:
            processed_articles = self.group_similar_articles(processed_articles)
        
        # Sort by source reliability and recency
        processed_articles.sort(key=lambda x: (
            self._get_source_reliability_score(x.get("source", "")),
            len(x.get("description", ""))
        ), reverse=True)
        
        return processed_articles
    
    def extract_key_insights(self, articles: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Extract key insights from a list of articles."""
        if not articles:
            return {}
        
        # Count sources
        sources = [article.get("source", "") for article in articles if article.get("source")]
        source_counts = {}
        for source in sources:
            source_counts[source] = source_counts.get(source, 0) + 1
        
        # Extract common themes (simple keyword extraction)
        all_titles = [article.get("title", "") for article in articles]
        all_descriptions = [article.get("description", "") for article in articles]
        
        # Simple keyword frequency analysis
        all_text = " ".join(all_titles + all_descriptions).lower()
        words = re.findall(r'\b\w{4,}\b', all_text)
        
        # Filter out common words
        stop_words = {
            "this", "that", "with", "from", "they", "have", "been", "said", "will", "were",
            "news", "about", "said", "when", "where", "what", "how", "why", "could", "would"
        }
        
        word_freq = {}
        for word in words:
            if word not in stop_words and len(word) > 3:
                word_freq[word] = word_freq.get(word, 0) + 1
        
        # Get top keywords
        top_keywords = sorted(word_freq.items(), key=lambda x: x[1], reverse=True)[:10]
        
        return {
            "total_articles": len(articles),
            "unique_sources": len(set(sources)),
            "source_distribution": source_counts,
            "top_keywords": [{"word": word, "count": count} for word, count in top_keywords],
            "has_duplicates": len(articles) != len(set([self.generate_content_hash(a.get("title", ""), a.get("description", "")) for a in articles]))
        }
