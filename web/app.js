const $ = (id) => document.getElementById(id),
  M = Music,
  el = (tag, txt = "") => {
    let e = document.createElement(tag);
    e.textContent = txt;
    return e;
  };
let data,
  token,
  url,
  selected,
  delta = 0,
  units = [];
const audio = $("audio");
function options(id, list) {
  $(id).replaceChildren(...list.map((k) => new Option(k, k)));
}
function keyChange() {
  const k = $("key").value;
  options(
    "target",
    M.keys.filter((n) => n.endsWith("m") === k.endsWith("m")),
  );
  $("target").value = k;
  render();
}
$("key").onchange = keyChange;
$("target").onchange = $("nums").onchange = render;
function clear() {
  if (token) fetch("/api/jobs/" + token, { method: "DELETE" }).catch(() => {});
  $("note").textContent = $("ref").value = "";
  token = null;
  stopLoop();
  data = null;
  units = [];
  $("result").hidden = true;
  $("playinfo").before(audio);
  $("intake").hidden = false;
  $("focus").hidden = $("importToggle").hidden = true;
  focusMode(false);
  $("msg").textContent = "";
  $("sheet").replaceChildren();
  $("editor").replaceChildren();
}
$("file").onchange = () => {
  clear();
  if (url) URL.revokeObjectURL(url);
  let f = $("file").files[0];
  $("playinfo").textContent = "";
  const parts = (f?.name || "")
    .replace(/\.[^.]+$/, "")
    .replace(/\s+\d{4}-\d\d-\d\d.*$/, "")
    .split(/\s+[-–—]\s+/);
  $("trackName").value = parts[0] || "";
  $("artist").value = parts[1] || "";
  if (f) audio.src = url = URL.createObjectURL(f);
};
$("clear").onclick = () => {
  clear();
  audio.pause();
  audio.removeAttribute("src");
  URL.revokeObjectURL(url);
  $("file").value = "";
};
async function req(path, options) {
  let r = await fetch(path, options);
  let j = await r.json();
  if (!r.ok) throw Error(j.detail || "请求失败");
  return j;
}
$("run").onclick = async () => {
  let f = $("file").files[0];
  if (!f || f.size > 350 * 1024 ** 2) {
    $("msg").textContent = "请先选取 350 MB 以内的音视频";
    return;
  }
  clear();
  $("run").disabled = $("file").disabled = true;
  try {
    $("msg").textContent = "上传文件中…";
    let form = new FormData();
    form.append("file", f);
    let source = $("source").value;
    form.append("source", source);
    form.append("fine", $("fine").checked);
    form.append("stem", $("stem").checked);
    if (source === "auto") {
      if (!$("trackName").value.trim() || !$("artist").value.trim())
        throw Error("请填写歌名和歌手");
      form.append("title", $("trackName").value);
      form.append("artist", $("artist").value);
      if (Number.isFinite(audio.duration))
        form.append("length", audio.duration);
    }
    if (source === "local") {
      let l = $("lrc").files[0];
      if (!l || l.size > 60000) throw Error("请选择 60 KB 以内的 LRC 文件");
      form.append("local", await l.text());
    }
    let path = "/api/jobs";
    token = (
      await req(
        path +
          "?mode=" +
          $("mode").value +
          "&seconds=" +
          $("length").value +
          "&lyrics=" +
          (source === "asr"),
        { method: "POST", body: form },
      )
    ).id;
    for (;;) {
      const job = await req(path + "/" + token);
      if (job.status === "error") throw Error(job.message);
      if (job.status === "done") {
        show(job.result, f.name);
        break;
      }
      $("msg").textContent = job.status;
      await new Promise((r) => setTimeout(r, 1300));
    }
  } catch (e) {
    $("msg").textContent = e.message;
  } finally {
    $("run").disabled = $("file").disabled = false;
  }
};
function show(d, title) {
  data = d;
  stopLoop();
  $("timing").hidden = !d.synced?.length;
  $("shift").value = d.shift || 0;
  $("offsetMessage").textContent = "";
  $("result").hidden = false;
  $("song").textContent = title.replace(/\.[a-z0-9]{2,5}$/i, "").replace(/\s+\d{4}-\d\d-\d\d.*$/, "");
  $("result").querySelector(".bar").after(audio);
  $("intake").hidden = true;
  $("focus").hidden = $("importToggle").hidden = false;
  $("breaks").hidden = !d.words.length;
  $("breaks").open = false;
  window.scrollTo(0, 0);
  $("msg").textContent = "已分析 " + d.duration.toFixed(1) + " 秒";
  $("warn").textContent =
    d.warning || "自动听写与换和弦位置为估计，可展开下方校对。";
  history32 = [];
  reviewIndex = -1;
  options("key", M.keys);
  $("key").value = d.key || "C";
  keyChange();
  edit();
}
function edit() {
  $("editor").replaceChildren();
  for (let line of data.lines)
    for (let u of line) {
      let group = el("div");
      group.className = "edit";
      group.append(el("small", u.start.toFixed(1) + "s"));
      if (u.chord) {
        let b = el("button", u.chord);
        b.onclick = () => openChord(u.idx);
        group.append(b);
      }
      let field = el("input");
      field.value = u.text;
      field.oninput = () => {
        u.text = field.value;
        render();
      };
      group.append(field);
      $("editor").append(group);
    }
}
function render() {
  if (!data) return;
  $("meta").textContent =
    {
      simple: "ChordNet · 弹唱",
      rich: "ChordNet · 扩展",
      template: "频谱模板",
    }[data.mode] +
    "　/　" +
    data.rows.filter((r) => r.chord !== "N").length +
    " 段和弦　/　" +
    data.rows.filter((r) => r.review).length +
    " 段待核对";

  $("undo").disabled = !history32.length;
  $("reviewNext").disabled = !data.rows.some((r) => r.hints?.length);

  let key = $("key").value;
  delta = M.keys.indexOf($("target").value) - M.keys.indexOf(key);
  $("sheet").replaceChildren();
  units = [];
  timeline(key);
  tools4();
  let lines = M.render(data.lines, key, delta);
  if (!data.words.length) {
    const chords = lines.flat();
    lines = [];
    for (let i = 0; i < chords.length; i += 4)
      lines.push(chords.slice(i, i + 4));
  }
  $("sheet").className = data.words.length ? "" : "grid";
  for (let line of lines) {
    let box = el("div");
    box.className = "line";
    box.dataset.time = clock(line[0].start);
    box.dataset.start = line[0].start;
    for (let u of line) {
      let e = el("span");
      e.className = "unit";
      let b = el("b");
      if (u.name) {
        let btn = el("button", u.name);
        btn.onclick = () => openChord(u.idx);
        b.append(
          btn,
          el(
            "i",
            ($("nums").checked ? u.num + "级" : "") + (u.review ? " ·" : ""),
          ),
        );
        units.push([u.start, e, u.idx]);
      }
      let w = el("button", !data.words.length ? clock(u.start) : u.text);
      w.onclick = () => {
        audio.currentTime = u.start;
        audio.play().catch(() => {});
      };
      e.append(b, w);
      box.append(e);
    }
    $("sheet").append(box);
  }
  if (!units.length) $("sheet").prepend(el("p", "未识别出明确和弦"));
}
let last = -1;
function clock(t) {
  return Math.floor(t / 60) + ":" + (t % 60).toFixed(1).padStart(4, "0");
}
function timeline(key) {
  const box = $("timeline");
  box.replaceChildren();
  last = -1;
  data.rows.forEach((r, i) => {
    const tick = el("div");
    tick.className = "tick";
    tick.style.width = Math.max(108, (r.end - r.start) * 61) + "px";
    const time = el("button", "▷ " + clock(r.start));
    time.onclick = () => {
      audio.currentTime = r.start;
      audio.play().catch(() => {});
    };
    const c = el(
      "button",
      M.shift(r.chord, delta) + (r.hints?.length ? " ◇" : r.review ? " ·" : ""),
    );
    c.className = "symbol";
    c.onclick = () => openChord(i);
    tick.append(
      time,
      c,
      el(
        "small",
        ($("nums").checked && r.chord !== "N"
          ? M.degree(r.chord, key) + "级 · "
          : "") +
          (r.end - r.start).toFixed(1) +
          "s",
      ),
    );
    box.append(tick);
  });
  sync();
}
function sync() {
  if (!data) return;
  const i = data.rows.findIndex(
    (r) => r.start <= audio.currentTime && audio.currentTime < r.end,
  );
  if (i === last) return;
  let box = $("timeline");
  if (last >= 0) box.children[last]?.classList.remove("hot");
  last = i;
  if (i < 0) {
    $("now").textContent = "已超出识别时段";
    return;
  }
  let t = box.children[i],
    r = data.rows[i];
  t.classList.add("hot");
  $("now").textContent =
    clock(r.start) +
    "　" +
    M.shift(r.chord, delta) +
    "　→　" +
    (data.rows[i + 1] ? M.shift(data.rows[i + 1].chord, delta) : "结束");
  if ($("track").checked)
    box.scrollLeft = t.offsetLeft - box.offsetLeft - box.clientWidth * 0.28;
}
$("pause").onclick = () =>
  audio.paused ? audio.play().catch(() => {}) : audio.pause();
