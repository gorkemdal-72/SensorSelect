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
const NO_DATA_MESSAGE = "Veritabanında veri seti yok. Önce şu komutu çalıştır: python -m sensorselect.setup";
const COLORS = { healthy: "#7b8794", failure: "#c53030", warning: "#d69e2e" };
const charts = {};

const loading = { pending: 0, timer: null };

function setLoading(change) {
  loading.pending += change;
  clearTimeout(loading.timer);
  // Kısa isteklerde gösterge yanıp sönmesin diye 300 ms bekler.
  if (loading.pending > 0) loading.timer = setTimeout(() => { document.getElementById("loading").hidden = false; }, 300);
  else document.getElementById("loading").hidden = true;
}

async function request(url, options) {
  setLoading(1);
  try {
    const response = await fetch(url, options).catch(() => {
      throw new Error("Sunucuya ulaşılamıyor. Sunucunun çalıştığından emin ol.");
    });
    const body = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(body.detail ?? response.statusText);
    return body;
  } finally {
    setLoading(-1);
  }
}

const getJson = (url) => request(url);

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
      showOverviewMessage(NO_DATA_MESSAGE);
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

const postJson = (url, payload) => request(url, {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(payload),
});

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
  const failed = lab.data.failed.find((r) => r.method === method && r.k === k);
  $("run-button").disabled = running;
  $("run-button").textContent = result ? "Yeniden çalıştır" : "Çalıştır";
  $("run-status").textContent = running
    ? "Çalışıyor… Sonuç gelince ekran kendini yenileyecek."
    : result ? "" : failed ? `Son deneme başarısız oldu: ${failed.error}` : "Bu ayar için kayıtlı sonuç yok.";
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
      showLabMessage(NO_DATA_MESSAGE);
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
    if (datasets.length === 0) {
      $("imp-message").textContent = NO_DATA_MESSAGE;
      $("imp-message").hidden = false;
      return;
    }
    await loadImportance();
  } catch (error) {
    $("imp-message").textContent = `Önem haritası alınamadı: ${error.message}`;
    $("imp-message").hidden = false;
  }
}

initImportance();

const modelScreen = { kOptions: {}, models: [] };

function showModelsMessage(text) {
  $("models-message").textContent = text;
  $("models-message").hidden = !text;
}

function fillTrainKOptions() {
  const options = modelScreen.kOptions[$("train-method").value] ?? [];
  $("train-k").replaceChildren(...options.map((k) => new Option(k === null ? "tümü" : k, k === null ? "" : k)));
}

async function loadTrainKOptions() {
  const data = await getJson(`/api/datasets/${encodeURIComponent($("train-dataset").value)}/results`);
  modelScreen.kOptions = data.k_options;
  fillTrainKOptions();
}

function describeInputs(model) {
  if (model.method === "pca") return `${model.sensors.length} PCA bileşeni`;
  if (model.sensors.length <= 6) return model.sensors.join(", ");
  return `${model.sensors.length} sensör`;
}

function renderModelsTable() {
  const rows = modelScreen.models.map((m) => `
    <tr>
      <td>${m.id}</td>
      <td>${DATASET_LABELS[m.dataset] ?? m.dataset}</td>
      <td>${m.label}</td>
      <td>${m.k ?? "tümü"}</td>
      <td>${CLASSIFIER_LABELS[m.classifier]}</td>
      <td>${fmt(m.threshold)}</td>
      <td title="${m.sensors.join(", ")}">${describeInputs(m)}</td>
      <td>${new Date(`${m.created_at.replace(" ", "T")}Z`).toLocaleString("tr-TR")}</td>
      <td><button type="button" data-delete="${m.id}">Sil</button></td>
    </tr>`);
  $("models-table").innerHTML = `
    <thead><tr><th>#</th><th>Veri seti</th><th>Yöntem</th><th>k</th><th>Sınıflandırıcı</th>
      <th>Eşik</th><th>Kullandığı sensörler</th><th>Eğitildi</th><th></th></tr></thead>
    <tbody>${rows.join("") || '<tr><td colspan="9">Henüz kayıtlı model yok.</td></tr>'}</tbody>`;
  $("predict-model").replaceChildren(...modelScreen.models.map((m) =>
    new Option(`#${m.id} · ${m.label}, k=${m.k ?? "tümü"} · ${DATASET_LABELS[m.dataset] ?? m.dataset}`, m.id)));
  $("predict-button").disabled = modelScreen.models.length === 0;
}

