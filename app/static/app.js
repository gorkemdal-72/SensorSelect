const navButtons = document.querySelectorAll("nav button");
const screens = document.querySelectorAll("main section");

navButtons.forEach((button) => {
  button.addEventListener("click", () => {
    navButtons.forEach((b) => b.classList.toggle("active", b === button));
    screens.forEach((s) => {
      s.hidden = s.id !== button.dataset.screen;
    });
  });
});

async function checkApi() {
  const status = document.getElementById("api-status");
  try {
    const response = await fetch("/api/health");
    const data = await response.json();
    if (data.status !== "ok") throw new Error();
    status.textContent = "Sunucuya bağlı";
    status.classList.add("ok");
  } catch {
    status.textContent = "Sunucuya ulaşılamıyor";
    status.classList.add("error");
  }
}

checkApi();

const DATASET_LABELS = {
  secom: "SECOM (yarı iletken üretimi)",
  cmapss_fd001: "C-MAPSS FD001 (turbofan motor)",
};
const COLORS = { healthy: "#7b8794", failure: "#c53030", warning: "#d69e2e" };
const charts = {};

async function getJson(url) {
  const response = await fetch(url);
  const body = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(body.detail ?? response.statusText);
  return body;
}

function drawChart(canvasId, config) {
  charts[canvasId]?.destroy();
  charts[canvasId] = new Chart(document.getElementById(canvasId), config);
}

function showOverviewMessage(text) {
  const message = document.getElementById("overview-message");
  message.textContent = text;
  message.hidden = false;
  document.getElementById("overview-content").hidden = true;
}

function renderCards(data) {
  const cards = [
    ["Örnek", data.n_samples.toLocaleString("tr-TR")],
    ["Sensör", data.n_sensors],
    ["Arıza oranı", `%${(data.failure_rate * 100).toFixed(1)}`],
    ["Sabit sensör", data.n_constant],
    ["%50'den fazlası boş", data.n_mostly_missing],
  ];
  document.getElementById("overview-cards").replaceChildren(
    ...cards.map(([label, value]) => {
      const card = document.createElement("div");
      card.className = "card";
      card.innerHTML = `<span class="card-value">${value}</span><span class="card-label">${label}</span>`;
      return card;
    }),
  );
}

function renderClassChart(counts) {
  drawChart("class-chart", {
    type: "bar",
    data: {
      labels: ["Sağlam", "Arızalı"],
      datasets: [{
        data: [counts.healthy, counts.failure],
        backgroundColor: [COLORS.healthy, COLORS.failure],
      }],
    },
    options: { maintainAspectRatio: false, plugins: { legend: { display: false } } },
  });
}

function renderMissingChart(sensors) {
  const missing = sensors.filter((s) => s.missing_rate > 0).sort((a, b) => b.missing_rate - a.missing_rate);
  document.getElementById("missing-empty").hidden = missing.length > 0;
  document.getElementById("missing-hint").hidden = missing.length === 0;
  document.getElementById("missing-chart").parentElement.hidden = missing.length === 0;
  drawChart("missing-chart", {
    type: "bar",
    data: {
      labels: missing.map((s) => s.name),
      datasets: [{
        data: missing.map((s) => s.missing_rate),
        backgroundColor: missing.map((s) => (s.missing_rate > 0.5 ? COLORS.failure : COLORS.warning)),
        categoryPercentage: 1,
        barPercentage: 1,
      }],
    },
    options: {
      maintainAspectRatio: false,
      plugins: {
        legend: { display: false },
        tooltip: { callbacks: { label: (ctx) => `%${(ctx.parsed.y * 100).toFixed(1)} boş` } },
      },
      scales: {
        x: { grid: { display: false }, ticks: { display: missing.length <= 40 } },
        y: { max: 1, ticks: { callback: (v) => `%${v * 100}` } },
      },
    },
  });
}

function corrColor(value) {
  const [r, g, b] = value >= 0 ? [197, 48, 48] : [43, 108, 176];
  const t = Math.abs(value);
  const mix = (c) => Math.round(255 + (c - 255) * t);
  return `rgb(${mix(r)}, ${mix(g)}, ${mix(b)})`;
}

function renderHeatmap({ sensors, target_corr, matrix }) {
  const heatmap = document.getElementById("heatmap");
  heatmap.style.gridTemplateColumns = `auto repeat(${sensors.length}, 1fr)`;
  const element = (className, text = "") => {
    const div = document.createElement("div");
    div.className = className;
    div.textContent = text;
    return div;
  };
  const items = [element("corner"), ...sensors.map((name) => element("col-label", name))];
  sensors.forEach((rowName, i) => {
    const label = element("row-label", rowName);
    label.title = `${rowName}: arızayla korelasyon r = ${target_corr[i]}`;
    items.push(label);
    matrix[i].forEach((value, j) => {
      const cell = element("cell");
      cell.style.background = corrColor(value);
      cell.title = `${rowName} – ${sensors[j]}: r = ${value}`;
      items.push(cell);
    });
  });
  heatmap.replaceChildren(...items);
}

async function loadOverview(name) {
  try {
    const data = await getJson(`/api/datasets/${encodeURIComponent(name)}/overview`);
    document.getElementById("overview-message").hidden = true;
    document.getElementById("overview-content").hidden = false;
    renderCards(data);
    renderClassChart(data.class_counts);
    renderMissingChart(data.sensors);
    renderHeatmap(data.correlation);
  } catch (error) {
    showOverviewMessage(`Genel bakış alınamadı: ${error.message}`);
  }
}

async function initOverview() {
  const select = document.getElementById("dataset-select");
  try {
    const datasets = await getJson("/api/datasets");
    if (datasets.length === 0) {
      showOverviewMessage("Veritabanında veri seti yok. Önce şu komutu çalıştır: python -m sensorselect.ingest");
      return;
    }
    datasets.forEach((d) => select.add(new Option(DATASET_LABELS[d.name] ?? d.name, d.name)));
    select.addEventListener("change", () => loadOverview(select.value));
    await loadOverview(select.value);
  } catch (error) {
    showOverviewMessage(`Veri setleri alınamadı: ${error.message}`);
  }
}

initOverview();