audio.onerror = () => {
  if (audio.hasAttribute("src"))
    $("playinfo").textContent =
      "浏览器无法试听此格式，仍可识别。建议使用 MP3 或 MP4（AAC）。";
};
audio.ontimeupdate = () => {
  sync();
  units.forEach(([t, e, i]) =>
    e.classList.toggle(
      "hot",
      audio.currentTime >= t && audio.currentTime < data.rows[i].end,
    ),
  );
};
function openChord(i) {
  stopLoop();
  selected = i;
  let row = data.rows[i],
    name = M.shift(row.chord, delta),
    d = M.diagram(name);
  $("title").textContent = name;
  $("chart").replaceChildren();
  $("chord").value = row.chord;
  $("err").textContent = "";
  $("alt").textContent =
    (row.recovered ? "重复乐句推断，请试听。" : "") +
    "原调备选：" +
    row.alternatives.join(" / ");
  if (d) {
    let a = el("div");
    a.className = "neck";
    for (let m of d.marks) {
      let s = el("span", m.s || "●");
      s.style.left = m.x + "%";
      s.style.top = m.s ? "-12%" : m.y + "%";
      a.append(s);
    }
    $("chart").append(
      a,
      el("small", "第 " + d.base + " 品起 · 六弦到一弦 · × 不弹 ○ 空弦"),
    );
  } else $("chart").textContent = "暂无核对过的指法";
  prepare(row);
  if (row.secondRoot)
    $("alt").textContent += " · CREMA 倾向根音 " + row.secondRoot;
  if (row.inserted) $("alt").textContent += " · 补出的短和弦，建议试听";
  $("dialog").showModal();
}
$("cancel").onclick = () => $("dialog").close();
$("apply").onclick = () => {
  let c = $("chord").value.trim();
  if (!M.valid(c) || c === "N") {
    $("err").textContent = "请填写标准和弦，例如 F#/A#";
    return;
  }
  data.rows[selected].chord = c;
  data.rows[selected].review = false;
  delete data.rows[selected].secondRoot;
  delete data.rows[selected].inserted;
  delete data.rows[selected].hints;
  if (!data.lines.flat().some((u) => u.idx === selected)) {
    let r = data.rows[selected],
      u = { chord: c, start: r.start, idx: selected, review: false, text: "—" };
    let line = data.lines.find((l) => l.some((x) => x.start > r.start));
    if (line)
      line.splice(
        line.findIndex((x) => x.start > r.start),
        0,
        u,
      );
    else data.lines.push([u]);
  }
  for (let u of data.lines.flat())
    if (u.idx === selected) {
      u.chord = c;
      u.review = false;
    }
  $("dialog").close();
  render();
  edit();
};
function save(name, text) {
  let a = el("a");
  a.href = URL.createObjectURL(new Blob([text]));
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 3000);
}
$("save").onclick = () =>
  save(
    "score.json",
    JSON.stringify(
      {
        key: $("key").value,
        target: $("target").value,
        lines: M.render(data.lines, $("key").value, delta),
        rows: data.rows,
      },
      null,
      2,
    ),
  );
