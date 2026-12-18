#!/usr/bin/env python3
"""openvps-uptime-badge: turn a check history into an uptime badge.

Reads a history of up/down checks (one JSON object per line, or a JSON file
with a "samples" list), works out the uptime for a window, and writes a small
SVG badge plus an optional JSON summary.

Each sample covers the time until the next one, so the percentage reflects
time, not the number of checks. Exit code 1 when uptime is below the red
threshold or the service is down right now, so a cron job can notice.
"""

import argparse
import json
import os
import sys
from datetime import datetime, timezone

COLOR_GREEN = "#4c1"
COLOR_YELLOW = "#dfb317"
COLOR_RED = "#e05d44"
COLOR_LABEL = "#555"
COLOR_TEXT = "#fff"

# Rough advance widths for the 11px sans font used by flat badges.
NARROW = set("ilj.,:;'|!")
WIDE = set("mwMW@%")


def parse_iso(value):
    text = str(value).strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    parsed = datetime.fromisoformat(text)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.timestamp()


def text_width(text, size=11):
    total = 0.0
    for char in text:
        if char in NARROW:
            total += 3.2
        elif char in WIDE:
            total += 9.2
        elif char.isdigit():
            total += 6.6
        elif char == ".":
            total += 3.4
        else:
            total += 6.4
    return total * size / 11.0