async function loadModels() {
  try {
    modelScreen.models = await getJson("/api/models");
    showModelsMessage("");
    renderModelsTable();
  } catch (error) {
    showModelsMessage(`Modeller alınamadı: ${error.message}`);
  }
}

async function trainModel() {
  const k = $("train-k").value === "" ? null : Number($("train-k").value);
  $("train-button").disabled = true;
  $("train-status").textContent = "Eğitiliyor… Yavaş yöntemlerde birkaç dakika sürebilir.";
  try {
    const model = await postJson("/api/models", {
      dataset: $("train-dataset").value, method: $("train-method").value, k, classifier: $("train-classifier").value,
    });
    $("train-status").textContent = `Model #${model.id} kaydedildi.`;
    await loadModels();
  } catch (error) {
    $("train-status").textContent = `Eğitilemedi: ${error.message}`;
  } finally {
    $("train-button").disabled = false;
  }
}

async function deleteModel(id) {
  if (!confirm(`Model #${id} silinsin mi? Bu işlem geri alınamaz.`)) return;
  try {
    await request(`/api/models/${id}`, { method: "DELETE" });
  } catch (error) {
    showModelsMessage(`Model silinemedi: ${error.message}`);
    return;
  }
  await loadModels();
}

function renderPrediction(result) {
  const cards = [
    ["Satır", result.n_rows],
    ["Arıza uyarısı", `${result.n_alarms} (%${((100 * result.n_alarms) / result.n_rows).toFixed(1)})`],
    ["Eşik", fmt(result.model.threshold)],
  ];
  $("predict-cards").replaceChildren(...cards.map(([label, value]) => {
    const card = document.createElement("div");
    card.className = "card";
    card.innerHTML = `<span class="card-value">${value}</span><span class="card-label">${label}</span>`;
    return card;
  }));
  drawChart("predict-chart", {
    type: "line",
    data: {
      labels: result.rows.map((r) => r.row),
      datasets: [
        {
          label: "Arıza riski",
          data: result.rows.map((r) => r.risk),
          borderColor: COLORS.healthy,
          pointBackgroundColor: result.rows.map((r) => (r.alarm ? COLORS.failure : COLORS.healthy)),
          pointRadius: result.rows.length > 300 ? 0 : 2,
        },
        {
          label: "Eşik",
          data: result.rows.map(() => result.model.threshold),
          borderColor: COLORS.failure,
          borderDash: [6, 4],
          pointRadius: 0,
        },
      ],
    },
    options: {
      maintainAspectRatio: false,
      animation: false,
      scales: { y: { min: 0, max: 1, title: { display: true, text: "Risk" } }, x: { title: { display: true, text: "Satır" } } },
    },
  });
  $("predict-result").hidden = false;
}

async function predictCsv() {
  const file = $("predict-file").files[0];
  if (!file) {
    $("predict-status").textContent = "Önce bir CSV dosyası seç.";
    return;
  }
  $("predict-status").textContent = "Tahmin ediliyor…";
  try {
    const result = await postJson(`/api/models/${$("predict-model").value}/predict`, { csv: await file.text() });
    $("predict-status").textContent = "";
    renderPrediction(result);
  } catch (error) {
    $("predict-status").textContent = `Tahmin yapılamadı: ${error.message}`;
    $("predict-result").hidden = true;
  }
}

async function initModels() {
  try {
    const [datasets, methods] = await Promise.all([getJson("/api/datasets"), getJson("/api/methods")]);
    if (datasets.length === 0) {
      showModelsMessage(NO_DATA_MESSAGE);
      return;
    }
    datasets.forEach((d) => $("train-dataset").add(new Option(DATASET_LABELS[d.name] ?? d.name, d.name)));
    methods.forEach((m) => $("train-method").add(new Option(m.label, m.name)));
    Object.entries(CLASSIFIER_LABELS).forEach(([value, label]) => $("train-classifier").add(new Option(label, value)));
    $("train-dataset").addEventListener("change", loadTrainKOptions);
    $("train-method").addEventListener("change", fillTrainKOptions);
    $("train-button").addEventListener("click", trainModel);
    $("predict-button").addEventListener("click", predictCsv);
    $("models-table").addEventListener("click", (event) => {
      const id = event.target.dataset?.delete;
      if (id) deleteModel(id);
    });
    await Promise.all([loadTrainKOptions(), loadModels()]);
  } catch (error) {
    showModelsMessage(`Model yönetimi yüklenemedi: ${error.message}`);
  }
}

