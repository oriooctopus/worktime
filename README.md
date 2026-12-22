# worktime

Reconstructs when you were actually working, by fusing signals that each miss
something on their own: Claude Code prompts, observed calls, and classified
browsing.

The problem it solves: a meeting produces no prompts, and reviewing a pull
request for twenty minutes produces neither prompts nor a call. To a
prompt-only probe both look identical to lunch.

## Philosophy

**Precise, but effortless.** The count should be right to the minute and cost
you nothing to produce. Nearly everything is observed rather than entered: the
prompts you send, the app in front while your hand is on the machine, the page
you reviewed, the microphone being open. You never start a timer.

**Go the extra mile on what can't be observed.** Some work leaves no trace: a
call that began as a DM, a corridor conversation, a phone call that just ended,
a stretch of reading. Each of those has a one-step fix that is easy *in the
moment*, because nobody corrects a day at 6pm from memory:

- a call prompts **Are you in a meeting?** and backdates the start by the
  minute it took to ask
- a meeting ending shows a 10-second **Keep tracking** panel instead of
  silently stopping
- **Link with Last Session** claims a gap you were actually working through
- **⌥W** logs time you already know the length of, placed in minutes that
  were really free
- **⌥⌘E** ends the day at the minute you mean
- **I am here** answers a false "away"

**Never guess in the generous direction.** When the tracker can't tell, it
asks you or counts less. Allow lists over exclude lists, a human declaration
over silence, and a missed minute you can add back over an invented one you'd
never notice.

**Make it customizable.** Every default here is a claim about one person's day,
not about work in general. Clone it, run the `worktime-setup` skill, and change
what counts as work, what counts as a break, and which apps count. Start with
`worktime-fit-survey` to see what will work on your machine at all.

## Layout

```
bin/    exporters plus the probe, menu bar app, and the two Claude Code hooks
        (prompt-count.py, worktime-approval.py) it depends on
skills/ worktime-setup (guided config), worktime-fit-survey (would it work
        for you at all), indicator-dot (current status)
tests/  pytest suites; run with `python3 -m pytest tests`
deploy/ systemd units (Linux) and launchd plists (macOS)
config/ example configs only -- real ones live in ~/.config
```

Code lives here. **Data lives in Obsidian** and is never committed:
`Dashboard/calendar-today.md`, `Dashboard/activity/<date>/HH.md`,
`Dashboard/worktime/<date>.json`.

## The three exporters

**`calendar-export.py`** writes `Dashboard/calendar-today.md`. Pulls the
personal account's own calendars plus a work free/busy share. Work-calendar
mirrors of personal events are dropped so each event appears once. Applies hand
corrections from `overrides.json` and merges derived browsing blocks. This is a
note to read, not an input: the probe keeps it fresh but no longer derives
anything from it — see **Meetings** below for why.

**`chrome-work-blocks.py`** turns Chrome history into work blocks. Each visit
becomes an interval and overlapping intervals are unioned, so a redirect chain
of eight hops in two seconds is one interval rather than eight units of work.

**`activity-export.py`** writes the daily activity table from WhatsApp,
iMessage, calls, Chrome and Claude Code, with cached LLM period summaries.

## The live dot reads the same evidence differently

The day's arithmetic and the dot in the menu bar ask different questions of
the same log, and conflating them is what put the dot on "quiet 1m" eighteen
seconds after a message was typed into Slack.

`focus_for()` answers "which minutes were attended". It credits whole minutes,
and it credits the span BETWEEN two samples, so the newest sample is always
uncredited until the next heartbeat closes it. Together that is up to ~90s of
invented silence -- invisible against a five-minute cutoff, fatal against the
30-second unfocused one.

`last_focus_input()` answers "when was somebody last here". A sample's `idle`
is measured backwards from it, so a row at 09:05:00 reading 45 is the complete
claim "somebody was at this machine at 09:04:15" -- a point in time, at second
resolution, needing no neighbouring row. That is the same shape as a prompt,
and the same arithmetic `idle_stretches()` uses to place the start of an
absence.

`last_slack_send()` is the same move applied to Slack. `search.messages` is
cached for four minutes because a network round trip cannot sit on a
five-second poll, so the desktop client's own console log carries the live
verdict instead -- measured against a day of real sends it lands about a
second BEFORE the API's timestamp. It sees strictly less than the API, and
every omission is wanted: a send from the phone or from a script holding the
same token leaves no line in this Mac's log.

Both are folded into `status()` and nowhere else, the same way the devpod
heartbeat is. They can only ever make the dot fresher -- never a period
longer or a day's total larger.

## Why foreground time replaced Slack sends

Sends were a bad proxy in the one direction that mattered. Reading half an hour
of a thread and answering nothing produced no evidence at all, so the Slack
stretches most likely to be real work were exactly the ones reported as gaps.
Foreground time sees the reading.

It is a more generous signal, so the day gets longer. Two things keep it
honest:

**Idle.** `CGEventSource.secondsSinceLastEventType` gives seconds since the
last input event of ANY kind -- keys, clicks, movement, scroll, gestures --
under the `~0` wildcard, so typing resets it exactly as the mouse does.
`FOCUS_IDLE_SEC` is 120.

This gate is currently OFF (`FOCUS_IDLE_GATES = False`): an app left frontmost
while nobody touches the machine still earns its minutes. It was switched off
along with the subtraction below, because between them idle had two separate
consequences -- time cut from the day, and time that quietly never arrived --
and only the first had a row anywhere explaining it. A minute that was never
credited looked identical to a minute that was never worked. Idle is binary
now: a stretch either is or isn't, and there is one place that says what that
means. The cost, accepted deliberately: a work app parked in the foreground
all afternoon accrues the afternoon.

**A heartbeat that needs a hand on the machine.** The sampler writes a row on
every switch and again every 30 seconds while the same app stays in front. A
repeat row earns an event only if its `idle` reading is 30 seconds or less
(`FOCUS_ACTIVE_IDLE_SEC`), meaning there was a click, keystroke, scroll or mouse
movement since the last heartbeat. Reading a long Slack thread counts, because
scrolling resets idle. A Slack window left untouched earns only the moment it
was last touched. Before this gate existed, that window billed forty-one minutes.
Sleep, lock or a crash writes no rows, so nothing is credited for them.

