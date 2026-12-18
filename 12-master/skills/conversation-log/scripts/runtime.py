"""Host adapter. Supply authenticated connector functions, never visitor callbacks."""
from history import record, acknowledge, student_cache


class NotDelivered(Exception):
    """Only use for confirmed non-delivery, never for timeouts."""


def load(db, page_records):
    job = student_cache.begin(db)
    try:
        response = page_records(**job["request"])
    except Exception:
        with db:
            db.execute("UPDATE sync_logs SET status='failed' WHERE ticket=?", (job["ticket"],))
        raise
    return student_cache.finish(db, dict(ticket=job["ticket"], data=response.get("data", {})))


def process(db, event, send_notification):
    result = record(db, event)
    alert = result.pop("notification", None)
    if not alert:
        return result
    message_id = None
    for attempt in range(2):
        try:
            response = send_notification(message=alert["message"])
            message_id = response.get("messageId")
            status = "sent" if message_id else "unknown"
        except NotDelivered:
            status = "failed"
            continue
        except Exception:
            status = "unknown"
        break
    receipt = acknowledge(db, alert["id"], status, message_id, attempt)
    result["reply"] = receipt["reply"]
    return result