initModels();

const MONITOR_COLORS = ["#2b6cb0", "#c05621"];
const SENSOR_COLORS = ["#2b6cb0", "#c05621", "#276749", "#9f7aea", "#d69e2e", "#4a5568"];
const mon = { trace: null, index: 0, timer: null };

function showMonitorMessage(text) {
  $("mon-message").textContent = text;
  $("mon-message").hidden = !text;
  $("mon-content").hidden = Boolean(text);
}

const modelName = (m) => `#${m.id} ${m.label}, k=${m.k ?? "tümü"} (${CLASSIFIER_LABELS[m.classifier]})`;

function fillSelect(select, items, value, label, fallback) {
  const previous = select.value;
  select.replaceChildren(...items.map((item) => new Option(label(item), value(item))));
  select.value = items.some((item) => String(value(item)) === previous) ? previous : fallback;
}

async function loadMonitorOptions() {
  try {
    const { engines, models } = await getJson("/api/monitor");
    if (models.length === 0) {
      showMonitorMessage(
        "Henüz C-MAPSS modeli yok. Önce Model yönetimi ekranında iki model eğit, örneğin ANOVA k=5 ve Tüm sensörler.",
      );
      return;
    }
    const few = models.find((m) => m.method !== "all") ?? models[0];
    const all = models.find((m) => m.method === "all") ?? models[models.length - 1];
    fillSelect($("mon-engine"), engines, (e) => e.unit, (e) => `Motor ${e.unit}`, engines[0].unit);
    fillSelect($("mon-model-a"), models, (m) => m.id, modelName, few.id);
    fillSelect($("mon-model-b"), models, (m) => m.id, modelName, all.id);
    showMonitorMessage("");
    await loadTrace();
  } catch (error) {
    showMonitorMessage(`Canlı izleme yüklenemedi: ${error.message}`);
  }
}

async function loadTrace() {
  stopPlayback();
  const ids = [...new Set([$("mon-model-a").value, $("mon-model-b").value])];
  try {
    mon.trace = await getJson(
      `/api/monitor/engines/${$("mon-engine").value}?${ids.map((id) => `models=${id}`).join("&")}`,
    );
  } catch (error) {
    showMonitorMessage(`Motor verisi alınamadı: ${error.message}`);
    return;
  }
  mon.index = 0;
  setupMonitorCharts();
  renderFrame();
}

function setupMonitorCharts() {
  const { models, deviations } = mon.trace;
  const line = (label, color, extra = {}) => ({ label, data: [], borderColor: color, pointRadius: 0, borderWidth: 2, ...extra });
  drawChart("mon-risk-chart", {
    type: "line",
    data: {
      labels: [],
      datasets: models.flatMap((m, i) => [
        line(`${i === 0 ? "A" : "B"}: ${m.label}`, MONITOR_COLORS[i]),
        line(`${i === 0 ? "A" : "B"} eşiği`, MONITOR_COLORS[i], { borderDash: [6, 4], borderWidth: 1 }),
      ]),
    },
    options: {
      maintainAspectRatio: false,
      animation: false,
      scales: { y: { min: 0, max: 1, title: { display: true, text: "Risk" } }, x: { title: { display: true, text: "Döngü" } } },
      plugins: { legend: { labels: { filter: (item) => !item.text.endsWith("eşiği") } } },
    },
  });

  const sensors = models[0].sensors.filter((name) => name in deviations).slice(0, SENSOR_COLORS.length);
  $("mon-sensor-hint").textContent = sensors.length > 0
    ? "Her sensörün, motorun ilk 30 sağlıklı döngüsündeki ortalamasından kaç standart sapma uzaklaştığı."
      + (models[0].sensors.length > sensors.length ? ` İlk ${sensors.length} sensör gösteriliyor.` : "")
    : "Model A sensör seçmiyor (PCA), bu yüzden gösterilecek tek tek sensör yok.";
  drawChart("mon-sensor-chart", {
    type: "line",
    data: { labels: [], datasets: sensors.map((name, i) => ({ ...line(name, SENSOR_COLORS[i]), sensor: name })) },
    options: {
      maintainAspectRatio: false,
      animation: false,
      scales: { y: { title: { display: true, text: "Sapma (σ)" } }, x: { title: { display: true, text: "Döngü" } } },
    },
  });
}