`FOCUS_INCLUDE` is an allow list: an app earns credit only by being named in
it. It began as an exclude list, on the theory that nearly everything in the
foreground of a work machine is the job -- true of the apps a person opens,
false of the machine they run on. macOS keeps putting things in front that
nobody chose: a notification alert, the lock screen, the printer dialog that
named a minute of one day "Add Printer". Each was found only after it had
inflated a day, because an exclude list is right only about the apps somebody
thought to name. The allow list's own cost is that a new tool earns nothing
until it is added -- a quieter failure, and one that errs low.

Obsidian is left out despite being where the notes are, because the vault is
one app over two lives: the same window holds meeting notes and the grocery
list, and being frontmost cannot say which. Chrome has that problem too and
answers it per page rather than per app, but a note has no URL to test on, so
none of it counts.

The terminal is left out for a different reason than the streaming apps.
It is not leisure, it is ambiguous: the same window is frontmost whether the
work is on this Mac or on the Linux desktop, and desktop work is subtracted
from Mac periods elsewhere in the probe. Counting its foreground time would
re-add the hours that subtraction exists to remove. Little is lost, because
real terminal work here is Claude Code and the prompts already say so.

Two things this gave up: a message sent from a phone no longer holds the dot
green, and focus is app-level only. Window titles -- which channel, which
document -- would need Accessibility permission, so the tracker stays at app
granularity rather than asking for it.

Slack is the one app split further, by workspace, because the same window
holds the work workspace and a personal one. Set `slack_work_teams` in the
profile to the work team ids and Slack foreground time and Slack sends count
only while one of those is in front. No permission is needed: the client's
console log tags every navigation with its team id, the probe copies each
workspace switch into `slack-teams.jsonl` in the state dir (the log itself
rotates within a day), and each Slack focus row is matched to the workspace in
front at that second. A switch between workspaces counts as a switch between
apps. Samples from before the first recorded switch count as they always did.

## Two settings for a different kind of day

Both are off by default, both live in `profile.json`, and both exist because
the defaults above are claims about one person rather than about work.

**`long_read`.** By default a stay earns a heartbeat every 30 seconds, and only
when there was input in those 30 seconds (above). That is too strict for
somebody who reads one article for forty minutes and scrolls once every few
minutes. Enabled, `long_read` loosens both numbers: an event every
`stride_sec` (240, deliberately under the five-minute cutoff so events chain)
while idle stays under `max_idle_sec` (300).

This is not the span model returning. That model credited the gap between two
samples because the samples existed, and samples arrive whether or not anybody
is in the chair — which is how an untouched Slack window billed forty-one
minutes. Every event here stands on its own row's `idle` reading instead, the
one number that climbs when the room empties. Scroll counts as input under the
`~0` wildcard, so a reader resets it on every flick of the wheel while a parked
tab crosses `max_idle_sec` (300) and stops earning. That distinction is
unavailable from history, which records navigations and so cannot see either.

**`focus_extra_apps`.** Adds bundle ids to `FOCUS_INCLUDE`. Obsidian is absent
from that list because *this* vault holds meeting notes and a grocery list in
one window — a fact about the vault, not about note-taking. A vault that is
only ever the job is the case the exclusion deletes, and this is how it says so.
It only ever adds; nothing can be removed through it, so a misconfiguration
cannot silently drop Slack.

## Two traps worth knowing

**`visit_duration` is not attention.** It measures time until the tab navigated
away, so a parked tab accrues the full clock -- one tab here recorded 214
minutes. Single-visit dwell is therefore capped (`max_dwell_sec`).

**`total_foreground_duration` is the better signal but does not sync.** Chrome
records real foreground time locally and Chrome Sync strips it: on this setup
all 52,871 synced visits carry `-1` while the 9,741 local ones are populated.
Across local visits only 35% of recorded dwell was ever the focused tab. To use
it, the exporter has to run on the machine doing the browsing.

## Work sites beyond the list

Three rules in `profile.json` classify sites the `work` list would have to
enumerate one at a time:

- **`work_url_keywords`** (default `["rubrik"]`) — any address containing one
  of these words is work, which covers the wiki, the ticket tracker, the
  training site and the SSO portal without naming them. Matched against the
  address only, never the query string, so googling the company's name is not
  work.
- **`work_localhost_ports`** (default `[3000, 3001, 3002, 3003, 3004, 3005]`)
  — a dev server on one of these ports is the work app itself. Nothing in
  `localhost:3000/dashboard` says so: no company name, no account, so the port
  is the only evidence. Ports rather than all of `localhost`, because a
  personal side project served from its own port is not the job.
- **`work_file_prefixes`** (default none) — local directories whose pages are
  work, as `file://` URLs (`file:///Users/me/code/eval-viewer/`). A trailing
  `/` is implied, so a sibling directory sharing the name's start is not
  claimed. The menu bar app adds to this and to `work_localhost_ports`: the
  first time Chrome is in front of a localhost port or a local directory it
  has not seen, it asks whether to track it, and a No is remembered in
  `dismissed_local_sources`.
- **`google_work_account`** (default unset) — the account number in Google
  URLs (`drive.google.com/drive/u/1/home` is account `1`). Set it when there is
  a separate work Google account: Gmail, Calendar and Drive under that number
  count as work, while the same sites under the personal account do not. With
  one Google account there is nothing to tell apart, so leave it unset.

  `docs.google.com` is the exception. A document settles at
  `/document/d/<id>/edit` and serves no account index at all, so judging it by
  the index read every doc as personal and deleted the time spent reading one.
  When this key is set, every page on that host counts — under either account.
  Only the editor host is excepted; `drive.google.com` still keeps its index
  and is still judged by it.

A third rule needs no configuration: `myworkday.com` and `glean.com` are work
for everyone, whoever they work for. Workday and Glean both serve every
customer from the same host and put the tenant somewhere else in the address,
so whether the employer's name appears at all is an accident of the page —
and the export row for a task with a long title truncates the address away
entirely, leaving only the `- Workday` suffix the title carries, which the
probe matches too.

## Thresholds