def load_samples(path):
    try:
        with open(path, "r", encoding="utf-8") as handle:
            raw = handle.read()
    except OSError as exc:
        sys.stderr.write("openvps-uptime-badge: cannot read %s: %s\n"
                         % (path, exc.strerror))
        raise SystemExit(2)
    text = raw.strip()
    if not text:
        return []
    items = None
    if text.startswith("{"):
        try:
            data = json.loads(text)
        except ValueError:
            data = None
        if isinstance(data, dict) and isinstance(data.get("samples"), list):
            items = data["samples"]
        elif isinstance(data, dict) and "samples" not in data:
            items = [data]
    if items is None:
        items = []
        for number, line in enumerate(text.splitlines(), 1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            try:
                items.append(json.loads(line))
            except ValueError:
                sys.stderr.write("openvps-uptime-badge: skipping bad line %d\n" % number)
    samples = []
    for item in items:
        if not isinstance(item, dict) or "ts" not in item:
            continue
        if "ok" in item:
            ok = bool(item["ok"])
        elif "status" in item:
            ok = str(item["status"]).lower() in ("up", "ok", "true", "1")
        else:
            continue
        try:
            stamp = parse_iso(item["ts"])
        except ValueError:
            continue
        samples.append((stamp, ok))
    samples.sort(key=lambda pair: pair[0])
    return samples


def summarize(samples, window_days, now=None):
    if not samples:
        return {"samples": 0, "uptime_percent": None, "window_days": window_days,
                "total_seconds": 0, "up_seconds": 0, "down_seconds": 0,
                "incidents": 0, "longest_outage_seconds": 0,
                "current": None, "first": None, "last": None}
    now = now if now is not None else datetime.now(timezone.utc).timestamp()
    window_start = samples[-1][0] - window_days * 86400.0
    start = max(window_start, samples[0][0])
    up = 0.0
    down = 0.0
    incidents = 0
    longest = 0.0
    run = 0.0
    previous_ok = None
    for index in range(len(samples) - 1):
        stamp, ok = samples[index]
        if stamp < start:
            previous_ok = ok
            continue
        span = samples[index + 1][0] - stamp
        if span <= 0:
            continue
        if ok:
            up += span
            run = 0.0
        else:
            down += span
            run += span
            longest = max(longest, run)
            if previous_ok is not False:
                incidents += 1
        previous_ok = ok
    total = up + down
    percent = round(100.0 * up / total, 2) if total else None
    return {
        "samples": len(samples),
        "window_days": window_days,
        "window_start": datetime.fromtimestamp(start, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "total_seconds": int(total),
        "up_seconds": int(up),
        "down_seconds": int(down),
        "uptime_percent": percent,
        "incidents": incidents,
        "longest_outage_seconds": int(longest),
        "current": "up" if samples[-1][1] else "down",
        "first": datetime.fromtimestamp(samples[0][0], timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "last": datetime.fromtimestamp(samples[-1][0], timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }


def format_message(summary, decimals):
    percent = summary["uptime_percent"]
    if percent is None:
        return "no data"
    if percent >= 100 and summary["down_seconds"] == 0:
        return "100%"
    return ("%." + str(decimals) + "f%%") % percent


def pick_color(summary, green, yellow):
    if summary["current"] == "down":
        return COLOR_RED
    percent = summary["uptime_percent"]
    if percent is None:
        return COLOR_YELLOW
    if percent >= green:
        return COLOR_GREEN
    if percent >= yellow:
        return COLOR_YELLOW
    return COLOR_RED


def build_svg(label, message, color):
    height = 20
    label_width = int(round(text_width(label) + 10))
    message_width = int(round(text_width(message) + 10))
    total = label_width + message_width
    label_x = label_width * 5
    message_x = (label_width + message_width / 2.0) * 10
    title = "%s: %s" % (label, message)
    parts = []
    parts.append('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" '
                 'role="img" aria-label="%s">' % (total, height, escape(title)))
    parts.append("<title>%s</title>" % escape(title))
    parts.append('<linearGradient id="s" x2="0" y2="100%">'
                 '<stop offset="0" stop-color="#bbb" stop-opacity=".1"/>'
                 '<stop offset="1" stop-opacity=".1"/></linearGradient>')
    parts.append('<clipPath id="r"><rect width="%d" height="%d" rx="3" fill="#fff"/></clipPath>'
                 % (total, height))
    parts.append('<g clip-path="url(#r)">')
    parts.append('<rect width="%d" height="%d" fill="%s"/>' % (label_width, height, COLOR_LABEL))
    parts.append('<rect x="%d" width="%d" height="%d" fill="%s"/>'
                 % (label_width, message_width, height, color))
    parts.append('<rect width="%d" height="%d" fill="url(#s)"/>' % (total, height))
    parts.append("</g>")
    parts.append('<g fill="%s" text-anchor="middle" '
                 'font-family="DejaVu Sans,Verdana,Geneva,sans-serif" font-size="11">'
                 % COLOR_TEXT)
    parts.append('<text x="%d" y="14" fill="#010101" fill-opacity=".3">%s</text>'
                 % (label_x / 10.0, escape(label)))
    parts.append('<text x="%d" y="13">%s</text>' % (label_x / 10.0, escape(label)))
    parts.append('<text x="%d" y="14" fill="#010101" fill-opacity=".3">%s</text>'
                 % (message_x / 10.0, escape(message)))
    parts.append('<text x="%d" y="13">%s</text>' % (message_x / 10.0, escape(message)))
    parts.append("</g>")
    parts.append("</svg>")
    return "\n".join(parts) + "\n", label_width, message_width


def escape(text):
    return (str(text).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="openvps-uptime-badge",
        description="Build an SVG uptime badge from a check history.",
    )
    parser.add_argument("--history", default="checks.jsonl",
                        help="check history, JSON lines or a JSON file with samples (default: checks.jsonl)")
    parser.add_argument("--window-days", type=float, default=30.0,
                        help="how many days back to measure (default 30)")
    parser.add_argument("--label", default="uptime", help="badge label (default: uptime)")
    parser.add_argument("--output", default="badge.svg", help="SVG file to write (default: badge.svg)")
    parser.add_argument("--decimals", type=int, default=2, help="digits after the point (default 2)")
    parser.add_argument("--green", type=float, default=99.5,
                        help="uptime at or above this is green (default 99.5)")
    parser.add_argument("--yellow", type=float, default=98.0,
                        help="uptime at or above this is yellow (default 98)")
    parser.add_argument("--json", action="store_true", help="print the summary as JSON")
    opts = parser.parse_args(argv)

    samples = load_samples(opts.history)
    summary = summarize(samples, opts.window_days)
    message = format_message(summary, opts.decimals)
    color = pick_color(summary, opts.green, opts.yellow)
    svg, label_width, message_width = build_svg(opts.label, message, color)

    directory = os.path.dirname(os.path.abspath(opts.output))
    if directory and not os.path.isdir(directory):
        os.makedirs(directory, exist_ok=True)
    with open(opts.output, "w", encoding="utf-8") as handle:
        handle.write(svg)

    if opts.json:
        print(json.dumps({
            "history": opts.history,
            "output": opts.output,
            "label": opts.label,
            "message": message,
            "color": color,
            "width": label_width + message_width,
            "height": 20,
            "summary": summary,
        }, indent=2))
    else:
        print("%s: %s (%s)" % (opts.label, message, color))
        if summary["samples"] == 0:
            print("no samples in %s" % opts.history)
        else:
            print("%d sample%s, %d incident%s, longest outage %s, now %s"
                  % (summary["samples"], "" if summary["samples"] == 1 else "s",
                     summary["incidents"], "" if summary["incidents"] == 1 else "s",
                     format_duration(summary["longest_outage_seconds"]),
                     summary["current"]))
        print("wrote %s" % opts.output)

    if summary["current"] == "down":
        return 1
    percent = summary["uptime_percent"]
    if percent is not None and percent < opts.yellow:
        return 1
    return 0


def format_duration(seconds):
    if seconds <= 0:
        return "none"
    minutes, sec = divmod(int(seconds), 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        return "%dh%02dm" % (hours, minutes)
    if minutes:
        return "%dm%02ds" % (minutes, sec)
    return "%ds" % sec


if __name__ == "__main__":
    sys.exit(main())
