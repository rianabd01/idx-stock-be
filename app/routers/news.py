from typing import Optional

from fastapi import APIRouter, Query

from app.core.db import get_connection
from app.repositories.news_repository import get_available_sectors, get_news_articles

router = APIRouter(prefix="/news", tags=["news"])


@router.get("/articles")
def get_articles_feed(
    limit: int = Query(default=15, ge=1, le=100),
    cursor: Optional[str] = Query(default=None),
    offset: int = Query(default=0, ge=0),
    q: Optional[str] = Query(default=None),
    ticker: Optional[str] = Query(default=None),
    sentiment: Optional[str] = Query(default=None),
    sector: Optional[str] = Query(default=None),
    relevance: Optional[str] = Query(default=None),
    date_from: Optional[str] = Query(default=None),
    date_to: Optional[str] = Query(default=None),
):
    with get_connection() as conn:
        articles, total, next_cursor = get_news_articles(
            conn,
            limit=limit,
            cursor=cursor,
            offset=offset,
            q=q,
            ticker=ticker,
            sentiment=sentiment,
            sector=sector,
            relevance=relevance,
            date_from=date_from,
            date_to=date_to,
        )
        available_sectors = get_available_sectors(conn)
        has_more = (
            bool(next_cursor)
            if cursor is not None
            else ((offset + len(articles)) < total)
        )
        return {
            "ok": True,
            "total": total,
            "limit": limit,
            "offset": offset,
            "cursor": cursor,
            "next_cursor": next_cursor,
            "has_more": has_more,
            "sectors": available_sectors,
            "articles": articles,
        }


@router.get("/latest")
def get_latest_news(limit: int = Query(default=20, ge=1, le=100)):
    with get_connection() as conn:
        articles, _, _ = get_news_articles(conn, limit=limit)
        return articles
