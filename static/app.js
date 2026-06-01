const pianoDegrees = [
  { degree: 1, label: "1", solfege: "Do", note: "C" },
  { degree: 2, label: "2", solfege: "Re", note: "D" },
  { degree: 3, label: "3", solfege: "Mi", note: "E" },
  { degree: 4, label: "4", solfege: "Fa", note: "F" },
  { degree: 5, label: "5", solfege: "So", note: "G" },
  { degree: 6, label: "6", solfege: "La", note: "A" },
  { degree: 7, label: "7", solfege: "Si", note: "B" },
];

const pianoOctaves = [
  { choice: 1, label: "1", title: "低八度", octave: "C3-B3" },
  { choice: 2, label: "2", title: "中央C", octave: "C4-B4" },
  { choice: 3, label: "3", title: "高八度", octave: "C5-B5" },
];

const modeTitles = { drums: "Drums", piano: "Piano", guitar: "Guitar" };

const els = {
  audioStart: document.querySelector("#audioStart"),
  modeTitle: document.querySelector("#modeTitle"),
  fpsValue: document.querySelector("#fpsValue"),
  handsValue: document.querySelector("#handsValue"),
  volumeSlider: document.querySelector("#volumeSlider"),
  volumeValue: document.querySelector("#volumeValue"),
  eventLog: document.querySelector("#eventLog"),
  cameraMask: document.querySelector("#cameraMask"),
  switchBanner: document.querySelector("#switchBanner"),
  pianoOverlay: document.querySelector("#pianoOverlay"),
  pianoWheelLayer: document.querySelector("#pianoWheelLayer"),
  chordName: document.querySelector("#chordName"),
  transposeName: document.querySelector("#transposeName"),
  pianoBoard: document.querySelector("#pianoBoard"),
  instrumentSurface: document.querySelector("#instrumentSurface"),
  panels: [...document.querySelectorAll(".mode-panel")],
  tabs: [...document.querySelectorAll(".mode-tabs button")],
  guitarRoots: [...document.querySelectorAll(".guitar-root-panel button")],
  qualities: [...document.querySelectorAll(".chord-wheel span")],
};

class WebSynth {
  constructor() {
    this.context = null;
    this.master = null;
    this.volume = 0.75;
    this.enabled = false;
    this.sustainKey = "";
    this.sustainNodes = [];
    this.sampleBuffers = {};
    this.samplesReady = false;
    this.samplesLoading = null;
  }

  async start() {
    if (!this.context) {
      this.context = new AudioContext();
      this.master = this.context.createGain();
      this.master.gain.value = this.volume;
      this.master.connect(this.context.destination);
    }
    if (this.context.state === "suspended") await this.context.resume();
    this.enabled = true;
    await this.loadSamples();
  }

  async loadSamples() {
    if (!this.context) return;
    if (this.samplesReady) return;
    if (this.samplesLoading) return this.samplesLoading;
    this.samplesLoading = fetch("/static/samples/piano_C4.wav")
      .then((res) => {
        if (!res.ok) throw new Error(`sample ${res.status}`);
        return res.arrayBuffer();
      })
      .then((data) => this.context.decodeAudioData(data))
      .then((buffer) => {
        this.sampleBuffers.pianoC4 = buffer;
        this.samplesReady = true;
      })
      .catch(() => {
        this.samplesReady = false;
      });
    return this.samplesLoading;
  }

  setVolume(level) {
    this.volume = Math.max(0, Math.min(1, Number(level)));
    if (this.master && this.context) {
      this.master.gain.setTargetAtTime(this.volume, this.context.currentTime, 0.02);
    }
  }

  trigger(event) {
    this.start();
    if (event.instrument === "drums") this.drum(event.target, event.intensity || 0.7);
    if (event.instrument === "piano") (event.notes || []).forEach((note) => this.note(note, 0.55, event.intensity || 0.7, "piano"));
  }

