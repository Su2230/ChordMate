const m = require("../mini/lib/music"),
  assert = require("node:assert/strict");
assert.equal(m.shift("F#/A#", 1), "G/B");
assert.equal(m.degree("G#m", "B"), "6");
assert.equal(m.degree("G/B", "C"), "5");
assert.ok(m.diagram("F#/A#"));
assert.ok(!m.valid("<script>"));
