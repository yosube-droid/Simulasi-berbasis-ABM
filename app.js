const $ = (selector) => document.querySelector(selector);

const state = {
  rows: [],
  scenarioRows: [],
  index: -1,
  playing: false,
  timer: null,
  processed: 0,
  retries: 0,
  misses: 0
};

const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const speed = () => Number($("#speedSelect").value);

function buildKeypad() {
  const keys = ["1", "2", "3", "4", "5", "6", "7", "8", "9", "C", "0", "OK"];
  $("#keypad").innerHTML = keys.map((key) => {
    const cls = key === "C" ? "key delete-key" : "key";
    return `<button class="${cls}" type="button" tabindex="-1">${key}</button>`;
  }).join("");
}

async function loadCsv() {
  const response = await fetch("hasil_simulasi.csv");
  if (!response.ok) throw new Error("Gagal memuat hasil_simulasi.csv");
  const text = await response.text();
  const lines = text.replace(/^\uFEFF/, "").trim().split(/\r?\n/);
  const headers = lines.shift().split(",");
  state.rows = lines.map((line) => {
    const values = line.split(",");
    return Object.fromEntries(headers.map((header, i) => [header.trim(), values[i]?.trim()]));
  });
  $("#totalAgents").textContent = state.rows.length;
  const successful = state.rows.filter((row) => row.status === "Berhasil").length;
  $("#successCount").textContent = successful;
  state.misses = state.rows.reduce((sum, row) => sum + Number(row.total_salah_tekan || 0), 0);
  state.retries = state.rows.reduce((sum, row) => sum + Math.max(0, Number(row.jumlah_percobaan || 1) - 1), 0);
  $("#retryCount").textContent = state.retries;
  $("#missCount").textContent = state.misses;
}

async function loadScenarioSummary() {
  const response = await fetch("ringkasan_skenario_lengkap.csv");
  if (!response.ok) return;
  const text = await response.text();
  const lines = text.replace(/^\uFEFF/, "").trim().split(/\r?\n/);
  const headers = lines.shift().split(",");
  state.scenarioRows = lines.map((line) => {
    const values = line.split(",");
    return Object.fromEntries(headers.map((header, i) => [header.trim(), values[i]?.trim()]));
  });
}

function formatNumber(value, decimals = 3) {
  const number = Number(value);
  return Number.isFinite(number) ? number.toFixed(decimals).replace(".", ",") : "—";
}

function renderScenarioResults() {
  const reference = [
    ["S1 Baseline", 99.897, 1.108, 0.645, 0.531, 30.220],
    ["S2 Usia muda/risiko rendah", 99.990, 1.047, 0.373, 0.325, 23.230],
    ["S3 Usia lanjut/risiko tinggi", 99.250, 1.228, 1.154, 0.893, 41.222],
    ["S4 Motorik dominan", 99.923, 1.109, 0.845, 0.730, 33.066],
    ["S5 Penglihatan dominan", 99.820, 1.136, 0.627, 0.480, 31.291],
    ["S6 Satu percobaan", 90.027, 1.000, 0.608, 0.504, 27.783],
    ["S7 Dua percobaan", 99.020, 1.100, 0.667, 0.552, 30.552],
    ["S8 Populasi campuran", 99.847, 1.118, 0.712, 0.586, 31.084]
  ];

  const current = new Map();
  state.scenarioRows.forEach((row) => {
    const name = row.nama_skenario;
    if (!current.has(name)) current.set(name, []);
    current.get(name).push(row);
  });

  const rows = reference.map(([name]) => {
    const replicas = current.get(name) || [];
    if (!replicas.length) return reference.find((row) => row[0] === name);
    const average = (key) => replicas.reduce((sum, row) => sum + Number(row[key] || 0), 0) / replicas.length;
    return [
      name,
      average("persentase_berhasil"),
      average("rata_percobaan"),
      average("rata_salah_tekan"),
      average("rata_koreksi"),
      average("rata_durasi")
    ];
  });

  $("#scenarioResultBody").innerHTML = rows.map((row) =>
    `<tr>
      <td>${row[0]}</td>
      <td>${formatNumber(row[1])}%</td>
      <td>${formatNumber(row[2])}</td>
      <td>${formatNumber(row[3])}</td>
      <td>${formatNumber(row[4])}</td>
      <td>${formatNumber(row[5])} dtk</td>
    </tr>`
  ).join("");

  const replicas = new Set(state.scenarioRows.map((row) => `${row.nama_skenario}|${row.seed}`));
  const seedCount = new Set(state.scenarioRows.map((row) => row.seed)).size;
  if (seedCount && replicas.size) {
    $("#replicationCount").textContent = `${seedCount} × 1.000`;
  }
}

function showFinalResults() {
  renderScenarioResults();
  $("#resultsSection").hidden = false;
  $("#resultsStatus").textContent = "SIMULASI SELESAI";
  $("#resultsStatus").className = "status-badge success";
  $("#resultsSection").scrollIntoView({ behavior: "smooth", block: "start" });
}

function setMeterStatus(text, type) {
  const badge = $("#meterStatus");
  badge.textContent = text;
  badge.className = `status-badge ${type}`;
}

function addLog(message, type = "info") {
  const item = document.createElement("div");
  item.className = "log-item";
  const seconds = String(state.processed * 3).padStart(2, "0");
  item.innerHTML = `<span class="log-dot ${type}"></span><span>${message}</span><time>+${seconds}s</time>`;
  $("#activityLog").prepend(item);
  while ($("#activityLog").children.length > 6) $("#activityLog").lastElementChild.remove();
}