In `work-domains.json`. Defaults: `gap_sec` 180 (browsing breaks run 4-7
minutes; a 12-minute threshold borrowed from prompt bouts swallows them all),
`max_dwell_sec` 600, `min_dwell_sec` 30, `min_block_sec` 180.

## Before setting it up for a different person

`skills/worktime-fit-survey` runs first, and answers a cheaper question than
the setup skill does: would any of this survive on their machine at all.

Only one signal here has no dependency — Claude Code prompts, which need
nothing installed and work on any OS. Everything else is conditional. Seeing
which app is in front, the menu bar dot, the shortcuts and call detection are
macOS-only. Browsing reads Chrome's own history database, so Safari and
Firefox produce nothing. The calendar path is Google's. Someone on Windows
who uses Claude Code twice a week has, in practice, no tracker — and that is
worth finding out in five minutes rather than after an afternoon of setup.

The survey asks about fifteen questions with skip logic, never installs or
changes anything, and writes one markdown file the person sends back. It is
deliberately willing to conclude "this won't work for you".

The second machine is the question people expect to fail on and mostly don't.
There is no heartbeat and no network call between the two boxes: one writes a
file, sync carries it, the other reads it. Without a second machine the same
jobs run on the main one on a timer, and the only thing lost is that they
don't run while it's asleep.

## Setting it up for a different person

`skills/worktime-setup` is a Claude Code skill that asks plain-language
questions -- what counts as work, what counts as personal, how long a pause is
a break -- and writes both config files. It reads the person's own most-visited
sites first so they pick from a real list rather than inventing one, then shows
them today's tracked stretches and asks whether that matches how their day
actually went.

It deliberately never says `gap_sec`, `dwell` or `blocks` to the user.

## Checking the current state from a terminal

```
dot            # green/amber right now, with what is covering it
dot --at 13:20 # any earlier moment today
```

Install it with
`ln -s "$PWD/skills/indicator-dot/indicator-dot.py" ~/.local/bin/dot`.
Exit code is 0 green, 1 amber, 2 unusable, so it composes in scripts. Colour is
used only when stdout is a terminal; piping or redirecting gives plain text.

## Web view

`web/server.py` serves the same status as a page, with today's timeline:
current dot state, what is covering the current moment, data freshness, and
every tracked stretch. Dependency-free stdlib server on port 8313, installed as
the `worktime-web` systemd unit and bound to 0.0.0.0 for the tailnet.

It imports `indicator-dot.py` rather than reimplementing the rule, so the page,
the `dot` command and the skill cannot drift apart.

## The Day-view bar in the Vault Dashboard

