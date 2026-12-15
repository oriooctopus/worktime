// The zone the bar keeps its clocks in. Its own file, and Foundation-only, so
// tests/clock_tests.swift can compile it without AppKit.
import Foundation

// The profile's "timezone", else America/New_York -- the same rule as
// wc.tz_name() in worktime_common.py, so the probe reads the focus and idle
// logs in the zone they were written in. A missing profile is normal there and
// here; an unreadable one or an unknown zone name is not.
//
// It has to be pinned rather than left to the Mac because the logs carry bare
// "HH:mm:ss" stamps with no zone in them. When the Mac's zone followed travel
// to Denver, every focus stamp landed two hours early against prompts placed
// in New York time, so focus stopped bridging the gaps between prompts and a
// continuous evening showed up as minute-long sessions.
func worktimeTimeZone(
    profilePath: String = NSString(string: "~/.config/worktime/profile.json").expandingTildeInPath
) -> TimeZone {
    var name = "America/New_York"
    if let data = FileManager.default.contents(atPath: profilePath) {
        guard let obj = try? JSONSerialization.jsonObject(with: data) as? [String: Any]
        else { fatalError("profile \(profilePath) is not a JSON object") }
        if let tz = obj["timezone"] as? String { name = tz }
    }
    guard let zone = TimeZone(identifier: name)
    else { fatalError("profile timezone \(name) is not a known zone") }
    return zone
}
