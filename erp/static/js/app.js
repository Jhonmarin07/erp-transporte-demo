// Utilidades compartidas por todas las páginas del ERP (sin frameworks).
const ERP = (() => {
  const moneda = new Intl.NumberFormat("es-CO", { style: "currency", currency: "COP", maximumFractionDigits: 0 });
  const entero = new Intl.NumberFormat("es-CO", { maximumFractionDigits: 0 });
  const graficos = {};

  const fmt = {
    money: (v) => (v === null || v === undefined ? "—" : moneda.format(v)),
    num: (v) => (v === null || v === undefined ? "—" : entero.format(v)),
    pct: (v) => (v === null || v === undefined ? "—" : (v * 100).toFixed(1) + " %"),
    millones: (v) => "$" + (v / 1e6).toLocaleString("es-CO", { maximumFractionDigits: 1 }) + " M",
  };

  function parametros() {
    const form = document.getElementById("filtros");
    const datos = new URLSearchParams();
    new FormData(form).forEach((valor, clave) => { if (valor) datos.set(clave, valor); });
    return datos;
  }

  async function cargar(url) {
    const estado = document.getElementById("estado");
    estado.textContent = "Cargando…";
    const inicio = performance.now();
    const resp = await fetch(url + "?" + parametros().toString());
    const datos = await resp.json();
    if (!resp.ok) {
      estado.textContent = "Error: " + (datos.error || resp.statusText);
      throw new Error(datos.error);
    }
    const ms = Math.round(performance.now() - inicio);
    estado.textContent = `Periodo ${datos.periodo.desde} a ${datos.periodo.hasta} · respuesta en ${ms} ms`;
    const form = document.getElementById("filtros");
    form.desde.value = datos.periodo.desde;
    form.hasta.value = datos.periodo.hasta;
    return datos;
  }

  function tabla(id, columnas, filas) {
    const cab = columnas.map((c) => `<th class="${c.num ? "num" : ""}">${c.titulo}</th>`).join("");
    const cuerpo = filas.map((f) => "<tr>" + columnas.map((c) => {
      const valor = c.render ? c.render(f[c.clave], f) : (f[c.clave] ?? "—");
      return `<td class="${c.num ? "num" : ""}">${valor}</td>`;
    }).join("") + "</tr>").join("");
    document.getElementById(id).innerHTML =
      `<div class="tabla-envoltura"><table><thead><tr>${cab}</tr></thead><tbody>${cuerpo}</tbody></table></div>`;
  }

  function grafico(id, opciones) {
    if (graficos[id]) graficos[id].destroy();
    const base = {
      chart: { fontFamily: "inherit", toolbar: { show: false }, height: 300, animations: { enabled: false } },
      dataLabels: { enabled: false },
      colors: ["#2f6fb0", "#1e8e5a", "#c0392b", "#b7791f", "#6b4fa3", "#17a2b8", "#8a94a6"],
      grid: { borderColor: "#e3e7ef" },
    };
    graficos[id] = new ApexCharts(document.getElementById(id), {
      ...base, ...opciones, chart: { ...base.chart, ...(opciones.chart || {}) },
    });
    graficos[id].render();
  }

  function kpi(id, valor, variacion) {
    const el = document.getElementById(id);
    el.querySelector("strong").textContent = valor;
    const nota = el.querySelector("small");
    if (nota && variacion !== undefined) {
      if (variacion === null) { nota.textContent = "sin periodo anterior"; nota.className = ""; return; }
      const signo = variacion >= 0 ? "▲" : "▼";
      nota.textContent = `${signo} ${(Math.abs(variacion) * 100).toFixed(1)} % vs. periodo anterior`;
      nota.className = variacion >= 0 ? "sube" : "baja";
    }
  }

  function alEnviar(funcion) {
    document.getElementById("filtros").addEventListener("submit", (e) => { e.preventDefault(); funcion(); });
    funcion();
  }

  function enlaceExcel(id, url) {
    document.getElementById(id).href = url + "?" + parametros().toString();
  }

  return { fmt, cargar, tabla, grafico, kpi, alEnviar, enlaceExcel };
})();
