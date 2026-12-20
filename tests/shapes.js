const M = require("../mini/lib/music"),
  assert = require("node:assert/strict");
const tones = {
  "": [0, 4, 7],
  m: [0, 3, 7],
  dim: [0, 3, 6],
  dim7: [0, 3, 6, 9],
  m7b5: [0, 3, 6, 10],
  aug: [0, 4, 8],
  sus2: [0, 2, 7],
  sus4: [0, 5, 7],
  mMaj7: [0, 3, 7, 11],
  maj7: [0, 4, 7, 11],
  m7: [0, 3, 7, 10],
  7: [0, 4, 7, 10],
  6: [0, 4, 7, 9],
  m6: [0, 3, 7, 9],
  5: [0, 7],
  add9: [0, 2, 4, 7],
  9: [0, 2, 4, 7, 10],
  m9: [0, 2, 3, 10],
  maj9: [0, 2, 4, 11],
};
for (let i = 0; i < 12; i++)
  for (let [k, v] of Object.entries(tones)) {
    let c = M.notes[i] + k,
      d = M.diagram(c),
      p = [];
    assert.ok(d, c);
    d.marks.forEach(({ s, y }, j) => {
      if (s === "×") return;
      let f = s ? 0 : d.base + y / 25 - 0.5;
      if (!s) assert(y > 0 && y < 100, c);
      p.push(([4, 9, 2, 7, 11, 4][j] + f - i + 12) % 12);
    });
    assert.deepEqual(new Set(p), new Set(c === "C7" ? [0, 4, 10] : v), c);
  }