The Work tab's bar (the `Today — away` dataviewjs block in `Dashboard/Vault
Dashboard.md`, which lives in the vault, not this repo) is a broken axis: an
idle stretch of 60 minutes or more collapses to a fixed-width chip labelled
with its length, with its start and end times on the axis below. Everything
else shares one linear scale, so hover and drag-to-zoom still map to real
minutes. Blips are left off the bar (still counted in tiles and lists): any
single period under 60 seconds, and any period in an hour with under 2 minutes
of work. The list under the bar runs newest to oldest. Mockups of the options
considered are in `design-options/compress-idle-timeline/`.

## The probe (`bin/worktime-probe.py`)

The probe owns the working/not-working decision. The menu bar app
(`bin/worktime-bar/`) polls `worktime-probe.py status` every five seconds and
draws a coloured dot; it never recomputes state itself.

**Inputs the probe reads:**

- **Claude prompts** — timestamps from `bin/prompt-count.py`, symlinked to
  `~/.claude/hooks/prompt-count.py` (it also feeds the Claude Code statusline,
  which is why it lives at that fixed path rather than being called from
  `bin/` directly). Every prompt sent to Claude Code is evidence of presence,
  including from worktime's own background-job sessions: it walks both the
  normal `~/.claude/projects` and the separate `~/.claude-personal/projects`
  those run under.
- **Attended foreground time** — which app was frontmost and how long since the
  last mouse or key event, sampled every 5 seconds by the menu bar app into
  `~/.claude/stats/worktime/focus/<date>.jsonl`. This is what counts Slack
  time, and it replaced Slack sends as the presence signal (see below).
- **Slack messages sent** — still fetched from the Slack search API (token in
  `~/.slack-mcp-token.json`), but no longer evidence of presence. They survive
  only to name what a stretch was about in the tooltip and the `What` column.
- **Tool-approval events** — written by `bin/worktime-approval.py`
  (symlinked to `~/.claude/hooks/worktime-approval.py`, the Claude Code
  Notification/PostToolUse hook) to `~/.claude/stats/worktime/approvals.jsonl`.
  Approving a tool use is a human action; unattended agent activity is not.
- **GitHub Chrome visits** — code-review pages, read two ways. This Mac's own
  Chrome history is queried directly, about a minute behind the browser; the
  activity export (`~/Documents/Main/Dashboard/activity/<date>/HH.md`) supplies
  earlier days and the Linux box's synced visits. Where both describe the same
  minute the live row wins. The live read exists because the export is written
  nightly, which made today the one day with no browser evidence at all — a
  morning of code review surfaced tomorrow. Reviewing a PR produces no prompts
  and no Slack messages, so without this it is invisible.
- **Linux desktop prompts** — also from the activity export. A Claude prompt
  on the other machine is evidence of *absence* from Rubrik work, and is
  subtracted from Mac work periods.
- **Manual marks** — written by `worktime-probe.py mark [note]`. The strongest
  signal: a human declaration overrides silence.
- **Meetings** — written by `worktime-probe.py meeting_start` / `meeting_end`,
  both driven by the menu bar watching the microphone. A meeting extends
  presence across a quiet stretch. See **Meetings** below.
- **End of session** — written by `worktime-probe.py end_session [last]`. Closes
  any open mark, any open meeting *and* any open special span, at one minute: this one, or (`last`) the
  last entry the tracker saw. It is the "that was the day" statement, and unlike
  `unmark` it does not assume a mark was ever started.

**How it decides working vs not working:**

A prompt run chains prompts closer together than `GAP_AFTER` (5 minutes in
focused mode) into one work period. The period starts 20 seconds before its
first prompt and ends 20 seconds after its last one, floored at one minute
total. In unfocused mode the gap
threshold ramps from 30 seconds up to 90 seconds as the bout builds focus credit:
ten minutes of prompts no more than 30 seconds apart reaches the top, and prompts
spaced further apart than that drain the credit and pull the threshold back down.
So a sparse stream of prompts between meetings doesn't inflate the day.

**Idle time is measured but currently NOT taken back out** (`IDLE_SUBTRACTS =
False` in `bin/worktime-probe.py`). The rule was: any stretch the machine went
untouched for longer than 2 minutes gets subtracted from the periods that span
it, back to the last real key or mouse event, with meetings and manual marks
exempt. It was switched off because HID idle counts only key and mouse events —
reading, a call, a long build and an empty room are indistinguishable to it —
so the cut removed far more time that was genuinely worked than time that
wasn't.

Everything that *observes* the absence still runs, which is the point: the
menu bar still raises its panel in the top right (the same `CountdownPanel` the
meeting-end prompt uses, 10 seconds to answer), pressing **I am here** still
writes a claim to `~/.claude/stats/worktime/idle-claims.jsonl` covering the
silence plus a 20-minute grace window, and Recent activity still shows
`away 3m (still counted)`. None of it changes the total. What it produces is
the evidence — how often the threshold fires, and how often a human says it was
wrong — needed to design a rule worth turning back on. Flip `IDLE_SUBTRACTS` to
`True` to restore the old behaviour; the subtraction code is untouched behind
it.

For the live dot (`status`), the verdict is:

0. **Purple** — special time is on. Above everything below, because while it
   runs the time is not main and no main evidence may colour the dot.
1. **Green** — a prompt arrived or the machine was attended at the front of a
   work app within the current cutoff, OR a manual mark is active right now, OR
   an observed meeting covers the current minute.
2. **Blue** — a manual mark is active (shown distinctly so it's clear the green
   is asserted, not derived).
3. **Amber** — none of the above.

**Schedule:** `worktime-probe.py check` writes a label record and updates the
Obsidian snapshot every 20 minutes (driven by launchd). The menu bar polls
`worktime-probe.py status` every 5 seconds; the status path is memoised
against a fingerprint of the input files and re-derives state only when
something actually changed.

**Menu bar dot states:**

| Colour | Meaning |
|--------|---------|
| Green  | Working: recent prompt or attended foreground time, or a work meeting is live |
| Blue   | Manually marked as working |
| Purple | Special time is on (see **Work buckets**); a soft halo tells it from blue without relying on colour |
| Amber  | Idle: no recent activity and no meeting |
| Red    | Probe failed to run or returned an error |

**Recent activity, raw or grouped:** the dropdown lists the evidence the dot's
verdict was derived from — the newest ten events, one line each. **Group into
sessions** (⌘G, remembered across launches) folds the whole day's events into
the work periods they happened in, one two-line row per period: its time range
and length, how many events it held, the tally by kind, and the period's
summary. Same rows, same boundaries as the period list — nothing is regrouped
by a second rule, and events in minutes no period covers keep a row of their
own marked `not counted` rather than disappearing from the tally.

Hovering any row in the raw list brackets every other row from the same
session, so the grouping the sessions view gives is readable without leaving
the list. Each session row opens a submenu (hover the `‹`): **Link with Last Session**,
**Convert to Special Time** (or **Convert to Main Time** on a special session),
a divider, then the session's own events — up to twenty of them, in the same
three columns the raw list uses, ending in a line saying how many the cap left
out. Grouping is what makes the day readable and also what puts the evidence out
of reach; the submenu is the only place one session's rows can be read, since
toggling back gives the newest ten events of the whole day rather than of that
stretch.

It is a real submenu, not a floating panel, because the actions have to be
clickable: a menu owns the mouse while it is open and swallows a click on any
other window of the app. AppKit puts a submenu flush against its parent with no
offset, so the two windows meet at a seam — the price of a row that can be
clicked. A run of `not counted` minutes has no **Convert** row; it has no time
to move.

**Special time is its own session.** Every special span is a session of its own
(purple, tagged `special`), even one with no events yet, and an event inside a
special span joins it rather than the main session beside it. The probe cuts
special out of the periods, so the two were never the same kind of time.

**Convert** moves a whole session between the buckets: `convert_session
special|main <HH:MM> <HH:MM|now>`. The range is the one the probe put on the row
(`convert` in each session of `status`), and is recorded as an `add` or `cut`
row in `special.jsonl`, replayed over the on/off toggles. A finished session
converts as itself. The **running** main session reaches back to where the last
special session ended — but only while no other main session sits in between, so
a conversion never swallows a session you did not point at — and leaves special
on so the next minute is not handed straight back; converting the running
special session to main turns special off.

## Meetings

A meeting is a stretch during which a meeting app held the microphone. Both
ends are observed; nothing is read off a calendar.

**Why the calendar is gone.** It could only say what had been *arranged*, which
turns out to be a poor witness to what happened. It gave a half-hour slot the
full half hour when the call broke up after twelve minutes. It had never heard
of the call that started as a DM. It counted the invitation that was sat out by
closing the laptop. On the Rubrik free/busy share it could not even supply a
title, so every meeting read `(busy)`. And it could only ever answer for
*today*, so rebuilding an earlier day silently dropped every meeting on it.

The microphone knows exactly one thing and it is the thing being asked. The
record lives in `~/.claude/stats/worktime/meetings.jsonl`, one line per call,
which is a local durable file — so a backfill reads back what the live day saw.

Every two seconds the menu bar asks CoreAudio whether any input device is running
(`kAudioDevicePropertyDeviceIsRunningSomewhere`, filtered to devices that
actually have input streams — the built-in speakers report *running* at rest,
and without that filter the answer is permanently yes). This is a property
read, not a capture: no microphone permission and no orange recording dot.

That reading is device-level and cannot say *which* app is capturing, and it
cannot tell a work call from dictation into WhisperFlow. So the detector only
ever *raises a question*: after the capture has run long enough the bar shows an
**Are you in a meeting?** panel (`MeetingPromptPanel`), and a meeting is written
only on **Yes**. Nothing is recorded by the microphone alone.

At that moment the bar also records the **host app**: `MEETING_APP_BUNDLES` in
`main.swift` (Zoom, then Slack for huddles) is checked against the running
applications and the first one running is written to the meeting record as
`app`. When both run the call is assumed to be Zoom; when neither does (a call in
a browser) nothing is written. The probe reads a record with no `app` — every
call recorded before this existed, and those browser calls — as Zoom
(`LEGACY_MEETING_APP`). The host matters for one reason: it decides which
foreground app *is* the call when meeting time is weighted (see **Work
buckets**).

The rules around that reading, in `bin/worktime-bar/CallDetector.swift`:

- capture must run **60 seconds** before it counts as a call, so Siri, a
  notification chime or a two-second mic test never open a meeting;
- silence must last **5 seconds** before the call is over. Not for the HAL,
  which clears the flag in about 0.23s, but for device handoff: AirPods dying
  mid-call hands over to the built-in mic with a gap in between.

**Start.** A Yes runs `worktime-probe.py meeting_start <title> <HH:MM> [app]`,
backdated by those 60 seconds — otherwise every meeting would lose its first
minute. The probe ignores a start while one
is already open, so one call can never split into two records.

**End.** When capture settles, a panel appears at the top right — the meeting's
name, "Ended — stopping tracking in 10s", and a **Keep tracking** button. Left
alone it runs `worktime-probe.py meeting_end`, which stamps the end onto the
open record; pressed, it does nothing at all. If capture resumes during those
ten seconds the panel withdraws itself, so stepping out to a second call is not
a decision the user has to make.

A manual mark is never ended this way: it is a human declaration and a
microphone reading does not get to revoke it. Ordinary prompt activity lapses
on its own and needs no help.

**If the bar dies mid-call** the record is left open. An open meeting runs to
now, capped at `MEETING_MAX_OPEN_MIN` (3 hours), so a crash cannot quietly
inflate a day; one still open on a day that has ended is dropped entirely,
since nothing left can say where it stopped. `track` recovers those minutes by
hand.

It is a panel rather than a notification because a banner dismisses itself after
about five seconds — half the countdown — Focus suppresses delivery and a
meeting is exactly when Focus is on, and `UNUserNotificationCenter` would put a
permission prompt in front of a tracker that currently asks for nothing.

## Work buckets

The day is counted in two buckets that never mix, and a third figure — how much
of a call was really a call — that lives inside the first.

**Main** is everything the probe has always counted, with a daily target of four
hours (`MAIN_TARGET_SEC`). **Meetings are a subtype of main**, credited at 2/3
(`MEETING_WEIGHT`). The discount is applied **per minute**, not per call,
because a call is rarely pure:

- a minute inside a meeting that also holds ordinary work evidence — a Claude
  prompt, a tool approval, attended foreground time in a work app, a
  code-review page in Chrome — counts **in full**;
- a minute whose only evidence is the meeting app itself in front (Zoom in a
  Zoom call, Slack in a huddle — the meeting's recorded `app`) counts at **2/3**.

One call can blend both, and meetings stay distinguishable: the snapshot keeps
each call's raw length next to what it was credited (`raw_sec`, `credited_sec`,
`full_sec`, and `full_spans` for where the full-rate minutes fell), and the menu
says "meetings 1h44m → 1h16m". Past days are recomputed with the weighting the
next time `backfill` rebuilds their snapshot; nothing is patched in place.

**Special** is a separate bucket for time that is deliberately not main. It is a
manual toggle — **⌃⌥⌘P** or the menu row **Start special time** — and while it is
on, *every* wall-clock second between on and off is special. That time is cut out
of main (not merely labelled), so the two totals add without double counting;
special never contributes to main. The dot turns purple, and every five minutes a
panel in the top right (not a notification; Focus suppresses those) says you are
in special time, with a live clock, target progress and an **End special**
button. **End Session** ends an open special span at the same minute it ends
everything else.

- **Main goal.** Four hours on a workday, none on a weekend, unless
  `Dashboard/worktime-goals.json` says otherwise:
  `{"default_hours": 4, "weeks": {"<monday>": h}, "days": {"<date>": h}}`. A day
  entry wins and works on any day (`0` is a day off); a week entry covers that
  week's workdays; the default covers the rest. The Vault Dashboard widget edits
  the file (Week view: click the default, this week's goal, or a day's goal), and
  the probe resolves the same rule into `buckets.main.target_sec` for the menu
  bar. **Carries** sit on top as a ledger
  (`"carries": [{"from_week", "delta_sec", "days"}]`): a week's surplus (+) or
  deficit (-) spread evenly over the chosen days, a surplus lowering each day's
  goal, floored at 0. The widget's ⚙ section applies one to next week / 2 weeks /
  4 weeks counted from the week viewed (or the rest of the current week), lists
  carries in and out with Undo each, and both weeks say so above the rows. The
  Ledger view lists every week from the first carry week to the current one,
  including weeks no carry touched. A 0h goal shows "no goal today" instead of a bar. The special target's
  deduction (below) comes off whatever the goal is.
- **Goal changes.** `"changes": [{"id", "mode": "add"|"set", "delta_sec" |
  "hours", "from", "to"}]` in the same file re-baseline the goal over a date
  range (`to: null` = open-ended, the new default from `from` on). They apply in
  the order made — `set` replaces, `add` stacks — and skip weekends and days off.
  An `add` over a finite range is a *total* spread evenly across that range's
  workdays (−2h30 over Thu–Sun is −1h15 each on Thu and Fri); open-ended, it is
  per day.
  Unlike a carry they never draw on banked surplus: days are simply measured
  against the new baseline, so backdating one shifts those past weeks' surplus
  (a settled week's tally can go negative) while existing carries stay as they
  were. Each change can instead be marked `"counts": false` ("surplus
  unchanged" in the panel): the bar still moves, but the same number is
  mirrored into the surplus so the balance is unaffected — the same effect as
  applying a surplus or deficit to a day. The widget's "Change goal…" panel (⚙ in Week view, the goal figure in
  Day view, a link in Ledger view) is hidden until toggled and edits them, each
  with its own undo. Past snapshots keep the target they were written with until
  `backfill` rebuilds them; the widget always shows the live figure.
- **Special target.** Defaults to none (0h). The target is set from the Vault Dashboard's day view
  (click the special figure beside the Main line) as hours per day × days, and
  is a **total** across that span — 6h over 3 days is one number, not
  2h a day — that *replaces* the current one; a newer target does not revive an
  older one. Setting 0 clears it. Each day reads the target it was actually under.
  The editor's **take __ % off main** sets aside part of the special target to
  come out of main's four hours instead of sitting on top of them: 30m of special
  at 50% makes main's target 3h45m. The deduction is fixed when the target is set
  (from the target, not from special time tracked), spread evenly over the span's
  days, and replaced along with the target. The bar has no target editor. CLI: `special_target <hours> <days> [main_pct]`.
- **A call while special is on** raises **Main or Special?**, every time. *Main*
  means special pauses for that call and resumes after it (the call becomes
  ordinary weighted main time); *Special* keeps the call in special at full
  length. Unanswered for 60 seconds is Special — all wall-clock time between on
  and off is special unless Main is asked for. The answer is written as a `route`
  row keyed by the meeting's start minute. The M/S keys only work once the panel
  has been clicked: it is non-activating on purpose and does not take the
  keyboard from the call.

**Files** (all under `~/.claude/stats/worktime/`, append-only like `marks.jsonl`):
`special.jsonl` holds `on` / `off` toggles, `route` answers and the `add` / `cut`
range rows a session conversion writes;
every target set is a row in `special_targets` of `Dashboard/worktime-goals.json`
(the widget can only write in the vault). Every figure is derived from them on read.

**Menu.** Two bars replace the old "worked today" line: Main (solid for full
credit, a hatched tail for the meeting credit, a tick at the target, `+41m over`
past it, with the focus % still in the caption) and Special. The Special bar is
hidden on a day with no special target and no special time, planned or tracked;
the **Start special time** row stays.

**Snapshot and status.** `Dashboard/worktime/<date>.json` keeps `work_sec` as
the raw main total, so anything written before buckets keeps its meaning, and
gains: `credited_sec` (main after the discount) and `buckets`
(`main.{raw_sec,credited_sec,target_sec}`,
`meetings.{raw_sec,credited_sec,full_sec,weight,count}`,
`special.{on,sec,spans,target,visible}`). Each period gains `bucket`, `weight`,
`credited_sec` and `meeting_{raw,credited}_sec`, and each call inside it gains
`app`, `raw_sec`, `credited_sec`, `full_sec`, `full_spans`. A gap that is mostly
special time is explained as `special time`. `status` carries `credited_sec`,
`buckets` (special re-read live), `special_since` and `meeting_title` — its own
key, because the status text says "special time" while special is on and the
bar used to read the meeting back out of it. The widget draws segment height as
credit, with a dashed outline showing a call's raw length.

## Starting and ending a shift

**⌘⌥S** starts a shift, or ends the running one — the same action the menu's
**Start working** / **Stop working** row performs, which is why that row shows
the chord. Stopping ends the shift at the *last entry the tracker saw*, not at
the keypress: the chord gets pressed on the way out the door, and the minutes
between the last prompt and the press are the leaving, not the work. That end
carries the same `TAIL_SEC` the period model already adds after a last prompt,
so a stop and a walk-away credit the same final minute.

**End Session** sits below it and is always shown, whether or not a shift was
started — a scheduled meeting or a run of prompting keeps the day open with
nothing marked at all, and there was previously no menu item that meant "that
was the day" in either case. Its submenu names the two minutes rather than
picking one:

| | ends at |
|---|---|
| **End Now** | this minute |
| **End After Last Entry** | the last entry, plus `TAIL_SEC` — same rule as ⌘⌥S |

**Idle end.** 45s with no input (outside a meeting) ends the session at the last
input, and a "Session ended" panel appears. It holds until input resumes, then
stays 5s. Its **Keep tracking through now** button withdraws that end
(`worktime-probe.py keep_tracking <HH:MM>`) and opens a work mark from that
minute, so the stretch is counted and tracking continues.

**⌥⌘E** makes either of them from anywhere: one press starts a 5s undo countdown (its panel only appears after `END_DOUBLE_PRESS_SEC`, so a fast double press shows just the banner) that
ends at this minute; a second press within `END_DOUBLE_PRESS_SEC` (1s) ends at the
last entry, and a slower one skips the countdown and ends now. One press is End Now
because that is the common case — the ending you mean most of the time is the
minute you are in — and because it is the recoverable order. A single press
landing End Now claims a few minutes too many, which shows in the period list
and can be walked back; a single press that silently ended the day half an hour
ago deletes work nothing in the interface would show.

So the single press cannot act until the double press has been ruled out.
Acting at once and then again on
the second press would declare the day over twice, at two minutes, and the
second declaration cannot undo the first — `split_at_session_ends` cuts at
every minute in the file, so the stray End Now would go on breaking the period
at a minute nobody chose. The wait is 0.5s because a stray End Now ends the day.

Either ending posts a banner naming the minute *and* the rule
(`Session ended at 13:05 — the last entry.`). The dot going out looks the same
whichever minute it ended at, so the minute is the only thing that distinguishes
them — and a press meant for now that reads as a double press is invisible
without it. The minute is read back out of the probe rather than computed for
the banner, since `last_entry_end` is the only thing that knows what "the last
entry" resolved to.

The menu carries the chord on **End Now**, because that is what one press does;
the other row names the double press in its title, as a menu cannot express one
— a menu cannot express a double press. Being a
Carbon hot key, ⌥⌘E is consumed before the frontmost app sees it; ⌥ keeps it clear of
Finder's Eject and "Use Selection for Find" (⌘E).

Either closes an open mark and any open meeting, at that minute, in one step.
Closing when neither is running is inert, so the item does not have to ask
which was true and cannot get that question wrong.

And either records the minute itself, in `session-end.json`, which for a long
time it did not — so on the ordinary afternoon the item exists for, with nothing
marked and no call running, both of the steps above were inert and the click
changed nothing anybody could see. The dot stayed green, because prompting was
what was holding it green, and the period ran straight on through the minute the
day had just been declared over at: the menu showed `08:34–08:46 · now` on a
session ended at 08:40. The declaration is a record in its own right now, and it
does two things nothing else could:

- **It breaks the period there.** `split_at_session_ends` cuts the merged spans
  at the declared minute, after the merge so the rejoining cannot undo it. A
  split, not a truncation — minutes worked after the declaration are still work,
  and the day total is unchanged by clicking it. The piece after a break is
  dropped when no event falls inside it, because that piece is the `TAIL_SEC`
  buffer and publishing it would leave a phantom period made of nothing.
- **It puts the dot out.** `status` reads it below the mark and the meeting and
  above the quiet cutoff: a declaration ends the run it was made in, but it is
  not a lock on the rest of the day. Starting a mark, a meeting beginning, or
  simply prompting again all speak for themselves afterwards.

**Link with Last Session** is the opposite statement: not that a stretch is
over, but that it never stopped. A step away the tracker saw nothing in — a
corridor conversation, a whiteboard, a call taken on the phone — comes back as
two sessions with a hole between them, and nothing in the menu could say the
hole was work. `mark` starts at the current minute, so it could claim from the
click forward but never the stretch already behind it, which is the only part
that needs claiming.

So the mark this writes starts in the past, at the minute the last session
ended, and is left open — the stretch it rejoined is still going, which is why
the row was clicked. It closes the way any mark does: the next prompt resolves
it, ⌘⌥S stops it, End Session ends it.

Which period counts as "the last session" depends on whether one is live.
Prompting right now means the newest period *is* the current one, so the claim
reaches past it to the period before and the two merge; with nothing live the
newest period is itself the last one and the claim carries it to now. That
decision is `link_anchor`, and the row's title names the minute it returns
(`Link with Last Session (from 11:40)`) — the same value `status` publishes as
`link_from`, so the menu cannot advertise one minute and bank another. It greys
out when there is nothing to link to, which is the ordinary state of the first
session of the morning.

A mark already running is not, by itself, one of those states. It used to be —
any open mark refused the click, on the reasoning that an open mark holds the
day open so there is no gap left to bridge. That holds only for a mark that
began before the last session ended. Mark as working on sitting back down and
*then* reach for the link, which is the obvious order to do those two things
in, and the mark starts after the anchor: it holds the stretch in front of it
and leaves the gap behind it exactly as unclaimed as if no mark were running.
The item was offered anyway, named a minute, and banked nothing. Now the span
written in that case is closed rather than open, ending where the running mark
begins — it fills the hole and nothing more, and the day stays open on the mark
that was already open instead of on a second one beside it.

The 30-minute ceiling on an open mark is measured from the minute the mark was
**made**, not the minute it starts. The two are the same for a mark claiming
time from the click forward, so this is invisible in the ordinary case — but a
backdated mark (a link, or `mark HH:MM`) measured from its start spends the
allowance on minutes that had already elapsed before it existed: a 35-minute
gap linked at 12:15 would reach only 12:10, and one backdated an hour would
expire before it was written.

## ⌥W: track time

**⌥W** (or the **Track time…** menu row) opens the one window this app has,
because logging time by hand needs a number. A phone call that just ended has a
length you already know and minutes that are already behind you. The panel asks
how many minutes, which bucket they belong to, and what to do about time
already counted inside them:

| | claims |
|---|---|
| **Main — stop at the last tracked session** | only the minutes between that session and now |
| **Main — split the rest before it** | those, plus the remainder in the free minutes before it |
| **Special — extra, only untracked minutes** | free minutes only, stepping over counted time into the gaps before it; main is untouched, so the day gets longer |
| **Special — take the minutes out of main** | the last N minutes outright; main time inside them becomes special |

Five minutes asked for with a Slack message sent two minutes ago banks two
under the first rule and 2 + 3 under the second — the same total, placed where
there was actually a hole to put it in. The first is the default because it is
the reading that cannot overstate the day, and the banner names what landed
(`Tracked 2m of 5m as work`, `… as special time`) because the difference
between the rules is invisible in the period list afterwards.

No rule except *take the minutes out of main* ever claims a minute that is
already counted. Periods are unioned, so an overlapping claim would not
lengthen the day — it would silently shorten the claim, and the minutes that
went missing would be exactly the ones being recorded. `split` walks back over
as many periods as it needs to place the remainder, not just the first.
*Extra* treats existing special time as counted too. *Take* is the deliberate
exception: special is cut out of main entirely, so converting counted main time
is its whole purpose, and the two buckets still add up to what they did before.
Minutes already special are not counted twice.

Main claims are written as ordinary closed marks. Special claims are `add` rows
in `special.jsonl` — the same row converting a session writes — so the toggle
and everything downstream of it need no new case. Neither crosses midnight.

The old single-press "Log an entry" is gone; `worktime-probe.py note` still
exists for scripts.

## Building the menu bar app

`bin/worktime-bar/build.sh` compiles the sources into the bundle launchd runs
and re-signs it, then prints the `launchctl kickstart` line to restart it. The
app is several files now, so `swiftc main.swift` is no longer the whole build.

### A red dot that outlasts one poll is usually a stalled read, not a bug

Red means one thing: the probe did not answer inside `PROBE_TIMEOUT_SEC`. One
way that happens is worth writing down, because nothing about it looks like
permissions from the outside.

What is measured: `open()` on anything under `~/Documents`, from a child of
this app, does not fail -- it BLOCKS. `/tmp` and `~/.claude` opened in 0.00s in
the same process where `~/Documents/...` never returned at all and took the 30s
kill with it. What is inferred: that macOS was withholding a
Files-and-Folders decision, the signature being ad-hoc and every build giving
the app a new identity to decide about. That is the leading suspect and not
more -- it began within minutes of a relaunch and cleared on its own, and a
later rebuild did not reproduce it, so the trigger is not pinned down. Since
the probe itself lives under
`~/Documents` (the `~/.claude/bin` symlink points into this repo) every poll
died in its first `open`, five polls a minute, for as long as the decision was
pending. The bar's log fills with `probe ["status"] exit 15` and nothing else,
because there is no stderr from a process killed before it ran a line.

It clears on its own once the decision lands, and then the same paths open in
0.00s again. If it does not clear, grant the app access to the folder (or Full
Disk Access) in System Settings -> Privacy & Security. If it turns out to
recur per build, a stable signing identity is the fix that would end it, at the
cost of needing one in the keychain.

`exit 15` (SIGTERM, the watchdog) and `exit 1` (a traceback) are worth telling
apart in that log: 15 is a stall like this one, 1 is the probe genuinely
failing and the traceback says where.

The menu now makes that distinction without the log. The bar itself stays a
bare dot -- it is shared with a dozen other icons, and what a failure needs
said is more than a word's worth -- but opening it gives the failing poll's own
account of itself:

```
● URLError: <urlopen error [Errno 8] nodename nor servname provided…
    /Users/oliver/.claude/bin/worktime-probe.py status
    exit 1 after 0.3s
    raised in request.py:1324 do_open
    reached from worktime-probe.py:639 _slack_fetch
    URLError: <urlopen error [Errno 8] nodename
    nor servname provided, or not known>
    3 polls failed since 00:01, last good 23:58
  Copy Probe Diagnostics
  Open Bar Log
