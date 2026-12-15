(function () {
  "use strict";

  var MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"];
  var DIAS = ["dom", "lun", "mar", "mié", "jue", "vie", "sáb"];
  var NS = "http://www.w3.org/2000/svg";

  function safe(fn, name) {
    try { fn(); } catch (err) { if (window.console) { console.warn("[init] " + name, err); } }
  }
  function each(sel, fn, raiz) {
    Array.prototype.forEach.call((raiz || document).querySelectorAll(sel), fn);
  }
  /* Colombia: $3.650 (punto de miles, sin centavos). Mexico: $1,234.50 (coma de miles, dos decimales). */
  var DEC = parseInt((document.body && document.body.getAttribute("data-dec")) || "0", 10) || 0;
  var MIL = DEC ? "," : ".", COMA = DEC ? "." : ",";
  function miles(s) { return s.replace(/\B(?=(\d{3})+(?!\d))/g, MIL); }
  function cop(n) {
    if (!DEC) { return "$" + miles(String(Math.round(n))); }
    var s = (Math.round(n * 100) / 100).toFixed(2).split(".");
    return "$" + miles(s[0]) + "." + s[1];
  }
  function numero(n) {
    var s = String(Math.round(n * 100) / 100).split(".");
    return miles(s[0]) + (s[1] ? COMA + s[1] : "");
  }
  function fechaISO(iso) {
    var p = iso.split("-");
    return new Date(+p[0], +p[1] - 1, +p[2]);
  }
  function fechaMedia(f) {
    return DIAS[f.getDay()] + " " + f.getDate() + " " + MESES[f.getMonth()];
  }

  /* ---------- buscador del inicio ---------- */
  function initBuscador() {
    var form = document.querySelector("[data-buscador]");
    if (!form) { return; }
    var B = window.__BRAND__ || {};
    var base = document.body.getAttribute("data-base") || "";
    var prod = form.querySelector("[data-b-prod]");
    var plaza = form.querySelector("[data-b-plaza]");
    function plazasDe(p) {
      var idx = (B.tiene || {})[p] || [];
      var mapa = {};
      idx.forEach(function (i) { mapa[(B.plazas || [])[i]] = true; });
      return mapa;
    }
    function ajustar() {
      var hay = plazasDe(prod.value);
      for (var i = 0; i < plaza.options.length; i++) {
        var o = plaza.options[i];
        o.disabled = !!o.value && !hay[o.value];
      }
      var sel = plaza.options[plaza.selectedIndex];
      if (sel && sel.disabled) { plaza.value = ""; }
    }
    prod.addEventListener("change", ajustar);
    ajustar();
    form.addEventListener("submit", function (ev) {
      ev.preventDefault();
      var hay = plazasDe(prod.value);
      var url = plaza.value && hay[plaza.value]
        ? "precio/" + prod.value + "-" + plaza.value + ".html"
        : "productos/" + prod.value + ".html";
      window.location.href = base + url;
    });
  }

  /* ---------- calculadora de carga ---------- */
  function initCalc() {
    each("[data-calc]", function (caja) {
      var cant = caja.querySelector("[data-calc-cant]");
      var uni = caja.querySelector("[data-calc-uni]");
      var kg = caja.querySelector("[data-calc-kg]");
      function calc() {
        var q = parseFloat(String(cant.value).replace(",", "."));
        var f = parseFloat(uni.value);
        var ok = isFinite(q) && q >= 0;
        ["min", "prom", "max"].forEach(function (k) {
          var precio = parseFloat(caja.getAttribute("data-" + k));
          caja.querySelector("[data-calc-" + k + "]").textContent = ok ? cop(q * f * precio) : "—";
        });
        if (kg) { kg.textContent = ok ? "Son " + numero(q * f) + " kilos." : "Escribe una cantidad."; }
      }
      cant.addEventListener("input", calc);
      uni.addEventListener("change", calc);
      calc();
    });
  }

  /* ---------- grafica (se dibuja con las filas de la tabla de reportes) ---------- */
  function el(nombre, attrs, padre, texto) {
    var n = document.createElementNS(NS, nombre);
    for (var k in attrs) { if (Object.prototype.hasOwnProperty.call(attrs, k)) { n.setAttribute(k, attrs[k]); } }
    if (texto != null) { n.textContent = texto; }
    if (padre) { padre.appendChild(n); }
    return n;
  }
  function escala(lo, hi, n) {
    if (hi <= lo) { hi = lo + 1; }
    var bruto = (hi - lo) / n;
    var mag = Math.pow(10, Math.floor(Math.log(bruto) / Math.LN10));
    if (mag < (DEC ? 0.1 : 1)) { mag = DEC ? 0.1 : 1; }
    var pasos = mag >= 100 || DEC ? [1, 2, 2.5, 5, 10] : [1, 2, 5, 10];
    var paso = mag * 10;
    for (var i = 0; i < pasos.length; i++) {
      if (pasos[i] * mag >= bruto) { paso = pasos[i] * mag; break; }
    }
    var y0 = Math.floor(lo / paso) * paso;
    var y1 = Math.ceil(hi / paso) * paso;
    var ticks = [];
    for (var v = y0; v <= y1 + paso / 1000; v += paso) { ticks.push(Math.round(v * 100) / 100); }
    return { y0: y0, y1: y1, ticks: ticks };
  }
  function dibujar(svg, ancho, pts) {
    var W = Math.max(260, Math.floor(ancho));
    var movil = W < 520;
    var H = movil ? 230 : 300, L = movil ? 54 : 66, R = movil ? 64 : 78, T = 18, B = 32;
    while (svg.firstChild) { svg.removeChild(svg.firstChild); }
    svg.setAttribute("viewBox", "0 0 " + W + " " + H);
    svg.setAttribute("height", H);
    var t0 = +pts[0].f, t1 = +pts[pts.length - 1].f, lo = Infinity, hi = -Infinity;
    pts.forEach(function (p) { lo = Math.min(lo, p.min); hi = Math.max(hi, p.max); });
    var e = escala(lo, hi, movil ? 3 : 4);
    var compacto = e.y1 >= 10000;
    function X(t) { return L + (t - t0) / ((t1 - t0) || 1) * (W - L - R); }
    function Y(v) { return T + (1 - (v - e.y0) / (e.y1 - e.y0)) * (H - T - B); }
    function r1(n) { return Math.round(n * 10) / 10; }

    e.ticks.forEach(function (t) {
      var y = r1(Y(t));
      el("line", { "class": "g-grid", x1: L, x2: W - R, y1: y, y2: y }, svg);
      el("text", { "class": "g-eje", x: L - 8, y: y + 4, "text-anchor": "end" }, svg,
        compacto ? "$" + String(t / 1000).replace(".", COMA) + " mil"
          : (DEC && t % 1 === 0 ? "$" + miles(String(t)) : cop(t)));
    });
    el("line", { "class": "g-base", x1: L, x2: W - R, y1: H - B, y2: H - B }, svg);

    var m = new Date(pts[0].f.getFullYear(), pts[0].f.getMonth() + 1, 1);
    var primero = null;
    while (+m <= t1) {
      var x = r1(X(+m));
      if (primero === null) { primero = x; }
      el("line", { "class": "g-base", x1: x, x2: x, y1: H - B, y2: H - B + 5 }, svg);
      el("text", { "class": "g-eje", x: x, y: H - B + 20, "text-anchor": "middle" }, svg, MESES[m.getMonth()]);
      m = new Date(m.getFullYear(), m.getMonth() + 1, 1);
    }
    if (primero === null || primero - L > 64) {
      el("text", { "class": "g-eje", x: L, y: H - B + 20, "text-anchor": "start" }, svg,
        pts[0].f.getDate() + " " + MESES[pts[0].f.getMonth()]);
    }

    var arriba = pts.map(function (p) { return r1(X(+p.f)) + "," + r1(Y(p.max)); });
    var abajo = pts.slice().reverse().map(function (p) { return r1(X(+p.f)) + "," + r1(Y(p.min)); });
    el("polygon", { "class": "g-franja", points: arriba.concat(abajo).join(" ") }, svg);
    el("path", {
      "class": "g-linea",
      d: pts.map(function (p, i) { return (i ? "L" : "M") + r1(X(+p.f)) + " " + r1(Y(p.prom)); }).join("")
    }, svg);

    var cruz = el("g", { "class": "g-cruz" }, svg);
    cruz.style.display = "none";
    var cruzL = el("line", { "class": "g-cruz-l", y1: T, y2: H - B }, cruz);
    var cruzP = el("circle", { "class": "g-punto", r: 4.5 }, cruz);

    var u = pts[pts.length - 1];
    el("circle", { "class": "g-punto", cx: r1(X(+u.f)), cy: r1(Y(u.prom)), r: 4.5 }, svg);
    el("text", { "class": "g-valor", x: r1(X(+u.f)) + 10, y: r1(Y(u.prom)) + 4.5 }, svg, cop(u.prom));

    return { X: X, Y: Y, W: W, cruz: cruz, cruzL: cruzL, cruzP: cruzP };
  }

  function initGraficas() {
    each("[data-grafica]", function (fig) {
      var tabla = document.querySelector("[data-hist]");
      if (!tabla) { return; }
      var pts = [];
      each("tbody tr", function (tr) {
        var d = tr.getAttribute("data-d"), n = (tr.getAttribute("data-n") || "").split(",");
        if (d && n.length === 3) { pts.push({ f: fechaISO(d), min: +n[0], prom: +n[1], max: +n[2] }); }
      }, tabla);
      pts.sort(function (a, b) { return a.f - b.f; });
      if (pts.length < 3) { return; }

      fig.hidden = false;
      var caja = fig.querySelector(".grafica-caja");
      var svg = fig.querySelector("svg");
      var tip = fig.querySelector(".tip");
      var vivo = fig.querySelector("[data-vivo]");
      var geo = null, activo = -1, anchoPintado = 0;

      function marcar(i, hablar) {
        activo = i;
        var p = pts[i], x = geo.X(+p.f), y = geo.Y(p.prom);
        geo.cruz.style.display = "";
        geo.cruzL.setAttribute("x1", x);
        geo.cruzL.setAttribute("x2", x);
        geo.cruzP.setAttribute("cx", x);
        geo.cruzP.setAttribute("cy", y);
        tip.children[0].textContent = cop(p.prom) + " el kilo";
        tip.children[1].textContent = fechaMedia(p.f);
        tip.children[2].textContent = "mín " + cop(p.min) + " · máx " + cop(p.max);
        tip.hidden = false;
        var tw = tip.offsetWidth, izq = x + 12;
        if (izq + tw > geo.W - 4) { izq = x - 12 - tw; }
        if (izq < 4) { izq = 4; }
        tip.style.left = izq + "px";
        if (hablar && vivo) {
          vivo.textContent = fechaMedia(p.f) + ": " + cop(p.prom) + " el kilo, entre " + cop(p.min) + " y " + cop(p.max) + ".";
        }
      }
      function quitar() {
        activo = -1;
        tip.hidden = true;
        if (geo) { geo.cruz.style.display = "none"; }
      }
      function cercano(px) {
        var mejor = 0, dist = Infinity;
        for (var i = 0; i < pts.length; i++) {
          var dd = Math.abs(geo.X(+pts[i].f) - px);
          if (dd < dist) { dist = dd; mejor = i; }
        }
        return mejor;
      }
      function pintar() {
        var w = caja.clientWidth;
        if (!w || w === anchoPintado) { return; }
        anchoPintado = w;
        geo = dibujar(svg, w, pts);
        if (activo >= 0) { marcar(activo); }
      }
      function alPuntero(ev) {
        if (!geo) { return; }
        marcar(cercano(ev.clientX - svg.getBoundingClientRect().left));
      }

      pintar();
      caja.addEventListener("pointermove", alPuntero);
      caja.addEventListener("pointerdown", alPuntero);
      caja.addEventListener("pointerleave", function (ev) { if (ev.pointerType === "mouse") { quitar(); } });
      document.addEventListener("pointerdown", function (ev) { if (!caja.contains(ev.target)) { quitar(); } });
      caja.addEventListener("focus", function () { if (geo && activo < 0) { marcar(pts.length - 1, true); } });
      caja.addEventListener("blur", quitar);
      caja.addEventListener("keydown", function (ev) {
        if (!geo) { return; }
        var i = activo < 0 ? pts.length - 1 : activo;
        if (ev.key === "ArrowLeft") { i = Math.max(0, i - 1); }
        else if (ev.key === "ArrowRight") { i = Math.min(pts.length - 1, i + 1); }
        else if (ev.key === "Home") { i = 0; }
        else if (ev.key === "End") { i = pts.length - 1; }
        else if (ev.key === "Escape") { quitar(); return; }
        else { return; }
        ev.preventDefault();
        marcar(i, true);
      });

      var espera = null;
      function repintar() { clearTimeout(espera); espera = setTimeout(pintar, 120); }
      if (window.ResizeObserver) { new ResizeObserver(repintar).observe(caja); }
      else { window.addEventListener("resize", repintar); }
    });
  }

  /* ---------- tabla de reportes: primero 10, el resto con un boton ---------- */
  function initHist() {
    each("[data-hist]", function (tabla) {
      var filas = tabla.querySelectorAll("tbody tr");
      if (filas.length <= 10) { return; }
      if (tabla.getAttribute("data-listo")) { return; }
      tabla.setAttribute("data-listo", "1");
      for (var i = 10; i < filas.length; i++) { filas[i].hidden = true; }
      var btn = document.createElement("button");
      btn.type = "button";
      btn.className = "btn-sec";
      btn.textContent = "Ver los " + filas.length + " reportes";
      btn.addEventListener("click", function () {
        for (var j = 0; j < filas.length; j++) { filas[j].hidden = false; }
        if (btn.parentNode) { btn.parentNode.removeChild(btn); }
      });
      var caja = tabla.parentNode;
      caja.parentNode.insertBefore(btn, caja.nextSibling);
    });
  }

  /* ---------- aparicion suave ---------- */
  function initReveals() {
    var items = document.querySelectorAll(".reveal");
    if (!items.length) { return; }
    function mostrarTodo() { each(".reveal", function (n) { n.classList.add("is-in"); }); }
    if (!("IntersectionObserver" in window)) { mostrarTodo(); return; }
    var io = new IntersectionObserver(function (entradas) {
      entradas.forEach(function (en) {
        if (en.isIntersecting) { en.target.classList.add("is-in"); io.unobserve(en.target); }
      });
    }, { threshold: 0.01, rootMargin: "0px 0px 8% 0px" });
    each(".reveal", function (n) { io.observe(n); });
    setTimeout(mostrarTodo, 6000);
  }

  function arrancar() {
    safe(initBuscador, "buscador");
    safe(initCalc, "calculadora");
    safe(initGraficas, "graficas");
    safe(initHist, "historial");
    safe(initReveals, "reveals");
  }
  if (document.readyState === "loading") { document.addEventListener("DOMContentLoaded", arrancar); }
  else { arrancar(); }
})();
