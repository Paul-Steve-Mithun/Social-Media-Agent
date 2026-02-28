from fastapi import APIRouter, HTTPException, Query, Depends
from typing import List, Dict, Any, Optional
import logging
from news_service import NewsService
from dependencies import get_current_user

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/news", tags=["news"])

# Initialize news service
news_service = NewsService()


@router.get("/search")
async def search_news(
    query: str = Query(..., description="Search query for news"),
    lang: str = Query("en", description="Language code"),
    max_results: int = Query(5, description="Maximum number of results", ge=1, le=10),
    deduplicate: bool = Query(True, description="Remove duplicate articles"),
    group_similar: bool = Query(True, description="Group similar articles"),
    min_tier: int = Query(0, description="Minimum source tier (0-3)"),
    current_user: dict = Depends(get_current_user)
):
    """Search for news articles with optional deduplication and grouping."""
    try:
        result = await news_service.search_news_processed(
            query=query,
            lang=lang,
            max_results=max_results,
            deduplicate=deduplicate,
            group_similar=group_similar,
            min_tier=min_tier
        )
        return {
            "success": True,
            "data": result
        }
    except Exception as e:
        logger.error(f"Error searching news: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to search news")


@router.get("/headlines")
async def get_headlines(
    topic: Optional[str] = Query(None, description="Topic for headlines"),
    lang: str = Query("en", description="Language code"),
    max_results: int = Query(5, description="Maximum number of results", ge=1, le=10),
    deduplicate: bool = Query(True, description="Remove duplicate articles"),
    group_similar: bool = Query(True, description="Group similar articles"),
    min_tier: int = Query(0, description="Minimum source tier (0-3)"),
    current_user: dict = Depends(get_current_user)
):
    """Get top headlines with optional deduplication and grouping."""
    try:
        result = await news_service.top_headlines_processed(
            topic=topic,
            lang=lang,
            max_results=max_results,
            deduplicate=deduplicate,
            group_similar=group_similar,
            min_tier=min_tier
        )
        return {
            "success": True,
            "data": result
        }
    except Exception as e:
        logger.error(f"Error getting headlines: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to get headlines")


@router.post("/process")
async def process_articles(
    articles: List[Dict[str, Any]],
    deduplicate: bool = Query(True, description="Remove duplicate articles"),
    group_similar: bool = Query(True, description="Group similar articles"),
    current_user: dict = Depends(get_current_user)
):
    """Process existing articles with deduplication and grouping."""
    try:
        result = news_service.process_existing_articles(
            articles=articles,
            deduplicate=deduplicate,
            group_similar=group_similar
        )
        return {
            "success": True,
            "data": result
        }
    except Exception as e:
        logger.error(f"Error processing articles: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to process articles")


@router.get("/insights")
async def get_news_insights(
    query: str = Query(..., description="Search query for news"),
    lang: str = Query("en", description="Language code"),
    max_results: int = Query(10, description="Maximum number of results", ge=1, le=20),
    current_user: dict = Depends(get_current_user)
):
    """Get insights from news articles without returning the full articles."""
    try:
        result = await news_service.search_news_processed(
            query=query,
            lang=lang,
            max_results=max_results,
            deduplicate=True,
            group_similar=True
        )
        
        # Return only insights, not the full articles
        return {
            "success": True,
            "data": {
                "insights": result["insights"],
                "article_count": result["processed_count"]
            }
        }
    except Exception as e:
        logger.error(f"Error getting news insights: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to get news insights")