```

Two frames rather than one, because they answer different questions: the raise
says what went wrong, and the probe's own frame says which of the five things
it gathers was being gathered at the time -- Slack, above, which is the
difference between "the network" and "the network, and the rest of the day is
still readable". A stall has no frames and says so instead: `killed at the 30s
watchdog — stalled, no traceback`. Times are on the clock rather than in ages,
so the start of a run of failures can be lined up against a sleep, a network
drop or a rebuild. `Copy Probe Diagnostics` puts the whole failure on the
clipboard, since three rows is less than a traceback; `Open Bar Log` opens
`/tmp/worktime-bar.err`, which is where a run of failures is read rather than
the current one. The afternoon that produced the section above was spent
working out from `/tmp` which of the two failures was on the dot, which is
exactly the question the menu now answers on sight.

## Asking the desktop from the Mac

The Mac cannot reach the WSL box, but both sync the same vault. `wsl-ask.py
status --wait 600` drops a request in `Dashboard/wsl-inbox/`; `wsl-inbox.py`
(a one-minute systemd timer on the desktop) runs it and writes the answer to
`Dashboard/wsl-outbox/<id>.md`. Actions are a fixed list -- `status`,
`run-exporter`, `restart-exporter`, `pull` -- never a shell string from the
file. `wsl-ask.py heartbeat` reads `wsl-outbox/heartbeat.md`, rewritten every
run, so "desktop down or Sync stopped" reads differently from "exporter dead".

## Install

Copy `config/*.example.json` to `~/.config/`, symlink `bin/*.py` onto your
PATH, and install the units in `deploy/systemd` (or `deploy/launchd`).
Credentials are read from `~/.claude/tokens.env` and are never stored here.

Three of the `bin/` scripts are Claude Code hooks and must additionally be
symlinked into `~/.claude/hooks/` under their own names, since that fixed
path is hardcoded into `settings.json`'s hook config and (for
`prompt-count.py`) the global statusline:

```
ln -sf "$PWD/bin/prompt-count.py"        ~/.claude/hooks/prompt-count.py
ln -sf "$PWD/bin/worktime-approval.py"   ~/.claude/hooks/worktime-approval.py
ln -sf "$PWD/bin/worktime-prompt-mark.py" ~/.claude/hooks/worktime-prompt-mark.py
```

`worktime-prompt-mark.py` must then be registered as a `UserPromptSubmit`
hook in **every** Claude Code profile on the machine — this one runs three
(`~/.claude`, `~/.claude-personal` for worktime's own background jobs, and
`~/.claude-bench`), and each keeps its own `settings.json`:

```json
"UserPromptSubmit": [
  {"hooks": [{"type": "command",
              "command": "python3 ~/.claude/hooks/worktime-prompt-mark.py"}]}
]
```

The probe refuses to run if any profile it reads transcripts from is missing
that registration. It has to: all the profiles share one mark file, so an
unhooked profile does not break anything visible — its prompts just stop
counting, and the day quietly reads as emptier than it was.

The hook writes two things under `~/.claude/stats/worktime/`:

- `prompt-mark.json` — overwritten every prompt. The probe stats it to decide
  whether the cached day is still good, which is the whole freshness check.
- `prompt-index/<day>.jsonl` — appended every prompt, recording which
  transcript it landed in, plus a `since` file marking the first day the index
  was live. `prompt-count.py` opens the transcripts a day's index names rather
  than walking every transcript on the machine to find them; days at or before
  `since` predate the index and are still walked.

Neither file holds prompt text — the index records only *where* to look, so
every decision about what counts as a human at a keyboard (the `entrypoint`
filter and the rest of `prompts_with_time`) stays in one place.

`bin/done-daily.sh` wants the same treatment for the same reason — its
LaunchAgent hardcodes `$HOME/.claude/bin/done-daily.sh`, so the agent finds
the script through the symlink rather than through this checkout's path:

```
ln -sf "$PWD/bin/done-daily.sh" ~/.claude/bin/done-daily.sh
cp deploy/launchd/com.oullman.done-daily.plist ~/Library/LaunchAgents/
launchctl load ~/Library/LaunchAgents/com.oullman.done-daily.plist
```

**Grant Full Disk Access to `/bin/zsh` before loading it.** A launchd agent
gets none of the Documents access a terminal session inherits, and both halves
of this job live under `~/Documents`: the symlink above resolves into this
checkout, and the notes it writes go to the Obsidian vault. Without the grant
the agent cannot open the script at all (exit 127), and even reached directly
it could not see the vault — `ls` fails and the `*.md` glob returns zero
against a directory full of notes. That second failure is what made the job
re-run the same day every 30 minutes for a week: `have_note` read a refused
directory as an empty one. `vault_readable()` now refuses the tick and says so
rather than running blind, so the symptom is a quiet log line instead of a
bill, but the grant is what actually makes the job work.

System Settings → Privacy & Security → Full Disk Access → add `/bin/zsh`
(⌘⇧G in the file picker to type the path).
