(function () {
  "use strict";

  var DATA_URL = "/data/estadisticas-youtube.json";
  var SECTION_ID = "nova-impact-section";

  var css = `
    #${SECTION_ID} {
      position: relative;
      margin: 0 0 clamp(55px, 8vw, 100px);
      padding: clamp(25px, 4vw, 48px);
      background: var(--paper, #fbfaf6);
      color: var(--ink, #151613);
      border: 1px solid var(--line, #d8d6cc);
      overflow: hidden;
    }
    #${SECTION_ID}::before {
      content: "";
      position: absolute;
      left: 0; top: 0; bottom: 0;
      width: 5px;
      background: var(--acid, #d7ff43);
    }
    #${SECTION_ID} .impact-top {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 15px;
      flex-wrap: wrap;
      margin-bottom: 30px;
    }
    #${SECTION_ID} .impact-kicker,
    #${SECTION_ID} .impact-status,
    #${SECTION_ID} .impact-meta,
    #${SECTION_ID} .impact-rank {
      font: 9px var(--mono, monospace);
      letter-spacing: .13em;
      text-transform: uppercase;
      color: var(--muted, #77786f);
    }
    #${SECTION_ID} .impact-status {
      display: flex;
      align-items: center;
      gap: 8px;
    }
    #${SECTION_ID} .impact-status::before {
      content: "";
      width: 7px; height: 7px;
      border-radius: 50%;
      background: var(--acid, #d7ff43);
    }
    #${SECTION_ID} .impact-heading {
      display: grid;
      grid-template-columns: minmax(0, 1fr) auto;
      align-items: end;
      gap: 25px;
      margin-bottom: 35px;
    }
    #${SECTION_ID} .impact-heading h2 {
      max-width: 850px;
      font: 500 clamp(34px, 5.5vw, 72px)/.91 var(--serif, Georgia, serif);
      letter-spacing: -.055em;
      margin: 12px 0 0;
    }
    #${SECTION_ID} .impact-total {
      font: 500 clamp(55px, 10vw, 112px)/.82 var(--serif, Georgia, serif);
      letter-spacing: -.075em;
      font-variant-numeric: tabular-nums;
      white-space: nowrap;
    }
    #${SECTION_ID} .impact-total-label {
      margin-top: 13px;
      font: 9px var(--mono, monospace);
      letter-spacing: .1em;
      text-transform: uppercase;
      color: var(--muted, #77786f);
    }
    #${SECTION_ID} .impact-list-heading {
      display: flex;
      justify-content: space-between;
      gap: 15px;
      align-items: center;
      padding: 13px 0;
      border-top: 1px solid var(--ink, #151613);
      border-bottom: 1px solid var(--line, #d8d6cc);
      margin-bottom: 0;
    }
    #${SECTION_ID} .impact-list-heading strong {
      font: 800 10px var(--sans, Arial, sans-serif);
      letter-spacing: .1em;
      text-transform: uppercase;
    }
    #${SECTION_ID} .impact-list-heading span {
      font: 9px var(--mono, monospace);
      color: var(--muted, #77786f);
      text-transform: uppercase;
    }
    #${SECTION_ID} .impact-item {
      display: grid;
      grid-template-columns: 34px minmax(0, 1fr) auto;
      align-items: center;
      gap: 15px;
      padding: 17px 0;
      border-bottom: 1px solid var(--line, #d8d6cc);
    }
    #${SECTION_ID} .impact-rank {
      font-size: 10px;
    }
    #${SECTION_ID} .impact-title {
      font: 500 clamp(17px, 2vw, 23px)/1.08 var(--serif, Georgia, serif);
      letter-spacing: -.025em;
      overflow-wrap: anywhere;
    }
    #${SECTION_ID} .impact-views {
      font: 500 clamp(21px, 2.8vw, 31px)/1 var(--serif, Georgia, serif);
      font-variant-numeric: tabular-nums;
      white-space: nowrap;
    }
    #${SECTION_ID} .impact-bottom {
      display: flex;
      justify-content: space-between;
      flex-wrap: wrap;
      gap: 10px 20px;
      padding-top: 18px;
      font: 9px var(--mono, monospace);
      letter-spacing: .07em;
      text-transform: uppercase;
      color: var(--muted, #77786f);
    }
    #${SECTION_ID} .impact-error {
      padding: 20px 0;
      color: var(--muted, #77786f);
      font-size: 13px;
    }
    @media(max-width:600px) {
      #${SECTION_ID} { padding: 23px 18px; }
      #${SECTION_ID} .impact-heading {
        grid-template-columns: 1fr;
        gap: 22px;
      }
      #${SECTION_ID} .impact-total {
        font-size: clamp(62px, 17vw, 86px);
      }
      #${SECTION_ID} .impact-item {
        grid-template-columns: 25px minmax(0, 1fr) auto;
        gap: 9px;
        padding: 15px 0;
      }
      #${SECTION_ID} .impact-title { font-size: 17px; }
      #${SECTION_ID} .impact-views { font-size: 21px; }
      #${SECTION_ID} .impact-list-heading span { text-align: right; }
    }
  `;

  function formatNumber(value) {
    return Number(value || 0).toLocaleString("es-CL");
  }

  function createSection() {
    if (document.getElementById(SECTION_ID)) return;

    var monthly = document.querySelector(".monthly-views");
    if (!monthly) return;

    var style = document.createElement("style");
    style.textContent = css;
    document.head.appendChild(style);

    var section = document.createElement("section");
    section.id = SECTION_ID;
    section.setAttribute("aria-label", "Impacto de las publicaciones de Nova News");

    section.innerHTML = `
      <div class="impact-top">
        <div class="impact-kicker">NOVA NEWS / IMPACTO DIGITAL</div>
        <div class="impact-status" id="novaImpactStatus">ACTUALIZANDO</div>
      </div>
      <div class="impact-heading">
        <div>
          <div class="impact-kicker">EL ALCANCE DE NUESTRAS HISTORIAS</div>
          <h2>Las historias también se miden.</h2>
        </div>
        <div>
          <div class="impact-total" id="novaImpactTotal">—</div>
          <div class="impact-total-label">Visualizaciones acumuladas</div>
        </div>
      </div>
      <div class="impact-list-heading">
        <strong>Publicaciones con mayor impacto</strong>
        <span id="novaImpactCount">VIDEOS PUBLICADOS</span>
      </div>
      <div id="novaImpactList">
        <div class="impact-error">Cargando estadísticas de publicaciones…</div>
      </div>
      <div class="impact-bottom">
        <span>Fuente: YouTube Data API</span>
        <span id="novaImpactUpdated">Esperando actualización</span>
      </div>
    `;

    monthly.insertAdjacentElement("afterend", section);
  }

  function render(data) {
    var videos = data && data.videos ? data.videos : {};
    var entries = Object.keys(videos).map(function (id) {
      var video = videos[id] || {};
      return {
        id: id,
        title: video.titulo || video.title || "Publicación Nova News",
        views: Number(video.viewCount || 0)
      };
    });

    entries.sort(function (a, b) {
      return b.views - a.views;
    });

    var total = entries.reduce(function (sum, item) {
      return sum + item.views;
    }, 0);

    document.getElementById("novaImpactTotal").textContent =
      formatNumber(total);

    document.getElementById("novaImpactCount").textContent =
      entries.length + (entries.length === 1 ? " VIDEO" : " VIDEOS");

    var list = document.getElementById("novaImpactList");

    if (!entries.length) {
      list.innerHTML =
        '<div class="impact-error">Todavía no hay publicaciones disponibles.</div>';
    } else {
      list.innerHTML = entries.map(function (item, index) {
        return `
          <div class="impact-item">
            <div class="impact-rank">${String(index + 1).padStart(2, "0")}</div>
            <div class="impact-title">${escapeHTML(item.title)}</div>
            <div class="impact-views">${formatNumber(item.views)}</div>
          </div>
        `;
      }).join("");
    }

    var updated = data && data.actualizado
      ? new Date(data.actualizado)
      : null;

    document.getElementById("novaImpactUpdated").textContent =
      updated && !isNaN(updated.getTime())
        ? "ACTUALIZADO · " + updated.toLocaleString("es-CL", {
            day: "2-digit",
            month: "short",
            hour: "2-digit",
            minute: "2-digit"
          })
        : "ESTADÍSTICAS DE YOUTUBE";
    
    document.getElementById("novaImpactStatus").textContent = "DATOS CONECTADOS";
  }

  function escapeHTML(value) {
    return String(value).replace(/[&<>"']/g, function (character) {
      return {
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#39;"
      }[character];
    });
  }

  function loadData() {
    fetch(DATA_URL + "?t=" + Date.now(), { cache: "no-store" })
      .then(function (response) {
        if (!response.ok) throw new Error("No se pudo cargar el archivo");
        return response.json();
      })
      .then(render)
      .catch(function (error) {
        console.error("NOVA IMPACT:", error);
        var status = document.getElementById("novaImpactStatus");
        var list = document.getElementById("novaImpactList");
        if (status) status.textContent = "SIN CONEXIÓN";
        if (list) {
          list.innerHTML =
            '<div class="impact-error">No fue posible cargar las estadísticas. Se intentará nuevamente.</div>';
        }
      });
  }

  function init() {
    createSection();
    if (!document.getElementById(SECTION_ID)) return;
    loadData();
    setInterval(loadData, 300000);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
