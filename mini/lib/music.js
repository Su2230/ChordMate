const notes = "C C# D D# E F F# G G# A A# B".split(" ");
const keys = notes.concat(notes.map((n) => n + "m"));
const flats = "C Db D Eb E F Gb G Ab A Bb B".split(" ");
const pc = (n) => (notes.includes(n) ? notes.indexOf(n) : flats.indexOf(n));
function shift(c, d, flat = false) {
  if (!c || c === "N") return c;
  return c.replace(
    /(^|\/)([A-G][#b]?)/g,
    (_, p, n) => p + (flat ? flats : notes)[(pc(n) + d + 24) % 12],
  );
}
function degree(c, key) {
  if (!c || c === "N" || !key) return "";
  let k = key.replace(/m$/, ""),
    n = c.match(/^[A-G][#b]?/);
  if (!n) return "";
  return (
    key.endsWith("m")
      ? "1 ♭2 2 3 ♯3 4 ♭5 5 6 ♯6 7 ♯7"
      : "1 ♭2 2 ♭3 3 4 ♭5 5 ♭6 6 ♭7 7"
  ).split(" ")[(pc(n[0]) - pc(k) + 12) % 12];
}
const parse =
  /^(N|[A-G][#b]?(?:m7b5|mMaj7|maj7|maj9|dim7|dim|aug|sus2|sus4|add9|m|m6|m7|m9|5|6|7|9|11|13|7b9|7#5)?(?:\/[A-G][#b]?)?)$/;
function valid(c) {
  return parse.test(c) && !/(B#|E#|Cb|Fb)/.test(c);
}
function render(lines, key, d) {
  return lines.map((line) =>
    line.map((a) => ({
      ...a,
      name: shift(a.chord, d),
      num: degree(a.chord, key),
    })),
  );
}
const open = {
  C: "x32010",
  G: "320003",
  "G/B": "x20033",
  "F#/A#": "x14322",
  D: "xx0232",
  E: "022100",
  A: "x02220",
  Am: "x02210",
  Em: "022000",
  Dm: "xx0231",
  B7: "x21202",
  G7: "320001",
  C7: "x32310",
  D7: "xx0212",
  Am7: "x02010",
  Cmaj7: "x32000",
};
function shape(c) {
  c = shift(c, 0);
  if (open[c]) return [...open[c]].map((v) => (v === "x" ? -1 : +v));
  const m = /^([A-G]#?)(.*)$/.exec(c);
  if (!m) return null;
  const kinds = {
    "": ["022100", "x02220"],
    m: ["022000", "x02210"],
    7: ["020100", "x02020"],
    m7: ["020000", "x02010"],
    maj7: ["021100", "x02120"],
    5: ["022xxx", "x022xx"],
    sus4: ["022200", "x02230"],
  };
  // Movable voicings: base root, then strings low E to high E.
  const extra = {
    dim: ["A", "x0121x"],
    dim7: ["A", "x01212"],
    m7b5: ["A", "x0101x"],
    aug: ["A", "x03221"],
    sus2: ["A", "x02200"],
    mMaj7: ["A", "x02110"],
    6: ["A", "x02222"],
    m6: ["A", "x02212"],
    add9: ["C", "x32033"],
    9: ["C", "x32333"],
    m9: ["C", "x3133x"],
    maj9: ["C", "x3243x"],
  };
  if (extra[m[2]]) {
    let [root, form] = extra[m[2]],
      offset = (pc(m[1]) - pc(root) + 12) % 12;
    return [...form].map((x) => (x === "x" ? -1 : +x + offset));
  }
  const pair = kinds[m[2]];
  if (!pair) return null;
  const i = pc(m[1]),
    a = (i + 8) % 12,
    b = (i + 3) % 12;
  return [...pair[a <= b ? 0 : 1]].map((x) =>
    x === "x" ? -1 : +x + Math.min(a, b),
  );
}
function diagram(c) {
  const a = shape(c);
  if (!a) return null;
  const base = Math.max(1, Math.max(...a) - 3);
  return {
    base,
    marks: a.map((f, i) => ({
      x: i * 20,
      y: (f - base + 0.5) * 25,
      s: f < 0 ? "×" : f === 0 ? "○" : "",
    })),
  };
}
const api = { keys, notes, shift, degree, render, valid, diagram };
if (typeof module !== "undefined") module.exports = api;
else window.Music = api;