  startSustain(notes, key, timbre = "guitar") {
    if (!this.enabled || !notes?.length || !this.context || !this.master) return;
    if (this.sustainKey === key) return;
    this.stopSustain();
    if (timbre === "piano") {
      if (this.sampleBuffers.pianoC4) this.startPianoSampleSustain(notes, key);
      else this.startPianoSustain(notes, key);
      return;
    }
    const now = this.context.currentTime;
    this.sustainKey = key;
    this.sustainNodes = notes.map((note, index) => {
      const osc = this.context.createOscillator();
      const gain = this.context.createGain();
      const filter = this.context.createBiquadFilter();
      osc.type = timbre === "guitar" ? "triangle" : "sine";
      osc.frequency.value = noteToFreq(note);
      if (timbre === "guitar") {
        osc.detune.value = index % 2 === 0 ? -4 : 4;
        filter.type = "lowpass";
        filter.frequency.value = 1450;
        filter.Q.value = 0.6;
      } else {
        filter.type = "lowpass";
        filter.frequency.value = 2600;
        filter.Q.value = 0.25;
      }
      gain.gain.setValueAtTime(0.0001, now);
      gain.gain.exponentialRampToValueAtTime(timbre === "guitar" ? (index === 0 ? 0.052 : 0.035) : 0.09, now + 0.06);
      osc.connect(filter);
      filter.connect(gain);
      gain.connect(this.master);
      osc.start(now);
      return { osc, gain };
    });
  }

  startPianoSustain(notes, key) {
    const now = this.context.currentTime;
    this.sustainKey = key;
    this.sustainNodes = notes.map((note) => {
      const freq = noteToFreq(note);
      const output = this.context.createGain();
      const filter = this.context.createBiquadFilter();
      const partials = [
        { ratio: 1, gain: 0.115, detune: 0 },
        { ratio: 2, gain: 0.036, detune: 2 },
        { ratio: 3, gain: 0.018, detune: -3 },
        { ratio: 4, gain: 0.010, detune: 4 },
      ];
      filter.type = "lowpass";
      filter.frequency.value = 3600;
      filter.Q.value = 0.2;
      output.gain.setValueAtTime(0.0001, now);
      output.gain.exponentialRampToValueAtTime(0.12, now + 0.018);
      output.gain.setTargetAtTime(0.045, now + 0.16, 0.9);
      output.connect(filter);
      filter.connect(this.master);
      const oscs = partials.map((part) => {
        const osc = this.context.createOscillator();
        const gain = this.context.createGain();
        osc.type = "sine";
        osc.frequency.value = freq * part.ratio;
        osc.detune.value = part.detune;
        gain.gain.value = part.gain;
        osc.connect(gain);
        gain.connect(output);
        osc.start(now);
        return osc;
      });
      return { oscs, gain: output };
    });
  }

  startPianoSampleSustain(notes, key) {
    const now = this.context.currentTime;
    const baseFreq = noteToFreq("C4");
    this.sustainKey = key;
    this.sustainNodes = notes.map((note) => {
      const source = this.context.createBufferSource();
      const gain = this.context.createGain();
      const filter = this.context.createBiquadFilter();
      source.buffer = this.sampleBuffers.pianoC4;
      source.playbackRate.value = noteToFreq(note) / baseFreq;
      source.loop = true;
      source.loopStart = 0.36;
      source.loopEnd = Math.min(1.55, source.buffer.duration - 0.05);
      filter.type = "lowpass";
      filter.frequency.value = 5200;
      filter.Q.value = 0.25;
      gain.gain.setValueAtTime(0.0001, now);
      gain.gain.exponentialRampToValueAtTime(0.50, now + 0.025);
      gain.gain.setTargetAtTime(0.18, now + 0.18, 1.1);
      source.connect(filter);
      filter.connect(gain);
      gain.connect(this.master);
      source.start(now);
      return { source, gain };
    });
  }

  stopSustain() {
    if (!this.context || !this.sustainNodes.length) {
      this.sustainKey = "";
      return;
    }
    const now = this.context.currentTime;
    this.sustainNodes.forEach(({ osc, oscs, source, gain }) => {
      gain.gain.cancelScheduledValues(now);
      gain.gain.setTargetAtTime(0.0001, now, 0.05);
      (oscs || [osc, source].filter(Boolean)).forEach((item) => item.stop(now + 0.18));
    });
    this.sustainNodes = [];
    this.sustainKey = "";
  }

