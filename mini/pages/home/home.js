const M = require("../../lib/music"),
  api = require("../../config");
Page({
  data: {
    keys: M.keys,
    targets: M.notes,
    key: "C",
    target: "C",
    lines: [],
    msg: "",
    rich: false,
    asr: false,
    full: false,
    busy: false,
  },
  onLoad() {
    this.audio = wx.createInnerAudioContext();
    this.audio.onError(() =>
      wx.showToast({ title: "设备无法试听该格式", icon: "none" }),
    );
  },
  onUnload() {
    this.stop();
    this.audio.destroy();
  },
  stop() {
    clearTimeout(this.timer);
    if (this.task) this.task.abort();
    if (this.id) wx.request({ url: api + "/" + this.id, method: "DELETE" });
    this.id = null;
    this.version = (this.version || 0) + 1;
  },
  reset() {
    this.stop();
    this.audio.stop();
    this.raw = null;
    this.setData({
      lines: [],
      msg: "",
      busy: false,
      ref: "",
      demo: false,
      file: null,
      editing: false,
      ready: false,
    });
  },
  toggle(e) {
    this.setData({ [e.currentTarget.dataset.k]: e.detail.value });
  },
  example() {
    this.reset();
    this.raw = {lines: JSON.parse(JSON.stringify(require("../../example"))), rows: []};
    this.setData({ demo:true, ready:true, msg:"离线示例 · 可转调、查看指法和复制谱面" });
    this.setKey("C");
  },
  choose() {
    wx.chooseMessageFile({
      count: 1,
      type: "all",
      extension: ["mp3", "wav", "m4a", "flac","mp4","mov","webm","mkv"],
      success: (r) => {
        this.reset();
        let file = r.tempFiles[0];
        if (file.size > 350 * 1024 * 1024) return this.fail("文件超过 350 MB");
        this.audio.src = file.path;
        this.setData({ file });
      },
    });
  },
  fail(msg) {
    this.setData({ busy: false, msg });
  },
  run() {
    wx.showModal({
      title: "生成弹唱谱",
      content:
        "确认有权使用此音频，并同意上传至服务端分析。音频解码后删除，结果暂存约 30 分钟。",
      success: (r) => {
        if (!r.confirm || !this.data.file) return;
        this.stop();
        let v = this.version,
          d = this.data;
        this.setData({ busy: true, msg: "正在上传…", ready: false, lines: [] });
        this.task = wx.uploadFile({
          url:
            api +
            "?seconds=" +
            (d.full ? 600 : 30) +
            "&mode=" +
            (d.rich ? "rich" : "simple") +
            "&lyrics=" +
            d.asr,
          formData: {fine:"true"},
          name: "file",
          filePath: d.file.path,
          success: (r) => {
            if (v !== this.version) return;
            try {
              let j = JSON.parse(r.data);
              if (!j.id) return this.fail(j.detail || "上传失败");
              this.id = j.id;
              this.poll(v);
            } catch (e) {
              this.fail("服务器返回异常");
            }
          },
          fail: () => {
            if (v === this.version) this.fail("上传失败，请检查网络和接口域名");
          },
        });
      },
    });
  },
  poll(v) {
    wx.request({
      url: api + "/" + this.id,
      success: (r) => {
        if (v !== this.version) return;
        let j = r.data;
        if (r.statusCode !== 200 || j.status === "error")
          return this.fail(j.message || j.detail || "请求失败");
        if (j.status === "done") {
          this.raw = j.result;
          this.setData({
            msg: this.raw.warning || "点和弦查指法，点歌词试听，长按歌词修改。",
            ready: true,
            busy: false,
          });
          this.setKey(this.raw.key || "C");
        } else {
          this.setData({ msg: j.status });
          this.timer = setTimeout(() => this.poll(v), 1600);
        }
      },
      fail: () => {
        if (v === this.version) this.fail("网络中断，请重试");
      },
    });
  },
  setKey(key) {
    this.setData({
      key,
      target: key,
      targets: M.keys.filter((k) => k.endsWith("m") === key.endsWith("m")),
    });
    this.draw();
  },
  original(e) {
    this.setKey(M.keys[e.detail.value]);
  },
  transpose(e) {
    this.setData({ target: this.data.targets[e.detail.value] });
    this.draw();
  },
  draw() {
    let { key, target } = this.data;
    this.setData({
      lines: M.render(
        this.raw.lines,
        key,
        M.keys.indexOf(target) - M.keys.indexOf(key),
      ),
    });
  },
  seek(e) {
    if (this.data.demo) return;
    this.audio.seek(+e.currentTarget.dataset.t);
    this.audio.play();
  },
  pause() {
    this.audio.pause();
  },
  edit(e) {
    let { i, j } = e.currentTarget.dataset,
      u = this.data.lines[i][j];
    this.pos = [i, j];
    this.setData({
      editing: true,
      c: u.chord,
      w: u.text,
      has: !!u.chord,
      chart: u.name ? M.diagram(u.name) : null,
      name: u.name,
    });
  },
  close() {
    this.setData({ editing: false });
  },
  save() {
    let [i, j] = this.pos,
      u = this.raw.lines[i][j],
      c = this.data.c.trim();
    if (u.chord) {
      if (!M.valid(c) || c === "N")
        return wx.showToast({ title: "请检查原调和弦", icon: "none" });
      u.chord = c;
      u.review = false;
      if (!this.data.demo) Object.assign(this.raw.rows[u.idx], { chord: c, review: false });
    }
    u.text = this.data.w;
    this.close();
    this.draw();
  },
  align() {
    let id = this.id;
    if (!this.data.ref) return;
    wx.request({
      url: api + "/" + id + "/align",
      method: "POST",
      data: { text: this.data.ref },
      success: (r) => {
        if (id !== this.id) return;
        if (!r.data.lines) return this.fail(r.data.detail || "对齐失败");
        this.raw.lines = r.data.lines;
        for (let l of this.raw.lines)
          for (let u of l)
            if (u.idx >= 0) {
              let row = this.raw.rows[u.idx];
              u.chord = row.chord;
              u.review = row.review;
            }
        this.draw();
        this.setData({ msg: "重新对齐完成，请试听核对" });
      },
      fail: () => this.fail("网络中断"),
    });
  },
  copy() {
    wx.setClipboardData({
      data: this.data.lines
        .map((l) =>
          l.map((u) => (u.name ? "[" + u.name + "]" : "") + u.text).join(""),
        )
        .join("\n"),
    });
  },
});
