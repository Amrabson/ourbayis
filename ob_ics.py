# -*- coding: utf-8 -*-
"""Calendar files (.ics, RFC 5545) and Google Calendar links, with no library.

Only all-day events: a simcha's date, and the day a guest means to buy a reserved gift. An all-day event has no time zone, so a
guest abroad sees it on the same date as a guest in Israel."""
from datetime import date, timedelta
from urllib.parse import urlencode


def _esc(text):
    """TEXT value: backslash, semicolon and comma escaped, new lines as \\n."""
    return (str(text or "").replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")
            .replace("\r\n", "\n").replace("\r", "\n").replace("\n", "\\n"))


def _fold(line):
    """Lines longer than 75 octets go on in a line that starts with a space, never inside a UTF-8 character."""
    raw = line.encode("utf-8")
    if len(raw) <= 75:
        return line
    parts, cur = [], b""
    for ch in line:
        b = ch.encode("utf-8")
        if len(cur) + len(b) > (75 if not parts else 74):
            parts.append(cur.decode("utf-8"))
            cur = b""
        cur += b
    parts.append(cur.decode("utf-8"))
    return "\r\n ".join(parts)


def event(uid, day, summary, description="", url="", alarm_hour=None, stamp=None):
    """One all-day VEVENT on `day` (a date). `alarm_hour`: a reminder at that hour of the day itself."""
    stamp = stamp or date.today()
    lines = ["BEGIN:VEVENT", "UID:" + uid, "DTSTAMP:" + stamp.strftime("%Y%m%d") + "T000000Z",
             "DTSTART;VALUE=DATE:" + day.strftime("%Y%m%d"),
             "DTEND;VALUE=DATE:" + (day + timedelta(days=1)).strftime("%Y%m%d"),
             "SUMMARY:" + _esc(summary), "TRANSP:TRANSPARENT"]
    if description:
        lines.append("DESCRIPTION:" + _esc(description))
    if url:
        lines.append("URL:" + url)
    if alarm_hour is not None:
        lines += ["BEGIN:VALARM", "ACTION:DISPLAY", "DESCRIPTION:" + _esc(summary),
                  "TRIGGER:PT%dH" % alarm_hour, "END:VALARM"]
    lines.append("END:VEVENT")
    return lines


def calendar(events, name="OurBayis"):
    """The whole file, from the lists `event` returns."""
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//OurBayis//Calendar//EN", "CALSCALE:GREGORIAN",
             "METHOD:PUBLISH", "X-WR-CALNAME:" + _esc(name)]
    for ev in events:
        lines += ev
    lines.append("END:VCALENDAR")
    return "\r\n".join(_fold(l) for l in lines) + "\r\n"


def google_link(day, summary, description=""):
    """Google Calendar's "add this event" page, filled in. Nothing is sent until the person presses Save there."""
    q = dict(action="TEMPLATE", text=summary,
             dates=day.strftime("%Y%m%d") + "/" + (day + timedelta(days=1)).strftime("%Y%m%d"))
    if description:
        q["details"] = description
    return "https://calendar.google.com/calendar/render?" + urlencode(q)
