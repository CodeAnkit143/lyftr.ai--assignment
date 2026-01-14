import time
from typing import Optional, Dict, List, Any
from models import get_connection


def insert_message(message_id: str, from_msisdn: str, to_msisdn: str, ts: str, text: Optional[str]):
    conn = get_connection()
    cursor = conn.cursor()
    created_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

    try:
        cursor.execute("""
            INSERT INTO messages (message_id, from_msisdn, to_msisdn, ts, text, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (message_id, from_msisdn, to_msisdn, ts, text, created_at))
        conn.commit()
    except Exception:
        # Duplicate key or other error - handled gracefully
        pass
    finally:
        conn.close()


def message_exists(message_id: str) -> bool:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT 1 FROM messages WHERE message_id = ?", (message_id,))
    result = cursor.fetchone()
    conn.close()
    return result is not None


def get_messages(
        limit: int = 50,
        offset: int = 0,
        from_filter: Optional[str] = None,
        since: Optional[str] = None,
        query: Optional[str] = None
) -> Dict[str, Any]:
    conn = get_connection()
    cursor = conn.cursor()

    # Build query
    where_clauses = []
    params = []

    if from_filter:
        where_clauses.append("from_msisdn = ?")
        params.append(from_filter)

    if since:
        where_clauses.append("ts >= ?")
        params.append(since)

    if query:
        where_clauses.append("text LIKE ?")
        params.append(f"%{query}%")

    where_sql = " AND ".join(where_clauses) if where_clauses else "1=1"

    # Get total count
    count_query = f"SELECT COUNT(*) FROM messages WHERE {where_sql}"
    cursor.execute(count_query, params)
    total = cursor.fetchone()[0]

    # Get data
    data_query = f"""
        SELECT message_id, from_msisdn as "from", to_msisdn as "to", ts, text
        FROM messages
        WHERE {where_sql}
        ORDER BY ts ASC, message_id ASC
        LIMIT ? OFFSET ?
    """
    cursor.execute(data_query, params + [limit, offset])
    rows = cursor.fetchall()

    data = []
    for row in rows:
        data.append({
            "message_id": row["message_id"],
            "from": row["from"],
            "to": row["to"],
            "ts": row["ts"],
            "text": row["text"]
        })

    conn.close()

    return {
        "data": data,
        "total": total,
        "limit": limit,
        "offset": offset
    }


def get_stats() -> Dict[str, Any]:
    conn = get_connection()
    cursor = conn.cursor()

    # Total messages
    cursor.execute("SELECT COUNT(*) FROM messages")
    total_messages = cursor.fetchone()[0]

    # Senders count
    cursor.execute("SELECT COUNT(DISTINCT from_msisdn) FROM messages")
    senders_count = cursor.fetchone()[0]

    # Messages per sender (top 10)
    cursor.execute("""
        SELECT from_msisdn, COUNT(*) as count
        FROM messages
        GROUP BY from_msisdn
        ORDER BY count DESC
        LIMIT 10
    """)
    messages_per_sender = []
    for row in cursor.fetchall():
        messages_per_sender.append({
            "from": row[0],
            "count": row[1]
        })

    # First and last message timestamps
    cursor.execute("SELECT MIN(ts), MAX(ts) FROM messages")
    result = cursor.fetchone()
    first_message_ts = result[0]
    last_message_ts = result[1]

    conn.close()

    return {
        "total_messages": total_messages,
        "senders_count": senders_count,
        "messages_per_sender": messages_per_sender,
        "first_message_ts": first_message_ts,
        "last_message_ts": last_message_ts
    }