  note(note, duration, intensity, type) {
    const now = this.context.currentTime;
    const freq = noteToFreq(note);
    const osc = this.context.createOscillator();
    const gain = this.context.createGain();
    const filter = this.context.createBiquadFilter();
    osc.type = type === "guitar" ? "triangle" : "sine";
    osc.frequency.value = freq;
    filter.type = "lowpass";
    filter.frequency.value = type === "guitar" ? 1500 : 2600;
    gain.gain.setValueAtTime(0.0001, now);
    gain.gain.exponentialRampToValueAtTime(0.28 * intensity, now + 0.025);
    gain.gain.exponentialRampToValueAtTime(0.0001, now + duration);
    osc.connect(filter);
    filter.connect(gain);
    gain.connect(this.master);
    osc.start(now);
    osc.stop(now + duration + 0.03);
  }

  drum(target, intensity) {
    if (target === "kick") this.kick(intensity);
    else this.noise(target === "snare" ? 0.16 : 0.08, target === "hihat", intensity);
  }

  kick(intensity) {
    const now = this.context.currentTime;
    const osc = this.context.createOscillator();
    const gain = this.context.createGain();
    osc.type = "sine";
    osc.frequency.setValueAtTime(130, now);
    osc.frequency.exponentialRampToValueAtTime(42, now + 0.22);
    gain.gain.setValueAtTime(0.8 * intensity, now);
    gain.gain.exponentialRampToValueAtTime(0.0001, now + 0.28);
    osc.connect(gain);
    gain.connect(this.master);
    osc.start(now);
    osc.stop(now + 0.3);
  }

  noise(duration, high, intensity) {
    const buffer = this.context.createBuffer(1, Math.floor(this.context.sampleRate * duration), this.context.sampleRate);
    const data = buffer.getChannelData(0);
    for (let i = 0; i < data.length; i += 1) {
      const env = Math.exp((-i / data.length) * (high ? 9 : 5));
      data[i] = (Math.random() * 2 - 1) * env * intensity;
    }
    const source = this.context.createBufferSource();
    const filter = this.context.createBiquadFilter();
    const gain = this.context.createGain();
    source.buffer = buffer;
    filter.type = high ? "highpass" : "bandpass";
    filter.frequency.value = high ? 6200 : 1800;
    gain.gain.value = high ? 0.32 : 0.52;
    source.connect(filter);
    filter.connect(gain);
    gain.connect(this.master);
    source.start();
  }
}

const synth = new WebSynth();
let socket = null;
let socketConnected = false;
let currentMode = "drums";

function buildPiano() {
  els.pianoBoard.innerHTML = "";
  buildPianoWheel(null);
}

function buildPianoWheel(wheel) {
  if (!els.pianoWheelLayer || els.pianoWheelLayer.children.length) return;
  const model = wheel || {
    center: [0.25, 0.52],
    radius: 0.24,
    sectors: pianoDegrees.map((item) => ({ degree: item.degree, label: item.solfege })),
  };
  const [cx, cy] = model.center;
  const radius = model.radius;
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.classList.add("piano-wheel");
  svg.setAttribute("viewBox", "0 0 100 100");
  svg.style.left = `${(cx - radius) * 100}%`;
  svg.style.top = `${(cy - radius) * 100}%`;
  svg.style.width = `${radius * 200}%`;
  svg.style.height = `${radius * 200}%`;

  const sectorSize = 360 / 7;
  (model.sectors || []).forEach((sector, index) => {
    const start = -90 - sectorSize / 2 + index * sectorSize;
    const end = start + sectorSize;
    const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
    path.classList.add("piano-wheel-sector");
    path.dataset.degree = String(sector.degree);
    path.setAttribute("d", sectorPath(50, 50, 47, start, end));
    svg.appendChild(path);

    const labelAngle = start + sectorSize / 2;
    const label = polarPoint(50, 50, 30, labelAngle);
    const text = document.createElementNS("http://www.w3.org/2000/svg", "text");
    text.classList.add("piano-wheel-label");
    text.dataset.degree = String(sector.degree);
    text.setAttribute("x", label.x);
    text.setAttribute("y", label.y);
    text.textContent = sector.label;
    svg.appendChild(text);
  });

  const centerDot = document.createElementNS("http://www.w3.org/2000/svg", "circle");
  centerDot.classList.add("piano-wheel-center");
  centerDot.setAttribute("cx", "50");
  centerDot.setAttribute("cy", "50");
  centerDot.setAttribute("r", "8");
  svg.appendChild(centerDot);
  els.pianoWheelLayer.appendChild(svg);
}