function renderFrame() {
  const { cycles, models, deviations, failure_cycle: failureCycle, window_start: windowStart } = mon.trace;
  const end = mon.index + 1;
  const cycle = cycles[mon.index];

  const riskChart = charts["mon-risk-chart"];
  riskChart.data.labels = cycles.slice(0, end);
  models.forEach((m, i) => {
    riskChart.data.datasets[2 * i].data = m.risk.slice(0, end);
    riskChart.data.datasets[2 * i + 1].data = Array(end).fill(m.threshold);
  });
  riskChart.update("none");

  const sensorChart = charts["mon-sensor-chart"];
  sensorChart.data.labels = cycles.slice(0, end);
  sensorChart.data.datasets.forEach((d) => { d.data = deviations[d.sensor].slice(0, end); });
  sensorChart.update("none");

  $("mon-cycle").textContent = `Döngü ${cycle}`;
  $("mon-cards").replaceChildren(...models.map((m, i) => {
    const risk = m.risk[mon.index];
    const alarm = risk >= m.threshold;
    const firstSeen = m.first_alarm !== null && m.first_alarm <= cycle;
    const card = document.createElement("div");
    card.className = `card${alarm ? " alarm" : ""}`;
    card.style.borderLeft = `4px solid ${MONITOR_COLORS[i]}`;
    card.innerHTML = `
      <span class="card-label">${i === 0 ? "Model A" : "Model B"} · ${modelName(m)}</span>
      <span class="card-value">${alarm ? "⚠ ARIZA UYARISI" : "Normal"}</span>
      <span class="card-label">Risk ${risk.toFixed(2)} / eşik ${m.threshold.toFixed(2)}
        · ${m.method === "pca" ? `${m.sensors.length} PCA bileşeni` : `${m.sensors.length} sensör`}
        ${firstSeen ? `· İlk uyarı: döngü ${m.first_alarm}` : ""}</span>`;
    return card;
  }));

  const finished = mon.index === cycles.length - 1;
  $("mon-summary").hidden = !finished;
  if (finished) {
    const lines = models.map((m, i) => {
      const name = i === 0 ? "Model A" : "Model B";
      if (m.first_alarm === null) return `${name} hiç uyarı vermedi.`;
      const early = m.early_alarms > 0 ? ` Arıza bölgesinden önce ${m.early_alarms} döngüde de uyardı (erken/yanlış uyarı).` : "";
      return `${name}: ilk uyarı döngü ${m.first_alarm}, yani arızadan ${m.lead_cycles} döngü önce.${early}`;
    });
    $("mon-summary").textContent =
      `Arıza döngüsü: ${failureCycle} (arıza bölgesi: döngü ${windowStart} ve sonrası). ${lines.join(" ")}`;
  }
}

function stopPlayback() {
  clearInterval(mon.timer);
  mon.timer = null;
  $("mon-play").textContent = "Oynat";
}

function startPlayback() {
  if (mon.index === mon.trace.cycles.length - 1) mon.index = 0;
  $("mon-play").textContent = "Duraklat";
  mon.timer = setInterval(() => {
    mon.index += 1;
    renderFrame();
    if (mon.index === mon.trace.cycles.length - 1) stopPlayback();
  }, Number($("mon-speed").value));
}

function initMonitor() {
  ["mon-engine", "mon-model-a", "mon-model-b"].forEach((id) => $(id).addEventListener("change", loadTrace));
  $("mon-play").addEventListener("click", () => (mon.timer ? stopPlayback() : startPlayback()));
  $("mon-reset").addEventListener("click", () => {
    stopPlayback();
    mon.index = 0;
    renderFrame();
  });
  $("mon-speed").addEventListener("change", () => {
    if (mon.timer) { stopPlayback(); startPlayback(); }
  });
  // Model yönetiminde yeni model eğitilmiş olabilir, sekmeye her girişte liste yenilenir.
  document.querySelector('nav button[data-screen="monitor"]').addEventListener("click", loadMonitorOptions);
  loadMonitorOptions();
}

initMonitor();
