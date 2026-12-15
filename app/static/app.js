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

const CLASSIFIER_LABELS = { logreg: "Lojistik regresyon", rf: "Random Forest" };
const FAMILY_LABELS = {
  baseline: "Referans", filter: "Filter", wrapper: "Wrapper", embedded: "Embedded", extraction: "Karşıt örnek",
};
const METHOD_COLORS = {
  anova: "#2b6cb0", mutual_info: "#4299e1", correlation: "#90cdf4",
  rfe: "#c05621", sfs: "#ed8936",
  l1: "#276749", rf_importance: "#48bb78", permutation: "#9ae6b4",
  pca: "#9f7aea",
};
const lab = { methods: [], data: null, pollTimer: null };
const $ = (id) => document.getElementById(id);
const fmt = (value) => (value == null ? "—" : value.toFixed(3));

async function postJson(url, payload) {
  const response = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const body = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(body.detail ?? response.statusText);
  return body;
}

function showLabMessage(text) {
  $("lab-message").textContent = text;
  $("lab-message").hidden = !text;
}

function selectedRun() {
  const method = $("run-method").value;
  const k = $("run-k").value === "" ? null : Number($("run-k").value);
  return { method, k };
}

function renderKCurve() {
  const { results, failure_rate: failureRate } = lab.data;
  const ks = [...new Set(results.filter((r) => r.k !== null).map((r) => r.k))].sort((a, b) => a - b);
  const baseline = results.find((r) => r.method === "all");
  const datasets = lab.methods
    .filter((m) => m.family !== "baseline")
    .map((m) => ({
      label: m.label,
      data: ks.map((k) => results.find((r) => r.method === m.name && r.k === k)?.pr_auc_mean ?? null),
      borderColor: METHOD_COLORS[m.name],
      backgroundColor: METHOD_COLORS[m.name],
      borderDash: m.family === "extraction" ? [4, 4] : [],
      spanGaps: true,
    }))
    .filter((d) => d.data.some((v) => v !== null));
  if (baseline) {
    datasets.push({
      label: "Tüm sensörler", data: ks.map(() => baseline.pr_auc_mean),
      borderColor: "#1f2933", borderDash: [8, 4], pointRadius: 0,
    });
  }
  datasets.push({
    label: "Rastgele tahmin", data: ks.map(() => failureRate),
    borderColor: COLORS.failure, borderDash: [2, 3], pointRadius: 0,
  });
  drawChart("k-curve", {
    type: "line",
    data: { labels: ks.map(String), datasets },
    options: {
      maintainAspectRatio: false,
      interaction: { mode: "index", intersect: false },
      scales: {
        x: { title: { display: true, text: "Sensör sayısı (k)" } },
        y: { title: { display: true, text: "PR-AUC" } },
      },
      plugins: {
        legend: { position: "bottom" },
        tooltip: { callbacks: { label: (ctx) => `${ctx.dataset.label}: ${fmt(ctx.parsed.y)}` } },
      },
    },
  });
}

function renderSummaryTable() {
  const rows = lab.data.methods_summary.map((r) => `
    <tr>
      <td>${r.label}</td>
      <td>${FAMILY_LABELS[r.family]}</td>
      <td>${fmt(r.best_pr_auc)} ± ${fmt(r.best_pr_auc_std)}${r.best_k == null ? "" : ` (k=${r.best_k})`}</td>
      <td>${r.family === "baseline" ? "—" : r.sufficient_k ?? "yetişemedi"}</td>
      <td>${r.fit_seconds == null ? "—" : `${r.fit_seconds.toFixed(1)} sn`}</td>
    </tr>`);
  $("summary-table").innerHTML = `
    <thead><tr><th>Yöntem</th><th>Aile</th><th>En iyi PR-AUC</th><th>Yeterli k</th><th>Süre</th></tr></thead>
    <tbody>${rows.join("") || '<tr><td colspan="5">Henüz kayıtlı sonuç yok.</td></tr>'}</tbody>`;
}