$("csv").onclick = () =>
  save(
    "chords.csv",
    "\ufeff开始秒,结束秒,原调,弹唱和弦,级数\n" +
      data.rows
        .map((r) =>
          [
            r.start,
            r.end,
            r.chord,
            M.shift(r.chord, delta),
            M.degree(r.chord, $("key").value),
          ].join(","),
        )
        .join("\n"),
  );
$("print").onclick = () => window.print();
$("align").onclick = async () => {
  let id = token;
  try {
    let j = await req("/api/jobs/" + id + "/align", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: $("ref").value.trim() }),
    });
    if (id !== token) return;
    data.words = j.words;
    data.lines = await reflow(data.rows);
    history32 = [];
    for (let u of data.lines.flat())
      if (u.idx >= 0) {
        let r = data.rows[u.idx];
        u.chord = r.chord;
        u.review = r.review;
      }
    render();
    edit();
    $("note").textContent = "已重新对齐，请试听核对";
  } catch (e) {
    $("note").textContent = e.message;
  }
};

$("source").onchange = () => {
  $("online").hidden = $("source").value !== "auto";
  $("local").hidden = $("source").value !== "local";
};
$("source").onchange();
$("adjust").onclick = async () => {
  const id = token;
  try {
    const value = $("shift").valueAsNumber;
    if (!Number.isFinite(value)) throw Error("请填写秒数");
    const j = await req("/api/jobs/" + id + "/offset?shift=" + value, {
      method: "POST",
      body: "",
    });
    if (token !== id) return;
    data.words = j.words;
    data.lines = await reflow(data.rows);
    history32 = [];
    data.shift = j.shift;
    for (let u of data.lines.flat())
      if (u.idx >= 0) {
        u.chord = data.rows[u.idx].chord;
        u.review = data.rows[u.idx].review;
      }
    render();
    edit();
    $("offsetMessage").textContent = "已重新排谱";
  } catch (e) {
    $("offsetMessage").textContent = e.message;
  }
};
$("anchor").onclick = () => {
  $("shift").value = (audio.currentTime - data.synced[0][0]).toFixed(2);
  $("adjust").click();
};

