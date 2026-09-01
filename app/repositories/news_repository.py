from datetime import datetime, timedelta, timezone
import json
from typing import Any, Optional
from psycopg import Connection



def get_news_articles(
    conn: Connection,
    limit: int = 15,
    offset: int = 0,
    q: Optional[str] = None,
    ticker: Optional[str] = None,
    sentiment: Optional[str] = None,
    sector: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
) -> tuple[list[dict[str, Any]], int]:
    with conn.cursor() as cur:
        # Build dynamic WHERE clause
        conditions = []
        params: list[Any] = []

        if q and q.strip():
            query_str = f"%{q.strip()}%";
            conditions.append(
                """(
                    a.title ILIKE %s 
                    OR a.summary ILIKE %s 
                    OR a.content ILIKE %s
                    OR ait.ticker ILIKE %s
                    OR cp.company_name ILIKE %s
                    OR ait.reasoning ILIKE %s
                )"""
            )
            params.extend([query_str, query_str, query_str, query_str, query_str, query_str])

        if ticker and ticker.strip():
            conditions.append("lower(ait.ticker) = lower(%s)")
            params.append(ticker.strip())

        if sentiment and sentiment.strip() and sentiment.lower() != "all":
            sent = sentiment.strip().lower()
            # Map sentiment terms
            if sent in ("bullish", "positive"):
                conditions.append("lower(ait.impact_type) IN ('positive', 'bullish')")
            elif sent in ("bearish", "negative"):
                conditions.append("lower(ait.impact_type) IN ('negative', 'bearish')")
            elif sent in ("neutral",):
                conditions.append("lower(ait.impact_type) NOT IN ('positive', 'bullish', 'negative', 'bearish')")

        if sector and sector.strip() and sector.lower() != "all":
            conditions.append("cp.sector ILIKE %s")
            params.append(f"%{sector.strip()}%")

        if date_from and date_from.strip():
            conditions.append("COALESCE(a.published_at, a.scraped_at) >= %s::timestamptz")
            params.append(f"{date_from.strip()} 00:00:00+07:00")

        if date_to and date_to.strip():
            conditions.append("COALESCE(a.published_at, a.scraped_at) <= %s::timestamptz")
            params.append(f"{date_to.strip()} 23:59:59.999999+07:00")

        where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""

        # Query matching articles and aggregate tickers
        sql = f"""
            SELECT 
                a.id,
                COUNT(*) OVER() as full_count,
                s.name as source_name,
                a.url,
                a.title,
                a.summary,
                a.content,
                a.published_at,
                a.scraped_at,
                aia.id as analysis_id,
                aia.relevance,
                aia.confidence as analysis_confidence,
                aia.reasoning as analysis_reasoning,
                COALESCE(
                    json_agg(
                        json_build_object(
                            'id', ait.id,
                            'ticker', ait.ticker,
                            'name', COALESCE(cp.company_name, ait.ticker),
                            'sector', cp.sector,
                            'subsector', cp.subsector,
                            'impact_type', ait.impact_type,
                            'confidence', ait.confidence,
                            'reasoning', ait.reasoning,
                            'source', ait.source,
                            'has_network_node', (nn.id IS NOT NULL)
                        )
                    ) FILTER (WHERE ait.id IS NOT NULL),
                    '[]'::json
                ) as impacted_tickers
            FROM news_articles a
            JOIN news_sources s ON s.id = a.source_id
            LEFT JOIN article_impact_analysis aia ON aia.article_id = a.id
            LEFT JOIN article_impact_tickers ait ON ait.article_id = a.id
            LEFT JOIN company_profiles cp ON cp.ticker = ait.ticker
            LEFT JOIN network_nodes nn ON (nn.id = 'COMPANY:' || ait.ticker OR nn.label = ait.ticker)
            {where_clause}
            GROUP BY a.id, s.name, aia.id
            ORDER BY COALESCE(a.published_at, a.scraped_at) DESC
            LIMIT %s OFFSET %s;
        """
        exec_params = params + [limit, offset]
        cur.execute(sql, exec_params)
        rows = cur.fetchall()

        total_count = int(rows[0]["full_count"]) if rows else 0

        # If beyond offset but conditions exist, get accurate total count
        if not rows and offset > 0:
            count_sql = f"""
                SELECT COUNT(DISTINCT a.id) as total_count
                FROM news_articles a
                JOIN news_sources s ON s.id = a.source_id
                LEFT JOIN article_impact_tickers ait ON ait.article_id = a.id
                LEFT JOIN company_profiles cp ON cp.ticker = ait.ticker
                {where_clause};
            """
            cur.execute(count_sql, params)
            cnt_row = cur.fetchone()
            total_count = int(cnt_row["total_count"]) if cnt_row else 0

        articles = []
        for r in rows:
            raw_tickers = r["impacted_tickers"] or []
            if isinstance(raw_tickers, str):
                try:
                    raw_tickers = json.loads(raw_tickers)
                except Exception:
                    raw_tickers = []

            impacted_tickers = []
            for t in raw_tickers:
                sym = t.get("ticker", "").upper()
                imp_type = t.get("impact_type", "neutral").lower()
                sentiment_val = "bullish" if imp_type == "positive" else "bearish" if imp_type == "negative" else "neutral"

                impacted_tickers.append({
                    "ticker": sym,
                    "name": t.get("name") or sym,
                    "sector": t.get("sector"),
                    "subsector": t.get("subsector"),
                    "sentiment": sentiment_val,
                    "confidence": float(t.get("confidence") or 0),
                    "impactReason": t.get("reasoning") or "",
                    "source": t.get("source") or "ai",
                    "hasNetworkNode": bool(t.get("has_network_node")),
                })

            pub_dt = r["published_at"] or r["scraped_at"]
            if isinstance(pub_dt, datetime):
                if pub_dt.tzinfo is None:
                    pub_dt = pub_dt.replace(tzinfo=timezone.utc)
                pub_str = pub_dt.astimezone(timezone(timedelta(hours=7))).strftime("%d %b %Y, %H:%M WIB")
            else:
                pub_str = str(pub_dt or "")

            # Overall sentiment from impacted tickers
            if any(t["sentiment"] == "bullish" for t in impacted_tickers):
                overall_sentiment = "bullish"
            elif any(t["sentiment"] == "bearish" for t in impacted_tickers):
                overall_sentiment = "bearish"
            else:
                overall_sentiment = "neutral"

            articles.append({
                "id": str(r["id"]),
                "title": r["title"],
                "summary": r["summary"] or "",
                "content": r["content"] or "",
                "source": r["source_name"],
                "url": r["url"],
                "publishedAt": pub_str,
                "relevance": r["relevance"] or "relevant",
                "overallSentiment": overall_sentiment,
                "impactedTickers": impacted_tickers,
            })

        return articles, total_count


def get_available_sectors(conn: Connection) -> list[str]:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT DISTINCT cp.sector
            FROM article_impact_tickers ait
            JOIN company_profiles cp ON cp.ticker = ait.ticker
            WHERE cp.sector IS NOT NULL AND cp.sector != '-'
            ORDER BY cp.sector;
            """
        )
        return [r["sector"] for r in cur.fetchall()]


def latest_articles(conn: Connection, limit: int = 20) -> list[dict[str, Any]]:
    articles, _ = get_news_articles(conn, limit=limit)
    return articles