function fillKOptions() {
  const select = $("run-k");
  const previous = select.value;
  const options = lab.data.k_options[$("run-method").value] ?? [];
  select.replaceChildren(...options.map((k) => new Option(k === null ? "tümü" : k, k === null ? "" : k)));
  if ([...select.options].some((o) => o.value === previous)) select.value = previous;
}

async function showSelectedRun() {
  const { method, k } = selectedRun();
  const result = lab.data.results.find((r) => r.method === method && r.k === k);
  const running = lab.data.running.some((r) => r.method === method && r.k === k);
  $("run-button").disabled = running;
  $("run-button").textContent = result ? "Yeniden çalıştır" : "Çalıştır";
  $("run-status").textContent = running
    ? "Çalışıyor… Sonuç gelince ekran kendini yenileyecek."
    : result ? "" : "Bu ayar için kayıtlı sonuç yok.";
  $("run-result").hidden = !result;
  if (!result) return;

  const cards = [
    ["PR-AUC", `${fmt(result.pr_auc_mean)} ± ${fmt(result.pr_auc_std)}`],
    ["ROC-AUC", fmt(result.roc_auc_mean)],
    ["F1 (arıza)", fmt(result.f1_mean)],
    ["Balanced accuracy", fmt(result.balanced_accuracy_mean)],
    ["Süre / katlama", `${result.fit_seconds_mean.toFixed(1)} sn`],
  ];
  $("run-cards").replaceChildren(...cards.map(([label, value]) => {
    const card = document.createElement("div");
    card.className = "card";
    card.innerHTML = `<span class="card-value">${value}</span><span class="card-label">${label}</span>`;
    return card;
  }));

  const detail = await getJson(`/api/experiments/${result.id}`);
  const shown = detail.sensors.slice(0, 40);
  $("run-sensors-title").textContent = detail.sensors.length === 0
    ? "PCA sensör seçmez, sensörleri karıştırarak yeni bileşenler üretir. Bu yüzden seçilen sensör listesi yok."
    : `Seçilen sensörler (parantez içinde: ${detail.n_folds} katlamanın kaçında seçildiği)`
      + (detail.sensors.length > shown.length ? `, ilk ${shown.length} / ${detail.sensors.length}` : "");
  $("run-sensors").replaceChildren(...shown.map((s) => {
    const chip = document.createElement("span");
    chip.className = "chip";
    chip.textContent = `${s.name} (${s.folds}/${detail.n_folds})`;
    return chip;
  }));
}

async function loadLab() {
  clearTimeout(lab.pollTimer);
  try {
    lab.data = await getJson(
      `/api/datasets/${encodeURIComponent($("lab-dataset").value)}/results?classifier=${$("lab-classifier").value}`,
    );
    showLabMessage("");
    renderKCurve();
    renderSummaryTable();
    fillKOptions();
    await showSelectedRun();
    if (lab.data.running.length > 0) lab.pollTimer = setTimeout(loadLab, 3000);
  } catch (error) {
    showLabMessage(`Sonuçlar alınamadı: ${error.message}`);
  }
}

async function startRun() {
  const { method, k } = selectedRun();
  try {
    await postJson("/api/experiments", {
      dataset: $("lab-dataset").value, method, k, classifier: $("lab-classifier").value,
    });
    await loadLab();
  } catch (error) {
    $("run-status").textContent = `Başlatılamadı: ${error.message}`;
  }
}

async function initLab() {
  try {
    const [datasets, methods] = await Promise.all([getJson("/api/datasets"), getJson("/api/methods")]);
    if (datasets.length === 0) {
      showLabMessage("Veritabanında veri seti yok. Önce şu komutu çalıştır: python -m sensorselect.ingest");
      return;
    }
    lab.methods = methods;
    datasets.forEach((d) => $("lab-dataset").add(new Option(DATASET_LABELS[d.name] ?? d.name, d.name)));
    Object.entries(CLASSIFIER_LABELS).forEach(([value, label]) => $("lab-classifier").add(new Option(label, value)));
    methods.forEach((m) => $("run-method").add(new Option(m.label, m.name)));
    $("lab-dataset").addEventListener("change", loadLab);
    $("lab-classifier").addEventListener("change", loadLab);
    $("run-method").addEventListener("change", () => { fillKOptions(); showSelectedRun(); });
    $("run-k").addEventListener("change", showSelectedRun);
    $("run-button").addEventListener("click", startRun);
    await loadLab();
  } catch (error) {
    showLabMessage(`Laboratuvar yüklenemedi: ${error.message}`);
  }
}

