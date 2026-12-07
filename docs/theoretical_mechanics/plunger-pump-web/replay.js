"use strict";

const { phases, period, focusTime, radius, rodLength } = window.pumpData;
const [, discharge] = phases;
const switchTime = discharge[0][0];
const rpmPerRadPerSecond = 60 / (2 * Math.PI);
const byId = id => document.getElementById(id);
const canvas = byId("unity-canvas");
const seek = byId("time");
const play = byId("play");
const speed = byId("speed");
const controls = [seek, play, speed, byId("restart"), byId("focus")];
const fields = Object.fromEntries(
  ["clock", "phase", "angle", "rpm", "fax", "fay", "parallel", "perp", "gap", "fx"]
    .map(id => [id, byId(id)])
);

let unity;
let time = focusTime;
let animation = null;
let previousTick;
seek.max = period;

function sampleAt(t) {
  const phase = t < switchTime ? 0 : 1;
  const samples = phases[phase];
  let low = 0;
  let high = samples.length - 1;
  while (high - low > 1) {
    const mid = Math.floor((low + high) / 2);
    if (samples[mid][0] <= t) low = mid;
    else high = mid;
  }
  // Interpolate within one stroke so the load can jump at the stroke boundary.
  const a = samples[low];
  const b = samples[high];
  const fraction = (t - a[0]) / (b[0] - a[0]);
  const [, theta, omega, fx, fax, fay] = a.map((value, i) => value + fraction * (b[i] - value));
  const ax = radius * Math.cos(theta);
  const ay = radius * Math.sin(theta);
  const d = Math.sqrt(rodLength ** 2 - ay ** 2);
  const bx = ax + d;
  const along = (d * fax - ay * fay) / rodLength;
  const normal = (ay * fax + d * fay) / rodLength;
  const gap = Math.atan2(Math.abs(normal), Math.abs(along));
  return { phase, theta, omega, ax, ay, bx, fx, fax, fay, along, normal, gap };
}

const charts = [
  { canvas: byId("rpm-plot"), value: row => row[2] * rpmPerRadPerSecond,
    ticks: [200, 240, 280], color: "#146256", current: s => s.omega * rpmPerRadPerSecond },
  { canvas: byId("parallel-plot"), value: row => row[7],
    ticks: [-120, -80, -40, 0, 40], color: "#7839a1", current: s => s.along },
  { canvas: byId("perp-plot"), value: row => row[6],
    ticks: [-3, -2, -1, 0], color: "#7839a1", current: s => s.normal }
];

function drawPlot(chart, current) {
  const { canvas: plot, ticks, color } = chart;
  const w = plot.clientWidth;
  const h = plot.clientHeight;
  const pixelRatio = Math.min(window.devicePixelRatio || 1, 2);
  if (plot.width !== Math.round(w * pixelRatio) || plot.height !== Math.round(h * pixelRatio)) {
    plot.width = Math.round(w * pixelRatio);
    plot.height = Math.round(h * pixelRatio);
  }
  const g = plot.getContext("2d");
  g.setTransform(pixelRatio, 0, 0, pixelRatio, 0, 0);
  g.clearRect(0, 0, w, h);
  const left = 34, right = w - 23, top = 11, bottom = h - 26;
  const yMin = ticks[0], yMax = ticks.at(-1) + (ticks.at(-1) - yMin) * 0.065;
  const x = t => left + t / period * (right - left);
  const y = value => bottom - (value - yMin) / (yMax - yMin) * (bottom - top);

  g.fillStyle = "#fcf4ef";
  g.fillRect(x(switchTime), top, right - x(switchTime), bottom - top);
  g.font = "11px system-ui";
  g.textBaseline = "middle";
  g.textAlign = "right";
  g.fillStyle = "#526a79";
  g.strokeStyle = "#dae5e9";
  g.lineWidth = 1;
  for (const tick of ticks) {
    const py = y(tick);
    g.beginPath();
    g.moveTo(left, py);
    g.lineTo(right, py);
    g.stroke();
    g.fillText(tick, left - 6, py);
  }
  g.textAlign = "center";
  for (let ms = 0; ms <= 250; ms += 50) g.fillText(ms, x(ms / 1000), h - 14);
  g.textAlign = "right";
  g.fillText("ms", w, h - 6);

  g.strokeStyle = color;
  g.lineWidth = 1.65;
  for (const stroke of phases) {
    g.beginPath();
    g.moveTo(x(stroke[0][0]), y(chart.value(stroke[0])));
    for (const row of stroke.slice(1)) g.lineTo(x(row[0]), y(chart.value(row)));
    g.stroke();
  }
  const now = x(time);
  g.strokeStyle = "#596e80";
  g.lineWidth = 1;
  g.setLineDash([3, 3]);
  g.beginPath();
  g.moveTo(now, top);
  g.lineTo(now, bottom);
  g.stroke();
  g.setLineDash([]);
  g.fillStyle = color;
  g.beginPath();
  g.arc(now, y(current), 3.6, 0, Math.PI * 2);
  g.fill();
}

