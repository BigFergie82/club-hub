"""iCalendar (RFC 5545) export for club events.

Events store only a start time, so every exported entry uses DEFAULT_DURATION.
Times are written in UTC so calendar apps show the same instant the app stores,
converted to each subscriber's own time zone.
"""
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

from .timeutils import as_utc

DEFAULT_DURATION = timedelta(hours=1)
PRODID = "-//ClubHub//Club events//EN"


def escape_text(value):
    """Escape a TEXT value (RFC 5545 §3.3.11)."""
    return (str(value).replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")
            .replace("\r\n", "\\n").replace("\r", "\\n").replace("\n", "\\n"))


def fold(line):
    """Fold a content line at 75 octets without splitting a UTF-8 character (§3.1)."""
    encoded = line.encode("utf-8")
    if len(encoded) <= 75:
        return line
    parts, current, limit = [], b"", 75
    for char in line:
        piece = char.encode("utf-8")
        if len(current) + len(piece) > limit:
            parts.append(current.decode("utf-8"))
            current, limit = b"", 74  # continuation lines start with a space
        current += piece
    parts.append(current.decode("utf-8"))
    return "\r\n ".join(parts)


def utc_stamp(value):
    return as_utc(value).strftime("%Y%m%dT%H%M%SZ")


def event_uid(event, host):
    return f"event-{event.id}@{host}"


def vevent(event, url, host, now):
    lines = [
        "BEGIN:VEVENT",
        f"UID:{event_uid(event, host)}",
        f"DTSTAMP:{utc_stamp(now)}",
        f"DTSTART:{utc_stamp(event.starts_at)}",
        f"DTEND:{utc_stamp(as_utc(event.starts_at) + DEFAULT_DURATION)}",
        f"SUMMARY:{escape_text(event.title)}",
        f"LOCATION:{escape_text(event.location)}",
        f"DESCRIPTION:{escape_text(event.description)}",
        f"URL:{url}",
        "END:VEVENT",
    ]
    return lines


def calendar(events, url_for_event, host, name=None, now=None):
    """Return a complete VCALENDAR document as a string with CRLF line endings."""
    now = now or datetime.now(timezone.utc)
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", f"PRODID:{PRODID}", "CALSCALE:GREGORIAN", "METHOD:PUBLISH"]
    if name:
        lines.append(f"X-WR-CALNAME:{escape_text(name)}")
    for event in events:
        lines.extend(vevent(event, url_for_event(event), host, now))
    lines.append("END:VCALENDAR")
    return "\r\n".join(fold(line) for line in lines) + "\r\n"


def google_calendar_link(event, url):
    """A Google Calendar 'add event' link. Nothing is sent until the member clicks it."""
    start = as_utc(event.starts_at)
    details = f"{event.description}\n\n{url}"
    return "https://calendar.google.com/calendar/render?" + urlencode({
        "action": "TEMPLATE",
        "text": event.title,
        "dates": f"{utc_stamp(start)}/{utc_stamp(start + DEFAULT_DURATION)}",
        "location": event.location,
        "details": details[:1500],
    })