initLab();

function renderImportanceMatrix({ methods, sensors }) {
  const matrix = $("imp-matrix");
  matrix.style.gridTemplateColumns = `auto repeat(${methods.length}, 1fr) auto`;
  const element = (className, text = "") => {
    const div = document.createElement("div");
    div.className = className;
    div.textContent = text;
    return div;
  };
  const items = [element("corner"), ...methods.map((m) => element("col-label", m.label)), element("col-label", "Oy")];
  sensors.forEach((sensor) => {
    items.push(element("row-label", sensor.name));
    sensor.frequency.forEach((value, j) => {
      const cell = element("cell");
      // Mavi ton: corrColor'ın negatif tarafı, 0 beyaz, 1 koyu mavi.
      cell.style.background = corrColor(-value);
      const folds = Math.round(value * methods[j].n_folds);
      cell.title = `${sensor.name} – ${methods[j].label}: ${methods[j].n_folds} katlamanın ${folds}'inde seçildi`;
      items.push(cell);
    });
    items.push(element("votes", `${sensor.votes}/${methods.length}`));
  });
  matrix.replaceChildren(...items);
}

function renderStabilityChart(methods) {
  drawChart("stability-chart", {
    type: "bar",
    data: {
      labels: methods.map((m) => m.label),
      datasets: [{
        data: methods.map((m) => m.stability),
        backgroundColor: methods.map((m) => METHOD_COLORS[m.name]),
      }],
    },
    options: {
      indexAxis: "y",
      maintainAspectRatio: false,
      plugins: { legend: { display: false }, tooltip: { callbacks: { label: (ctx) => `Jaccard: ${fmt(ctx.parsed.x)}` } } },
      scales: { x: { min: 0, max: 1 } },
    },
  });
}

async function loadImportance(k) {
  const dataset = $("imp-dataset").value;
  const query = k ? `?k=${k}` : "";
  try {
    const data = await getJson(`/api/datasets/${encodeURIComponent(dataset)}/importance${query}`);
    $("imp-k").replaceChildren(...data.available_k.map((value) => new Option(value, value)));
    if (data.k != null) $("imp-k").value = data.k;
    if (data.methods.length === 0) {
      $("imp-message").textContent = "Bu veri seti için henüz seçim sonucu yok. Önce tam deneyi çalıştır: python -m sensorselect.experiment";
      $("imp-message").hidden = false;
      $("imp-content").hidden = true;
      return;
    }
    $("imp-message").hidden = true;
    $("imp-content").hidden = false;
    $("core-hint").textContent = data.core.length > 0
      ? `k=${data.k} için ${data.methods.length} yöntemin en az ${data.core_limit}'inin katlamaların çoğunda seçtiği sensörler.`
      : `k=${data.k} için yöntemlerin yarısından fazlasının ortak seçtiği bir sensör yok.`;
    $("core-sensors").replaceChildren(...data.core.map((name) => {
      const chip = document.createElement("span");
      chip.className = "chip";
      chip.textContent = name;
      return chip;
    }));
    renderImportanceMatrix(data);
    renderStabilityChart(data.methods);
  } catch (error) {
    $("imp-message").textContent = `Önem haritası alınamadı: ${error.message}`;
    $("imp-message").hidden = false;
  }
}

async function initImportance() {
  try {
    const datasets = await getJson("/api/datasets");
    datasets.forEach((d) => $("imp-dataset").add(new Option(DATASET_LABELS[d.name] ?? d.name, d.name)));
    $("imp-dataset").addEventListener("change", () => loadImportance());
    $("imp-k").addEventListener("change", () => loadImportance($("imp-k").value));
    if (datasets.length > 0) await loadImportance();
  } catch (error) {
    $("imp-message").textContent = `Önem haritası alınamadı: ${error.message}`;
    $("imp-message").hidden = false;
  }
}

initImportance();