let history32 = [],
  reviewIndex = -1,
  stopAt = null;
$("reviewNext").onclick = () => {
  const n = data.rows.length;
  for (let j = 1; j <= n; j++) {
    let i = (reviewIndex + j) % n;
    if (data.rows[i].hints?.length) {
      reviewIndex = i;
      openChord(i);
      $("splitPanel").open = true;
      break;
    }
  }
};
function prepare(r) {
  const panel = $("splitPanel");
  panel.hidden = r.end - r.start < 0.45 || r.chord === "N";
  panel.open = false;
  $("after").value = "";
  $("ideas").replaceChildren(
    el(
      "small",
      clock(r.start) +
        " – " +
        clock(r.end) +
        (r.hints?.length
          ? " · 点击候选填入，试听后再决定"
          : " · 没有稳定候选，可手动选择"),
    ),
  );
  for (let e of [$("point"), $("slider")]) {
    e.min = (Math.ceil((r.start + 0.2) * 100) / 100).toFixed(2);
    e.max = (Math.floor((r.end - 0.2) * 100) / 100).toFixed(2);
    e.value = ((r.start + r.end) / 2).toFixed(2);
  }
  for (let h of r.hints || []) {
    let b = el(
      "button",
      clock(h.at) + "　" + h.left + " → " + h.right + " · " + h.why,
    );
    b.onclick = () => {
      $("point").value = $("slider").value = h.at;
      $("chord").value = h.left;
      $("after").value = h.right;
      listen();
    };
    $("ideas").append(b);
  }
}
$("slider").oninput = () => {
  $("point").value = $("slider").value;
};
$("point").oninput = () => {
  $("slider").value = $("point").value;
};
$("here").onclick = () => {
  $("point").value = $("slider").value = audio.currentTime.toFixed(2);
  audio.pause();
  stopAt = null;
};
function listen() {
  if (stopAt != null && !audio.paused) {
    audio.pause();
    stopAt = null;
    return;
  }
  let r = data.rows[selected],
    t = +$("slider").value;
  audio.currentTime = Math.max(r.start, t - 2);
  stopAt = Math.min(r.end, t + 2);
  audio.play().catch(() => {
    $("err").textContent = "当前文件无法试听";
    stopAt = null;
  });
}
$("listen").onclick = listen;
audio.addEventListener("timeupdate", () => {
  if (stopAt !== null && audio.currentTime >= stopAt) {
    audio.pause();
    stopAt = null;
  }
});
$("dialog").onclose = () => {
  if (stopAt !== null) audio.pause();
  stopAt = null;
};
async function reflow(rows) {
  const j = await req("/api/jobs/" + token + "/layout", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ rows }),
  });
  return j.lines;
}
$("split").onclick = async () => {
  const i = selected,
    r = data.rows[i],
    t = $("point").valueAsNumber,
    a = $("chord").value.trim(),
    b = $("after").value.trim();
  if (!Number.isFinite(t) || t < r.start + 0.1999 || t > r.end - 0.1999) {
    $("err").textContent = "请选择本段内部的时间，两侧至少保留 0.2 秒";
    return;
  }
  if (!M.valid(a) || !M.valid(b) || a === b || a === "N" || b === "N") {
    $("err").textContent = "请填入两个不同的有效原调和弦";
    return;
  }
  if (
    data.words.length &&
    !confirm("拆分会根据时间戳重排歌词，单独手改的字会被重置。继续吗？")
  )
    return;
  const rows = data.rows.slice();
  const make = (start, end, chord) => ({
    start,
    end,
    chord,
    review: false,
    alternatives: [],
    hints: (r.hints || []).filter(
      (h) => h.at > start + 0.4 && h.at < end - 0.4,
    ),
  });
  rows.splice(i, 1, make(r.start, t, a), make(t, r.end, b));
  const id = token;
  $("split").disabled = true;
  try {
    const lines = await reflow(rows);
    if (token !== id) return;
    history32.push(structuredClone({ rows: data.rows, lines: data.lines }));
    if (history32.length > 10) history32.shift();
    data.rows = rows;
    data.lines = lines;
    $("dialog").close();
    render();
    edit();
  } catch (e) {
    $("err").textContent = e.message;
  } finally {
    $("split").disabled = false;
  }
};
$("undo").onclick = () => {
  if (!history32.length) return;
  Object.assign(data, history32.pop());
  render();
  edit();
};