function updateProgress() {
  const percent = state.rows.length ? Math.round((state.processed / state.rows.length) * 100) : 0;
  $("#progressBar").style.width = `${percent}%`;
  $("#progressValue").textContent = `${percent}%`;
  $("#progressLabel").textContent = state.processed
    ? `Memproses ${state.processed} dari ${state.rows.length} Partisipan`
    : "Menunggu Partisipan";
}

function setAttemptDots(attempts, current = 0) {
  const count = Number(attempts) || 1;
  $("#attemptDots").innerHTML = Array.from({ length: 3 }, (_, i) =>
    `<span class="attempt-dot ${i < current ? (i < count - 1 ? "failed" : "done") : ""}"></span>`
  ).join("");
}

async function animateAttempt(attemptNumber, isRetry, row) {
  setMeterStatus(isRetry ? "COBA ULANG" : "MENUNGGU", "active");
  $("#screenText").textContent = "20 DIGIT";

  const screenText = $("#screenText");
  for (let i = 0; i < 20; i++) {
    if (!state.playing) return;
    screenText.textContent = "•".repeat(i + 1);
    const randomKey = [...document.querySelectorAll(".key")][Math.floor(Math.random() * 10)];
    randomKey?.classList.add("active-key");
    await wait(speed() / 5);
    randomKey?.classList.remove("active-key");
  }

  $("#screenText").textContent = "MEMERIKSA...";
  await wait(speed() * .55);

  const hasMiss = attemptNumber > 1
    ? Number(row.total_salah_tekan) > 0
    : Number(row.total_salah_tekan) > 0;

  if (attemptNumber <= Number(row.jumlah_percobaan)) {
    if (row.status === "Berhasil" && attemptNumber === Number(row.jumlah_percobaan)) {
      $("#screenText").textContent = "TOKEN BERHASIL";
      setMeterStatus("BERHASIL", "success");
      addLog(`${row.id_partisipan} memasukkan token`, "success");
    } else {
      $("#screenText").textContent = "TOKEN DITOLAK";
      setMeterStatus("PERLU ULANG", "fail");
      addLog(`${row.id_partisipan} melakukan koreksi`, "error");
      await wait(speed() * .7);
      $("#screenText").textContent = "MASUKKAN TOKEN";
    }
  }
}

async function processRow(row) {
  const agent = $("#agent");
  agent.classList.remove("typing");
  agent.classList.add("approaching");
  $("#agentLabel").textContent = row.id_partisipan;
  $("#agentId").textContent = row.id_partisipan;
  $("#agentAge").textContent = `${row.usia} tahun`;
  setAttemptDots(row.jumlah_percobaan);
  setMeterStatus("MENDEKAT", "active");
  addLog(`${row.id_partisipan} mendekati meteran`);
  await wait(speed() * .8);
  if (!state.playing) return;

  agent.classList.add("typing");
  const attempts = Number(row.jumlah_percobaan);
  for (let attempt = 1; attempt <= attempts; attempt++) {
    if (!state.playing) return;
    setAttemptDots(attempts, attempt);
    await animateAttempt(attempt, attempt > 1, row);
  }

  agent.classList.remove("typing", "approaching");
  state.processed++;
  updateProgress();

  if (row.status === "Berhasil") {
    addLog(`${row.id_partisipan} selesai`, "success");
  } else {
    addLog(`${row.id_partisipan} belum berhasil`, "error");
  }
}

async function runSimulation() {
  if (!state.rows.length) return;
  state.playing = true;
  $("#playIcon").textContent = "Ⅱ";
  $("#playText").textContent = "Jeda";
  $("#resetBtn").disabled = false;

  while (state.playing && state.index < state.rows.length - 1) {
    state.index++;
    await processRow(state.rows[state.index]);
  }

  if (state.playing) {
    state.playing = false;
    $("#playIcon").textContent = "↻";
    $("#playText").textContent = "Putar Lagi";
    $("#meterStatus").textContent = "SELESAI";
    $("#meterStatus").className = "status-badge success";
    $("#screenText").textContent = "SELESAI";
    $("#progressLabel").textContent = "Simulasi selesai";
    addLog("Seluruh Partisipan telah diproses", "success");
    showFinalResults();
  }
}

function pauseSimulation() {
  state.playing = false;
  $("#playIcon").textContent = "▶";
  $("#playText").textContent = "Lanjutkan";
  setMeterStatus("DIJEDA", "idle");
}

function resetSimulation() {
  state.playing = false;
  state.index = -1;
  state.processed = 0;
  $("#resultsSection").hidden = true;
  $("#agent").className = "agent";
  $("#agentLabel").textContent = "Partisipan";
  $("#agentId").textContent = "—";
  $("#agentAge").textContent = "— tahun";
  $("#screenText").textContent = "MASUKKAN TOKEN";
  $("#activityLog").innerHTML = "";
  setAttemptDots(1, 0);
  setMeterStatus("SIAP", "idle");
  $("#playIcon").textContent = "▶";
  $("#playText").textContent = "Mulai";
  updateProgress();
}

$("#playBtn").addEventListener("click", () => {
  if (state.playing) {
    pauseSimulation();
  } else {
    if (state.processed >= state.rows.length) resetSimulation();
    runSimulation();
  }
});
$("#resetBtn").addEventListener("click", resetSimulation);

buildKeypad();
setAttemptDots(1, 0);
Promise.all([loadCsv(), loadScenarioSummary()])
  .then(() => {
    updateProgress();
    addLog("Data simulasi siap dijalankan");
  })
  .catch((error) => {
    addLog(error.message, "error");
  });
