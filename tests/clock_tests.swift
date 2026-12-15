// The bar's clock zone follows the profile, not the Mac.
//   swiftc tests/clock_tests.swift bin/worktime-bar/Clock.swift -o /tmp/clock_tests && /tmp/clock_tests
import Foundation

@main
enum ClockTests {
    static var failures = 0

    static func check(_ ok: Bool, _ what: String) {
        print(ok ? "ok   \(what)" : "FAIL \(what)")
        if !ok { failures += 1 }
    }

    static func main() {
        let path = NSTemporaryDirectory() + "clock-\(getpid()).json"
        try! #"{"timezone": "America/Los_Angeles"}"#.write(toFile: path, atomically: true, encoding: .utf8)
        check(worktimeTimeZone(profilePath: path).identifier == "America/Los_Angeles",
              "the profile's timezone is used")

        try! "{}".write(toFile: path, atomically: true, encoding: .utf8)
        check(worktimeTimeZone(profilePath: path).identifier == "America/New_York",
              "no timezone key means New York, like wc.tz_name()")
        check(worktimeTimeZone(profilePath: path + ".missing").identifier == "America/New_York",
              "no profile means New York")

        // What main.swift relies on: pinning the default zone moves every
        // formatter that does not set its own, whatever zone the Mac is in.
        NSTimeZone.default = TimeZone(identifier: "Asia/Tokyo")!
        let f = DateFormatter()
        f.dateFormat = "HH:mm"
        let tokyo = DateFormatter()
        tokyo.dateFormat = "HH:mm"
        tokyo.timeZone = TimeZone(identifier: "Asia/Tokyo")
        let now = Date()
        check(f.string(from: now) == tokyo.string(from: now),
              "a pinned default zone drives a plain DateFormatter")
        check(Calendar.current.timeZone.identifier == "Asia/Tokyo",
              "and Calendar.current")

        try? FileManager.default.removeItem(atPath: path)
        exit(failures == 0 ? 0 : 1)
    }
}