function showSample() {
  const s = sampleAt(time);
  const degrees = radians => radians * 180 / Math.PI;
  seek.value = time;
  fields.clock.value = `${(1000 * time).toFixed(2)} / ${(1000 * period).toFixed(2)} ms`;
  seek.setAttribute("aria-valuetext", `${(1000 * time).toFixed(2)} 毫秒`);
  fields.phase.textContent = s.phase ? "排液" : "吸液";
  fields.phase.dataset.phase = s.phase ? "discharge" : "suction";
  fields.angle.value = degrees(s.theta).toFixed(2);
  fields.rpm.value = (s.omega * rpmPerRadPerSecond).toFixed(1);
  fields.fax.value = s.fax.toFixed(2);
  fields.fay.value = s.fay.toFixed(2);
  fields.parallel.value = s.along.toFixed(2);
  fields.perp.value = s.normal.toFixed(2);
  fields.gap.value = degrees(s.gap).toFixed(2);
  fields.fx.value = s.fx.toFixed(2);
  for (const chart of charts) drawPlot(chart, chart.current(s));

  if (!unity) return;
  unity.SendMessage("PumpReplay", "SetSample", [s.ax, s.ay, s.bx, s.theta, s.fx, s.fax, s.fay].join(","));

  // Match the Unity orthographic camera (world scale 10 units/m, half-height 0.84).
  const px = canvas.clientHeight / 1.68;
  function label(id, x, y, dx, dy) {
    const element = byId(id);
    element.style.left = `${canvas.clientWidth / 2 + px * (10 * x - 0.53) + dx}px`;
    element.style.top = `${canvas.clientHeight / 2 - px * 10 * y + dy}px`;
  }
  label("point-o", 0, 0, -13, 8);
  label("point-a", s.ax, s.ay, 6, s.ay < 0 ? 7 : -20);
  label("point-b", s.bx, 0, -5, -23);
  byId("force-scale").firstElementChild.style.width = `${px * 50 * 0.004}px`;
}

function pause() {
  cancelAnimationFrame(animation);
  animation = null;
  previousTick = undefined;
  play.textContent = "播放";
}

function tick(now) {
  if (previousTick !== undefined) {
    time = (time + Math.min(100, now - previousTick) * Number(speed.value) / 1000) % period;
    showSample();
  }
  previousTick = now;
  animation = requestAnimationFrame(tick);
}

function jumpTo(value) {
  pause();
  time = value;
  showSample();
}

play.addEventListener("click", () => {
  if (animation !== null) pause();
  else {
    play.textContent = "暂停";
    animation = requestAnimationFrame(tick);
  }
});
seek.addEventListener("input", () => jumpTo(Number(seek.value)));
byId("restart").addEventListener("click", () => jumpTo(0));
byId("focus").addEventListener("click", () => jumpTo(focusTime));
new ResizeObserver(showSample).observe(document.querySelector(".dashboard"));
showSample();

async function startUnity() {
  if (location.protocol === "file:") {
    throw new Error("请双击同目录的 start-web.cmd，在本机服务器中打开网页。");
  }
  const { loaderUrl, ...config } = window.pumpBuild;
  config.showBanner = message => console.warn(message);
  const loader = document.createElement("script");
  loader.src = loaderUrl;
  await new Promise((resolve, reject) => {
    loader.onload = resolve;
    loader.onerror = () => reject(new Error("Unity 构建文件未找到，请保留完整目录。"));
    document.head.appendChild(loader);
  });
  unity = await createUnityInstance(canvas, config, progress => {
    byId("startup").textContent = `正在加载 Unity… ${Math.round(progress * 100)}%`;
  });
  byId("startup").hidden = true;
  byId("labels").hidden = false;
  byId("force-scale").hidden = false;
  for (const control of controls) control.disabled = false;
  showSample();
}

startUnity().catch(error => {
  byId("startup").textContent = `启动失败。${error.message || error}`;
  console.error(error);
});
