(function () {
  "use strict";

  var DATA_URL = "data/estadisticas-youtube.json";
  var REFRESH_MS = 5 * 60 * 1000;

  var style = document.createElement("style");
  style.textContent = `
    .nova-stats {
      margin: 16px 0 20px;
      padding: 18px;
      background: var(--card);
      border: 1px solid var(--line);
      border-radius: 8px;
    }
    .nova-stats h2 {
      margin: 0 0 4px;
      font: 600 20px/1.2 var(--serif);
    }
    .nova-stats-sub {
      color: var(--muted);
      font-size: 13px;
      margin: 0 0 14px;
    }
    .nova-stats-total {
      font: 600 42px/1.1 var(--serif);
      letter-spacing: -1px;
      margin: 8px 0 2px;
      font-variant-numeric: tabular-nums;
    }
    .nova-stats-label {
      color: var(--muted);
      font-size: 13px;
      margin-bottom: 16px;
    }
    .nova-stats-list {
      border-top: 1px solid var(--line);
    }
    .nova-stats-item {
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      gap: 12px;
      padding: 10px 0;
      border-bottom: 1px solid var(--line);
      font-size: 14px;
    }
    .nova-stats-item a {
      color: var(--ink);
      text-decoration-color: var(--muted);
      text-underline-offset: 3px;
      min-width: 0;
    }
    .nova-stats-views {
      flex: none;
      font-weight: 600;
      white-space: nowrap;
      font-variant-numeric: tabular-nums;
    }
    .nova-stats-status {
      color: var(--muted);
      font-size: 12px;
      margin: 12px 0 0;
    }
    .nova-stats-error {
      color: var(--bad);
    }
  `;
  document.head.appendChild(style);

  var panel = document.createElement("section");
  panel.className = "nova-stats";
  panel.setAttribute("aria-label", "Estadísticas de publicaciones");

  panel.innerHTML = `
    <h2>Impacto de nuestras publicaciones</h2>
    <p class="nova-stats-sub">Rendimiento acumulado del canal NOVA NEWS</p>
    <div class="nova-stats-total" id="novaStatsTotal">—</div>
    <div class="nova-stats-label">Visualizaciones acumuladas</div>
    <div class="nova-stats-list" id="novaStatsList"></div>
    <p class="nova-stats-status" id="novaStatsStatus">Cargando estadísticas…</p>
  `;

  var header = document.querySelector(".wrap > header");
  if (header) {
    header.insertAdjacentElement("afterend", panel);
  } else {
    return;
  }

  var totalEl = document.getElementById("novaStatsTotal");
  var listEl = document.getElementById("novaStatsList");
  var statusEl = document.getElementById("novaStatsStatus");

  function formatNumber(value) {
    return Number(value).toLocaleString("es-CL");
  }

  function render(data) {
    var videos = data && data.videos ? data.videos : {};
    var ids = Object.keys(videos);

    if (!ids.length) {
      throw new Error("El archivo no contiene publicaciones.");
    }

    var items = ids.map(function (id) {
      var video = videos[id];
      return {
        id: id,
        titulo: video.titulo || "Publicación de NOVA NEWS",
        vistas: Number(video.viewCount) || 0
      };
    });

    var total = items.reduce(function (sum, item) {
      return sum + item.vistas;
    }, 0);

    items.sort(function (a, b) {
      return b.vistas - a.vistas;
    });

    totalEl.textContent = formatNumber(total);
    listEl.textContent = "";

    items.forEach(function (item) {
      var row = document.createElement("div");
      row.className = "nova-stats-item";

      var link = document.createElement("a");
      link.href = "https://www.youtube.com/watch?v=" +
        encodeURIComponent(item.id);
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      link.textContent = item.titulo;

      var views = document.createElement("span");
      views.className = "nova-stats-views";
      views.textContent = formatNumber(item.vistas) + " vistas";

      row.appendChild(link);
      row.appendChild(views);
      listEl.appendChild(row);
    });

    var updated = data.actualizado
      ? new Date(data.actualizado).toLocaleString("es-CL")
      : "No informada";

    statusEl.className = "nova-stats-status";
    statusEl.textContent =
      items.length + " publicaciones · Actualizado: " + updated;
  }

  function loadStats() {
    fetch(DATA_URL + "?t=" + Date.now(), { cache: "no-store" })
      .then(function (response) {
        if (!response.ok) {
          throw new Error("No se pudo leer el archivo de estadísticas.");
        }
        return response.json();
      })
      .then(render)
      .catch(function (error) {
        statusEl.className = "nova-stats-status nova-stats-error";
        statusEl.textContent =
          "No se pudieron cargar las estadísticas: " + error.message;
      });
  }

  loadStats();
  setInterval(loadStats, REFRESH_MS);
})();