function polarPoint(cx, cy, radius, degrees) {
  const radians = (degrees * Math.PI) / 180;
  return {
    x: cx + radius * Math.cos(radians),
    y: cy + radius * Math.sin(radians),
  };
}

function sectorPath(cx, cy, radius, startDegrees, endDegrees) {
  const start = polarPoint(cx, cy, radius, startDegrees);
  const end = polarPoint(cx, cy, radius, endDegrees);
  return `M ${cx} ${cy} L ${start.x} ${start.y} A ${radius} ${radius} 0 0 1 ${end.x} ${end.y} Z`;
}

function initSocket() {
  if (!window.io) {
    setInterval(pollState, 250);
    setInterval(pollEvents, 90);
    return;
  }
  socket = io();
  socket.on("connect", () => {
    socketConnected = true;
    log("已连接 Python 识别后端");
  });
  socket.on("disconnect", () => {
    socketConnected = false;
    synth.stopSustain();
    log("连接中断，切换到轮询备用模式");
  });
  socket.on("vision_state", updateState);
  socket.on("music_trigger", handleMusic);
  socket.on("mode_changed", (event) => {
    setMode(event.mode);
    showSwitch(event.text || `切换中：${event.modeTitle || event.mode}`, event.switchingSeconds || 3);
    log(`切换到 ${event.modeTitle || event.mode}`);
  });
  socket.on("volume", (event) => updateVolume(event.level, false));
}

async function pollState() {
  try {
    const res = await fetch("/api/state");
    updateState(await res.json());
  } catch {
    log("无法读取状态");
  }
}

async function pollEvents() {
  if (socketConnected) return;
  try {
    const res = await fetch("/api/events");
    const data = await res.json();
    (data.events || []).forEach((event) => {
      if (event.type === "music_trigger") handleMusic(event);
      if (event.type === "mode_changed") setMode(event.mode);
    });
  } catch {
    // Keep the UI quiet while the backend starts.
  }
}

function updateState(state) {
  if (!state) return;
  if (state.mode) setMode(state.mode);
  if (typeof state.volume === "number") updateVolume(state.volume, false);
  els.fpsValue.textContent = state.fps ?? 0;
  els.handsValue.textContent = (state.hands || []).length;
  els.cameraMask.textContent = state.cameraReady ? "摄像头识别中" : "等待摄像头画面";
  els.cameraMask.classList.toggle("ready", Boolean(state.cameraReady));
  if (state.switchStatus?.text) showSwitch(state.switchStatus.text, state.switchStatus.remaining || 0.4, state.switchStatus.active);
  if (state.guitar) updateGuitar(state.guitar);
  if (state.piano) updatePiano(state.piano);
  if (!socketConnected) {
    (state.events || []).forEach((event) => {
      if (event.type === "music_trigger") handleMusic(event);
    });
  }
}

function updateGuitar(guitar) {
  const chord = guitar.chord || "C";
  els.chordName.textContent = chord;
  els.transposeName.textContent = guitar.root === "Stop" ? "已停止" : "选中区域时持续发声";
  els.guitarRoots.forEach((item) => item.classList.toggle("selected", item.dataset.root === guitar.root));
  els.qualities.forEach((item) => item.classList.toggle("selected", item.dataset.quality === guitar.quality));
  if (currentMode === "guitar" && guitar.sustain && guitar.root !== "Stop") {
    synth.startSustain(guitar.notes || [], `guitar:${guitar.root}-${guitar.quality}`, "guitar");
  } else if (currentMode === "guitar") {
    synth.stopSustain();
  }
}

