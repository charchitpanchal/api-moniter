import test from "node:test";
import assert from "node:assert/strict";
import { cn, formatTimeAgo, formatDuration } from "../lib/utils.ts";

test("cn utility merges classes correctly", () => {
  const result = cn("bg-red-500", "p-4", false && "hidden", "bg-blue-500");
  // tailwind-merge resolves conflicting tailwind classes
  assert.equal(result, "p-4 bg-blue-500");
});

test("formatDuration formats seconds, minutes and hours", () => {
  assert.equal(formatDuration(null), "N/A");
  assert.equal(formatDuration(undefined), "N/A");
  assert.equal(formatDuration(42), "42s");
  assert.equal(formatDuration(125), "2m 5s");
  assert.equal(formatDuration(3665), "1h 1m");
});

test("formatTimeAgo formats relative time accurately", () => {
  const now = new Date();
  const justNow = new Date(now.getTime() - 2000).toISOString();
  assert.equal(formatTimeAgo(justNow), "just now");

  const tenSecsAgo = new Date(now.getTime() - 10000).toISOString();
  assert.equal(formatTimeAgo(tenSecsAgo), "10s ago");

  const fiveMinsAgo = new Date(now.getTime() - 5 * 60 * 1000).toISOString();
  assert.equal(formatTimeAgo(fiveMinsAgo), "5m ago");

  const twoHoursAgo = new Date(now.getTime() - 2 * 3600 * 1000).toISOString();
  assert.equal(formatTimeAgo(twoHoursAgo), "2h ago");

  const threeDaysAgo = new Date(now.getTime() - 3 * 86400 * 1000).toISOString();
  assert.equal(formatTimeAgo(threeDaysAgo), "3d ago");
});
