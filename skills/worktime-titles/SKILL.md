---
name: worktime-titles
description: >-
  Name the calls the worktime probe recorded as plain "meeting", using Zoom.
  Use when the user says "/worktime-titles", "title my meetings", "what were
  those meetings in worktime", or asks what a credited-time meeting was.
user-invocable: true
argument-hint: "[first_day] [last_day]  (default: last 31 days)"
---

# worktime-titles

The probe knows a call happened and how long it ran (the microphone), never
what it was. This skill fills in the title from Zoom. It never guesses: a call
that does not match exactly one Zoom meeting stays "meeting".

Needs the Zoom MCP with `zoom_list_my_meetings` (zoom-mcp-server 0.8.0 or
later). If the tool is not listed, say so and stop.

## Steps

1. Get the untitled calls:
   `python3 /Users/oliver/Documents/coding/worktime/bin/worktime-probe.py meeting_untitled [first] [last]`
   Each row is `{day, start, end, minutes}` in local time.
2. Call `zoom_list_my_meetings` once for the same range (it allows 31 days).
3. Match each untitled call, in this order:
   - **Hosted meetings** carry `start_time` (UTC). Convert to local. The call
     matches when the two spans overlap by at least half of the shorter one.
     Exactly one Zoom meeting must match.
   - **Attended meetings** carry only a `date`, no time. For each candidate on
     that day, read its note with `zoom_get_my_note_content(note_id)`; the
     last transcript item's `end_time` is the call's length. Match when the
     length is within 20% or 3 minutes of the recorded `minutes`, and no other
     untitled call that day fits the same note, and no other note fits the same
     call. Read transcripts in a subagent: they are long, and only the last
     `end_time` is needed.
   - Topic "Zoom Meeting" is Zoom's name for a call with no calendar title;
     use it as given.
4. For every unique match, run
   `python3 .../worktime-probe.py meeting_title <day> <HH:MM start> "<topic>"`.
   This also rebuilds that day's snapshot.
5. Report in one table: titled (day, time, title, how it matched) and left
   untitled (day, time, minutes, the candidates that tied).

## Rules

- No fallback guesses. Ambiguous or unmatched stays "meeting".
- Titles are written onto the existing record; never create or delete records.
- Customer chat content is not involved; transcripts are only read for length.