function updatePiano(piano) {
  const activeNotes = piano.activeNotes || [];
  buildPianoWheel(piano.degreeWheel || null);
  document.querySelectorAll(".piano-wheel-sector, .piano-wheel-label").forEach((item) => {
    item.classList.toggle("selected", Number(item.dataset.degree) === piano.degree);
  });
  if (currentMode === "piano" && activeNotes.length) {
    synth.startSustain(activeNotes, `piano:${activeNotes.join("-")}`, "piano");
  } else if (currentMode === "piano") {
    synth.stopSustain();
  }
}

function handleMusic(event) {
  synth.trigger(event);
  flash(event.instrument, event.target);
  const name = event.name || event.target || (event.notes || []).join(" ");
  log(`${modeTitles[event.instrument] || event.instrument}: ${name}`);
}

function setMode(mode) {
  currentMode = mode;
  if (mode !== "guitar" && mode !== "piano") synth.stopSustain();
  els.pianoOverlay?.classList.toggle("visible", mode === "piano");
  els.instrumentSurface?.classList.toggle("piano-clean", mode === "piano");
  els.modeTitle.textContent = modeTitles[mode] || mode;
  els.panels.forEach((panel) => panel.classList.toggle("active", panel.dataset.panel === mode));
  els.tabs.forEach((tab) => tab.classList.toggle("selected", tab.dataset.mode === mode));
}

function showSwitch(text, seconds, active = true) {
  els.switchBanner.textContent = text;
  els.switchBanner.classList.toggle("visible", Boolean(text && (active || seconds > 0)));
  if (!active && seconds <= 0.4) {
    setTimeout(() => els.switchBanner.classList.remove("visible"), 450);
  }
}

function updateVolume(level, notify = true) {
  const clean = Math.max(0, Math.min(1, Number(level)));
  synth.setVolume(clean);
  els.volumeSlider.value = Math.round(clean * 100);
  els.volumeValue.textContent = `${Math.round(clean * 100)}%`;
  if (notify && socket) socket.emit("ui_volume", { level: clean });
}

function flash(instrument, target) {
  const selector = instrument === "drums" ? `.drum-cube[data-target="${target}"]` : instrument === "piano" ? `.piano-key[data-target="${target}"]` : ".guitar-board";
  const node = document.querySelector(selector);
  if (!node) return;
  node.classList.add("active");
  setTimeout(() => node.classList.remove("active"), 160);
}

function log(message) {
  const time = new Date().toLocaleTimeString("zh-CN", { hour12: false });
  els.eventLog.textContent = `[${time}] ${message}`;
}

function noteToFreq(note) {
  const names = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"];
  const match = note.match(/^([A-G]#?)(-?\d+)$/);
  if (!match) return 440;
  const midi = (Number(match[2]) + 1) * 12 + names.indexOf(match[1]);
  return 440 * 2 ** ((midi - 69) / 12);
}

els.audioStart.addEventListener("click", async () => {
  await synth.start();
  els.audioStart.textContent = "声音已启动";
  log("声音系统已启动");
});

els.volumeSlider.addEventListener("input", (event) => updateVolume(Number(event.target.value) / 100));

els.tabs.forEach((tab) => {
  tab.addEventListener("click", () => {
    setMode(tab.dataset.mode);
    if (socket) socket.emit("ui_set_mode", { mode: tab.dataset.mode });
  });
});

document.querySelectorAll(".drum-cube").forEach((pad) => {
  pad.addEventListener("pointerdown", () => {
    synth.trigger({ instrument: "drums", target: pad.dataset.target, intensity: 0.8 });
    flash("drums", pad.dataset.target);
  });
});

buildPiano();
initSocket();
setInterval(pollState, 500);
setInterval(pollEvents, 120);