let cycle = null;
function stopLoop() {
  cycle = null;
  $("loop").textContent = "循环本段";
}
$("loop").onclick = () => {
  if (cycle) {
    stopLoop();
    return;
  }
  if (last < 0) return;
  cycle = data.rows[last];
  audio.currentTime = cycle.start;
  $("loop").textContent = "结束循环";
  audio.play().catch(stopLoop);
};
audio.addEventListener("timeupdate", () => {
  if (cycle && audio.currentTime >= cycle.end - 0.05)
    audio.currentTime = cycle.start;
});
$("speed").onchange = () => (audio.playbackRate = Number($("speed").value));
$("mode").onchange = () => {
  let disabled = $("mode").value === "template";
  $("stem").disabled = $("fine").disabled = disabled;
  if (disabled) $("stem").checked = false;
};
$("stem").onchange = () => {
  if ($("stem").checked) $("fine").checked = true;
};
$("fine").onchange = () => {
  if (!$("fine").checked) $("stem").checked = false;
};
function tools4() {
  let s = data.stats || {},
    stats = $("stats");
  stats.replaceChildren();
  if (s.bpm !== undefined) {
    for (let item of [
      s.bpm ? s.bpm + " BPM" : "节拍不确定",
      "双模型复核",
      s.snapped + " 处节拍微调",
      s.inserted + " 处补弦",
      s.separated ? "已分离人声" : "原音分析",
    ])
      stats.append(el("span", item));
  }
  if (s.note) stats.append(el("p", s.note));
  const checks = $("checklist"),
    issues = data.rows
      .map((r, i) => [r, i])
      .filter(([r]) => r.secondRoot || r.inserted);
  checks.replaceChildren();
  if (issues.length) {
    let fold = el("details");
    fold.append(
      el("summary", "优先试听 · " + issues.length + " 处模型分歧或补弦"),
    );
    for (let [r, i] of issues) {
      let b = el(
        "button",
        clock(r.start) +
          "  " +
          r.chord +
          "  " +
          (r.inserted ? "补弦" : "另一根音 " + r.secondRoot),
      );
      b.onclick = () => {
        stopLoop();
        audio.currentTime = Math.max(0, r.start - 0.6);
        audio.play().catch(() => {});
        openChord(i);
      };
      fold.append(b);
    }
    checks.append(fold);
  }
  let strip = $("shapes");
  strip.replaceChildren();
  const seen = new Set();
  data.rows.forEach((r, i) => {
    let name = M.shift(r.chord, delta);
    if (seen.has(name) || name === "N") return;
    seen.add(name);
    let d = M.diagram(name);
    if (!d) return;
    let chip = el("button", name);
    chip.onclick = () => openChord(i);
    let grid = el("div");
    grid.className = "chordGrid";
    for (let m of d.marks) {
      let dot = el("span", m.s || "●");
      dot.style.left = m.x + "%";
      dot.style.top = m.s ? "-16%" : m.y + "%";
      grid.append(dot);
    }
    chip.append(grid, el("small", d.base + " 品起"));
    strip.append(chip);
  });
}

function focusMode(enabled) {
  document.body.classList.toggle("focus", enabled);
  $("focus").textContent = enabled ? "退出专注" : "专注读谱";
}
$("focus").onclick = () => focusMode(!document.body.classList.contains("focus"));
$("importToggle").onclick = () => {
  focusMode(false);
  $("intake").hidden = !$("intake").hidden;
  window.scrollTo(0, 0);
};
$("breaks").ontoggle = () => {
  if ($("breaks").open && data && !$("ref").value)
    $("ref").value = data.lines.map(line =>
      line.map(u => u.text === "—" ? "" : u.text).join("").trim()
    ).filter(Boolean).join("\n");
};
audio.addEventListener("timeupdate", () => {
  if (!data || !data.words.length) return;
  const rows = [...$("sheet").children].filter(l => l.dataset.start);
  const now = rows.filter(l => +l.dataset.start <= audio.currentTime).pop();
  const old = $("sheet").querySelector(".current");
  if (now === old) return;
  old?.classList.remove("current");
  if (now && audio.currentTime < data.duration) {
    now.classList.add("current");
    if (!audio.paused && $("track").checked && document.body.classList.contains("focus"))
      now.scrollIntoView({block:"center", behavior:"smooth"});
  }
});
