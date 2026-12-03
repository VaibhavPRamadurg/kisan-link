"""Deterministic, safe notification templates for core Kisan Link events."""

from typing import Any


def render_notification_template(
    event_type: str,
    context: dict[str, Any],
) -> tuple[str, str]:
    """Render `(title, body)` for a known notification event type."""
    if event_type == "listing.moderated":
        listing_title = str(context.get("listing_title", "Your produce listing"))
        new_status = str(context.get("moderation_status", "updated"))
        reason = context.get("reason")
        title = f"Listing review update: {listing_title}"[:160]
        body = f'Your listing "{listing_title}" was updated to status "{new_status}".'
        if reason:
            body += f" Admin note: {reason}"
        return title, body

    if event_type == "order.confirmed":
        order_ref = str(context.get("order_id", ""))[:8]
        title = f"Order #{order_ref} confirmed (simulated payment)"[:160]
        body = (
            f"Order #{order_ref} has been confirmed via simulated payment. "
            "No real money was charged."
        )
        return title, body

    if event_type == "order.status_updated":
        order_ref = str(context.get("order_id", ""))[:8]
        status = str(context.get("status", "updated"))
        title = f"Order #{order_ref} status: {status}"[:160]
        body = f"Order #{order_ref} has moved to status '{status}'."
        return title, body

    if event_type == "delivery.assigned":
        order_ref = str(context.get("order_id", ""))[:8]
        batch_code = str(context.get("batch_code", "scheduled batch"))
        title = f"Shared delivery assigned for order #{order_ref}"[:160]
        body = f"Order #{order_ref} was assigned to shared-delivery batch {batch_code}."
        return title, body

    if event_type == "delivery.dispatched":
        order_ref = str(context.get("order_id", ""))[:8]
        batch_code = str(context.get("batch_code", "shared batch"))
        title = f"Order #{order_ref} dispatched ({batch_code})"[:160]
        body = f"Shared-delivery batch {batch_code} containing order #{order_ref} is dispatched."
        return title, body

    fallback_title = str(context.get("title", f"Kisan Link update ({event_type})"))[:160]
    fallback_body = str(context.get("body", "You have a new update on Kisan Link."))
    return fallback_title, fallback_body
