/* Pantalla de juego.
 *
 * El navegador muestra y anima; Django decide. Cada jugada se envía con fetch,
 * el token CSRF y un número de secuencia; si la red falla se reintenta con el
 * MISMO número, así el servidor nunca la aplica dos veces. El reloj se dibuja a
 * partir de los segundos restantes que envía el servidor en cada respuesta.
 */
(function () {
  "use strict";

  const config = JSON.parse(document.getElementById("config-partida").textContent);
  const nivel = config.nivel;
  const N = nivel.tamano;
  const [FILAS_BLOQUE, COLS_BLOQUE] = nivel.bloque;
  const csrf = document.querySelector("[name=csrfmiddlewaretoken]").value;
  const CLAVE_NOTAS = "sudoku-notas-" + config.partida_id;

  const $ = (id) => document.getElementById(id);
  const ui = {
    tablero: $("tablero"),
    teclado: $("teclado"),
    tiempo: $("tiempo"),
    indicadorTiempo: $("indicador-tiempo"),
    errores: $("errores"),
    puntosError: $("puntos-error"),
    indicadorErrores: $("indicador-errores"),
    pistas: $("pistas"),
    pistasBoton: $("pistas-boton"),
    faltan: $("faltan"),
    btnNotas: $("btn-notas"),
    btnBorrar: $("btn-borrar"),
    btnDeshacer: $("btn-deshacer"),
    btnPista: $("btn-pista"),
    btnAudio: $("btn-audio"),
    btnAbandonar: $("btn-abandonar"),
    panelAudio: $("panel-audio"),
    estadoRed: $("estado-red"),
    aviso: $("aviso"),
    telonInicio: $("telon-inicio"),
    telonTiempo: $("telon-tiempo"),
    btnComenzar: $("btn-comenzar"),
    telonFin: $("telon-fin"),
    dlgAbandonar: $("dlg-abandonar"),
  };

  const audio = new window.SudokuAudio(config.audio, { urlGuardar: config.urls.audio, csrf });

  let estado = null;              // último estado público enviado por el servidor
  let iniciado = false;           // el jugador pulsó Comenzar
  let seleccion = null;           // {f, c}
  let modoNotas = false;
  let notas = cargarNotas();      // {"f-c": [números]} solo en este navegador
  const historialNotas = [];
  const pendientes = new Map();   // casillas con una jugada en camino
  const erroresVisibles = new Map();
  let reveladas = new Set();
  let finLocal = 0;               // performance.now() en que el reloj llega a 0
  let alertaDada = false;
  let ultimoTic = null;
  let esperandoCierre = false;
  let finMostrado = false;
  let version = 0;                // sube con cada respuesta de jugada aplicada
  const cola = [];
  let enviando = false;
  const celdas = [];

  const clave = (f, c) => f + "-" + c;
  const dormir = (ms) => new Promise((ok) => setTimeout(ok, ms));
  const formatear = (s) => Math.floor(s / 60) + ":" + String(s % 60).padStart(2, "0");

  // --- Construcción de la interfaz -----------------------------------------

  function construir() {
    ui.tablero.style.setProperty("--n", N);
    ui.tablero.style.setProperty("--notas-cols", COLS_BLOQUE);
    ui.tablero.style.setProperty("--notas-filas", FILAS_BLOQUE);
    for (let f = 0; f < N; f++) {
      celdas.push([]);
      for (let c = 0; c < N; c++) {
        const celda = document.createElement("div");
        celda.className = "celda";
        celda.setAttribute("role", "gridcell");
        celda.dataset.f = f;
        celda.dataset.c = c;
        if ((c + 1) % COLS_BLOQUE === 0 && c + 1 < N) celda.classList.add("borde-bloque-derecho");
        if (c === N - 1) celda.classList.add("sin-borde-derecho");
        if ((f + 1) % FILAS_BLOQUE === 0 && f + 1 < N) celda.classList.add("borde-bloque-inferior");
        if (f === N - 1) celda.classList.add("sin-borde-inferior");
        celda.innerHTML = '<span class="valor"></span><div class="notas"></div>';
        ui.tablero.appendChild(celda);
        celdas[f].push(celda);
      }
    }
    ui.teclado.style.setProperty("--n", N);
    for (let v = 1; v <= N; v++) {
      const tecla = document.createElement("button");
      tecla.type = "button";
      tecla.className = "tecla";
      tecla.dataset.valor = v;
      tecla.setAttribute("aria-label", "Número " + v);
      tecla.innerHTML = v + '<span class="restantes"></span>';
      ui.teclado.appendChild(tecla);
    }
    for (let i = 0; i < nivel.errores_permitidos; i++) {
      ui.puntosError.appendChild(document.createElement("i"));
    }
  }

  // --- Dibujo ----------------------------------------------------------------

  function render() {
    if (!estado) return;
    const conteo = new Array(N + 1).fill(0);
    let vacias = 0;
    for (let f = 0; f < N; f++) {
      for (let c = 0; c < N; c++) {
        const celda = celdas[f][c];
        const k = clave(f, c);
        const v = estado.tablero[f][c];
        const inicial = estado.iniciales[f][c] === 1;
        let texto = v ? String(v) : "";
        const deSolucion = !v && estado.finalizada && Array.isArray(estado.solucion);
        if (deSolucion) texto = String(estado.solucion[f][c]);
        if (!v && pendientes.has(k)) texto = String(pendientes.get(k));
        if (!v && erroresVisibles.has(k)) texto = String(erroresVisibles.get(k));

        celda.classList.toggle("inicial", inicial);
        celda.classList.toggle("resuelta", !inicial && v > 0);
        celda.classList.toggle("revelada", reveladas.has(k));
        celda.classList.toggle("solucion", deSolucion);
        celda.classList.toggle("pendiente", !v && pendientes.has(k));
        celda.querySelector(".valor").textContent = texto;

        const cajaNotas = celda.querySelector(".notas");
        const lista = !texto && notas[k] ? notas[k] : [];
        let html = "";
        for (let n = 1; n <= N; n++) html += "<span>" + (lista.includes(n) ? n : "") + "</span>";
        cajaNotas.innerHTML = lista.length ? html : "";

        celda.setAttribute("aria-label",
          "Fila " + (f + 1) + ", columna " + (c + 1) + ": " + (texto || "vacía") + (inicial ? ", inicial" : ""));
        if (v) conteo[v]++; else vacias++;
      }
    }
    resaltar();

    ui.teclado.querySelectorAll(".tecla").forEach((tecla) => {
      const v = Number(tecla.dataset.valor);
      const restantes = N - conteo[v];
      tecla.querySelector(".restantes").textContent = restantes > 0 ? restantes : "";
      tecla.classList.toggle("agotada", restantes === 0);
    });

    ui.errores.textContent = estado.errores;
    ui.puntosError.querySelectorAll("i").forEach((punto, i) => punto.classList.toggle("lleno", i < estado.errores));
    const pistasRestantes = Math.max(0, nivel.pistas_ayuda - estado.pistas_usadas);
    ui.pistas.textContent = pistasRestantes;
    ui.pistasBoton.textContent = pistasRestantes;
    ui.btnPista.disabled = pistasRestantes === 0 || estado.finalizada;
    ui.faltan.textContent = vacias;
    ui.tablero.classList.toggle("bloqueado", estado.finalizada);
    [ui.btnNotas, ui.btnBorrar, ui.btnDeshacer, ui.btnAbandonar].forEach((b) => { b.disabled = estado.finalizada; });
  }

  function mismaZona(f, c, f2, c2) {
    return f === f2 || c === c2 ||
      (Math.floor(f / FILAS_BLOQUE) === Math.floor(f2 / FILAS_BLOQUE) &&
       Math.floor(c / COLS_BLOQUE) === Math.floor(c2 / COLS_BLOQUE));
  }

  function resaltar() {
    const valorSel = seleccion && estado ? estado.tablero[seleccion.f][seleccion.c] : 0;
    for (let f = 0; f < N; f++) {
      for (let c = 0; c < N; c++) {
        const celda = celdas[f][c];
        const sel = seleccion && seleccion.f === f && seleccion.c === c;
        celda.classList.toggle("seleccionada", !!sel);
        celda.classList.toggle("zona", !!seleccion && !sel && mismaZona(f, c, seleccion.f, seleccion.c));
        celda.classList.toggle("mismo-numero", !sel && valorSel > 0 && estado.tablero[f][c] === valorSel);
        celda.setAttribute("aria-selected", sel ? "true" : "false");
      }
    }
  }

  function animar(elemento, clase, duracion) {
    elemento.classList.remove(clase);
    void elemento.offsetWidth; // reinicia la animación
    elemento.classList.add(clase);
    setTimeout(() => elemento.classList.remove(clase), duracion || 1200);
  }

  function celdasDeZona(zona) {
    const lista = [];
    for (let i = 0; i < N; i++) {
      if (zona.tipo === "fila") lista.push([zona.indice, i]);
      else if (zona.tipo === "columna") lista.push([i, zona.indice]);
    }
    if (zona.tipo === "bloque") {
      const porFila = N / COLS_BLOQUE;
      const f0 = Math.floor(zona.indice / porFila) * FILAS_BLOQUE;
      const c0 = (zona.indice % porFila) * COLS_BLOQUE;
      for (let f = f0; f < f0 + FILAS_BLOQUE; f++) for (let c = c0; c < c0 + COLS_BLOQUE; c++) lista.push([f, c]);
    }
    return lista;
  }

  let temporizadorAviso = null;
  function avisar(texto, esError) {
    ui.aviso.textContent = texto;
    ui.aviso.classList.toggle("aviso-error", !!esError);
    ui.aviso.classList.add("visible");
    clearTimeout(temporizadorAviso);
    temporizadorAviso = setTimeout(() => ui.aviso.classList.remove("visible"), 2600);
  }

  // --- Reloj (el oficial es el del servidor) ---------------------------------

  function sincronizarReloj(segundos) {
    finLocal = performance.now() + segundos * 1000;
  }

  function segundosVisibles() {
    if (!estado) return nivel.limite_segundos;
    if (estado.finalizada) {
      return Math.max(0, nivel.limite_segundos - (estado.duracion_segundos || nivel.limite_segundos));
    }
    return Math.max(0, Math.ceil((finLocal - performance.now()) / 1000));
  }

  function tic() {
    if (!estado) return;
    const mostrado = segundosVisibles();
    ui.tiempo.textContent = formatear(mostrado);
    ui.telonTiempo.textContent = formatear(mostrado);
    const alerta = !estado.finalizada && mostrado <= 30;
    ui.indicadorTiempo.classList.toggle("alerta", alerta);
    if (alerta && iniciado) {
      if (!alertaDada) {
        alertaDada = true;
        audio.efecto("tic");
        avisar("¡Quedan 30 segundos!");
      } else if (mostrado <= 10 && mostrado > 0 && mostrado !== ultimoTic) {
        ultimoTic = mostrado;
        audio.efecto("tic");
      }
    }
    // Al llegar a 0 se espera el margen de gracia del servidor (2 s) y se consulta el estado.
    if (!estado.finalizada && mostrado === 0 && !esperandoCierre) {
      esperandoCierre = true;
      setTimeout(async () => {
        await consultarEstado(true);
        esperandoCierre = false;
      }, 2600);
    }
  }

  // --- Comunicación con el servidor -------------------------------------------

  function mostrarRed(texto) {
    ui.estadoRed.textContent = texto;
  }

  /** Reintenta ante fallos de red o 502/503/504 con el mismo cuerpo (mismo número de jugada). */
  async function peticion(metodo, url, cuerpo) {
    let espera = 500;
    for (;;) {
      try {
        const respuesta = await fetch(url, {
          method: metodo,
          credentials: "same-origin",
          cache: "no-store",
          headers: { "Content-Type": "application/json", "Accept": "application/json", "X-CSRFToken": csrf },
          body: cuerpo ? JSON.stringify(cuerpo) : undefined,
        });
        if ([502, 503, 504].includes(respuesta.status)) throw new Error("Servidor no disponible");
        let datos = {};
        try { datos = await respuesta.json(); } catch (e) { /* respuesta sin JSON */ }
        mostrarRed("");
        return { status: respuesta.status, datos };
      } catch (error) {
        mostrarRed("Sin conexión con el servidor. Reintentando…");
        await dormir(espera);
        espera = Math.min(espera * 2, 5000);
      }
    }
  }

  function aplicarEstado(nuevo) {
    estado = nuevo;
    reveladas = new Set((nuevo.reveladas || []).map(([f, c]) => clave(f, c)));
    sincronizarReloj(nuevo.segundos_restantes);
    render();
    tic();
  }

  async function consultarEstado(forzar) {
    if (enviando && !forzar) return;
    const versionInicial = version;
    const r = await peticion("GET", config.urls.estado);
    if (r.status === 401) return irALogin();
    if (r.status !== 200) return;
    // Si mientras tanto llegó la respuesta de una jugada, ese estado es más reciente.
    if (version !== versionInicial || (enviando && !forzar)) return;
    aplicarEstado(r.datos);
    if (estado.finalizada) finalizar();
  }

  function irALogin() {
    window.location.href = config.urls.login + "?next=" + encodeURIComponent(window.location.pathname);
  }

  function encolar(accion) {
    cola.push(accion);
    procesarCola();
  }

  async function procesarCola() {
    if (enviando) return;
    enviando = true;
    try {
      while (cola.length && estado && !estado.finalizada) {
        const accion = cola.shift();
        const cuerpo = Object.assign({ numero: estado.siguiente_numero }, accion);
        const r = await peticion("POST", config.urls.accion, cuerpo);
        pendientes.delete(clave(accion.f, accion.c));
        manejarRespuesta(r);
      }
    } finally {
      enviando = false;
      cola.length = 0;
      pendientes.clear();
      render();
    }
  }

  function manejarRespuesta(r) {
    const d = r.datos;
    if (r.status === 200) {
      version++;
      aplicarEstado(d.partida);
      const celda = celdas[d.f][d.c];
      if (d.resultado === "correcto") {
        limpiarNotasPorNumero(d.f, d.c, d.valor);
        animar(celda, "nueva", 400);
        audio.efecto("correcto");
      } else if (d.resultado === "pista") {
        limpiarNotasPorNumero(d.f, d.c, d.valor);
        animar(celda, "nueva", 1200);
        audio.efecto("pista");
        avisar("Pista: la casilla vale " + d.valor);
      } else if (d.resultado === "incorrecto") {
        const k = clave(d.f, d.c);
        erroresVisibles.set(k, d.valor);
        render();
        animar(celda, "equivocada", 550);
        setTimeout(() => { erroresVisibles.delete(k); render(); }, 550);
        (d.conflictos || []).forEach(([f, c]) => animar(celdas[f][c], "conflicto", 1250));
        animar(ui.indicadorErrores, "sacudir", 450);
        audio.efecto("error");
        if (!estado.finalizada) {
          avisar("El " + d.valor + " no va ahí · error " + estado.errores + " de " + nivel.errores_permitidos, true);
        }
      }
      if ((d.zonas_completadas || []).length && !estado.finalizada) {
        d.zonas_completadas.forEach((zona) => {
          celdasDeZona(zona).forEach(([f, c], i) => setTimeout(() => animar(celdas[f][c], "destello", 850), i * 35));
        });
        audio.efecto("arpegio", 0.12);
      }
      render();
      if (estado.finalizada) finalizar();
    } else if (r.status === 400) {
      avisar(d.mensaje || "Jugada no válida.", true);
    } else if (r.status === 409) {
      if (d.partida) aplicarEstado(d.partida);
      if (estado.finalizada) finalizar();
      else avisar(d.mensaje || "El tablero se sincronizó con el servidor.");
    } else if (r.status === 401) {
      irALogin();
    } else if (r.status === 404) {
      avisar("La partida no existe.", true);
    } else {
      avisar("Error inesperado del servidor (" + r.status + ").", true);
    }
  }

  // --- Acciones del jugador ----------------------------------------------------

  function bloqueado() {
    return !iniciado || !estado || estado.finalizada;
  }

  function seleccionar(f, c) {
    seleccion = { f: Math.max(0, Math.min(N - 1, f)), c: Math.max(0, Math.min(N - 1, c)) };
    resaltar();
  }

  function ingresar(valor) {
    if (bloqueado()) return;
    if (!seleccion) return avisar("Primero selecciona una casilla.");
    const { f, c } = seleccion;
    const k = clave(f, c);
    if (estado.iniciales[f][c]) return avisar("Las casillas iniciales no se pueden modificar.");
    if (estado.tablero[f][c]) return avisar("Esa casilla ya está resuelta.");
    if (pendientes.has(k)) return;
    if (modoNotas) return alternarNota(f, c, valor);
    pendientes.set(k, valor);
    render();
    encolar({ tipo: "numero", f, c, valor });
  }

  function pedirPista() {
    if (bloqueado()) return;
    if (nivel.pistas_ayuda - estado.pistas_usadas <= 0) return avisar("No quedan pistas en este nivel.");
    if (!seleccion || estado.tablero[seleccion.f][seleccion.c]) {
      return avisar("Selecciona una casilla vacía para revelarla.");
    }
    const { f, c } = seleccion;
    if (pendientes.has(clave(f, c))) return;
    pendientes.set(clave(f, c), "?");
    render();
    encolar({ tipo: "pista", f, c });
  }

  // --- Notas (solo navegador) ---------------------------------------------------

  function cargarNotas() {
    try { return JSON.parse(window.localStorage.getItem(CLAVE_NOTAS)) || {}; } catch (e) { return {}; }
  }

  function guardarNotas() {
    try { window.localStorage.setItem(CLAVE_NOTAS, JSON.stringify(notas)); } catch (e) { /* sin almacenamiento */ }
  }

  function fijarNotas(k, lista) {
    if (lista.length) notas[k] = lista.slice().sort((a, b) => a - b);
    else delete notas[k];
  }

  function alternarNota(f, c, valor) {
    const k = clave(f, c);
    const previas = (notas[k] || []).slice();
    historialNotas.push({ k, previas });
    const conjunto = new Set(previas);
    if (conjunto.has(valor)) conjunto.delete(valor); else conjunto.add(valor);
    fijarNotas(k, Array.from(conjunto));
    guardarNotas();
    audio.efecto("nota");
    render();
  }

  function borrarNotas() {
    if (bloqueado() || !seleccion) return;
    const k = clave(seleccion.f, seleccion.c);
    if (!notas[k]) return;
    historialNotas.push({ k, previas: notas[k].slice() });
    delete notas[k];
    guardarNotas();
    render();
  }

  function deshacerNota() {
    if (bloqueado()) return;
    const ultimo = historialNotas.pop();
    if (!ultimo) return avisar("No hay notas para deshacer.");
    fijarNotas(ultimo.k, ultimo.previas);
    guardarNotas();
    render();
  }

  /** Al fijar un número se quitan sus notas y ese candidato de su fila, columna y bloque. */
  function limpiarNotasPorNumero(f, c, valor) {
    delete notas[clave(f, c)];
    for (let i = 0; i < N; i++) {
      for (let j = 0; j < N; j++) {
        const k = clave(i, j);
        if (notas[k] && mismaZona(f, c, i, j)) fijarNotas(k, notas[k].filter((n) => n !== valor));
      }
    }
    guardarNotas();
  }

  function cambiarModoNotas(activo) {
    modoNotas = activo;
    ui.btnNotas.setAttribute("aria-pressed", String(activo));
    ui.teclado.classList.toggle("modo-notas", activo);
  }

  // --- Fin de la partida ---------------------------------------------------------

  const TEXTOS_FIN = {
    GANADA: ["¡Resuelto!", "Victoria"],
    PERDIDA: ["Perdida", "Demasiados errores"],
    TIEMPO_AGOTADO: ["Tiempo", "agotado"],
    ABANDONADA: ["Abandonada", "Sin puntaje"],
  };

  function finalizar() {
    if (finMostrado) return;
    finMostrado = true;
    cola.length = 0;
    pendientes.clear();
    ui.telonInicio.hidden = true;
    ui.panelAudio.hidden = true;
    render();
    audio.detenerMusica();
    const gano = estado.estado === "GANADA";
    audio.efecto(gano ? "victoria" : "derrota", 0.2);
    if (gano) {
      for (let f = 0; f < N; f++) {
        for (let c = 0; c < N; c++) setTimeout(() => animar(celdas[f][c], "destello", 850), (f + c) * 45);
      }
    }
    const [titulo, subtitulo] = TEXTOS_FIN[estado.estado] || ["Fin", ""];
    const sello = $("sello");
    sello.className = "sello" + (gano ? " sello-ganada" : "");
    sello.innerHTML = titulo + "<small>" + subtitulo + "</small>";
    $("fin-puntaje").textContent = estado.puntaje;
    $("fin-duracion").textContent = formatear(estado.duracion_segundos || 0);
    $("fin-errores").textContent = estado.errores;
    $("fin-pistas").textContent = estado.pistas_usadas;
    $("fin-resultado").href = estado.url_resultado;
    try { window.localStorage.removeItem(CLAVE_NOTAS); } catch (e) { /* sin almacenamiento */ }
    setTimeout(() => { ui.telonFin.hidden = false; $("fin-resultado").focus(); }, gano ? 1100 : 700);
  }

  async function abandonar() {
    ui.dlgAbandonar.close();
    const r = await peticion("POST", config.urls.abandonar);
    if (r.status === 401) return irALogin();
    if (r.datos && r.datos.partida) {
      aplicarEstado(r.datos.partida);
      if (estado.finalizada) finalizar();
    }
  }

  // --- Eventos ---------------------------------------------------------------------

  function conectarEventos() {
    ui.tablero.addEventListener("pointerdown", (evento) => {
      const celda = evento.target.closest(".celda");
      if (!celda) return;
      seleccionar(Number(celda.dataset.f), Number(celda.dataset.c));
    });

    ui.teclado.addEventListener("click", (evento) => {
      const tecla = evento.target.closest(".tecla");
      if (tecla) ingresar(Number(tecla.dataset.valor));
    });

    ui.btnNotas.addEventListener("click", () => cambiarModoNotas(!modoNotas));
    ui.btnBorrar.addEventListener("click", borrarNotas);
    ui.btnDeshacer.addEventListener("click", deshacerNota);
    ui.btnPista.addEventListener("click", pedirPista);
    ui.btnAbandonar.addEventListener("click", () => {
      if (!bloqueado()) ui.dlgAbandonar.showModal();
    });
    $("dlg-cancelar").addEventListener("click", () => ui.dlgAbandonar.close());
    $("dlg-confirmar").addEventListener("click", abandonar);
    $("btn-ver-tablero").addEventListener("click", () => { ui.telonFin.hidden = true; });

    ui.btnAudio.addEventListener("click", () => {
      const abrir = ui.panelAudio.hidden;
      ui.panelAudio.hidden = !abrir;
      ui.btnAudio.setAttribute("aria-expanded", String(abrir));
    });
    const silenciado = $("silenciado");
    const musica = $("volumen-musica");
    const efectos = $("volumen-efectos");
    silenciado.addEventListener("change", () => {
      audio.cambiar({ silenciado: silenciado.checked });
      $("icono-onda").style.opacity = silenciado.checked ? 0.15 : 1;
    });
    musica.addEventListener("input", () => {
      $("salida-musica").textContent = musica.value;
      audio.cambiar({ volumen_musica: Number(musica.value) });
    });
    efectos.addEventListener("input", () => {
      $("salida-efectos").textContent = efectos.value;
      audio.cambiar({ volumen_efectos: Number(efectos.value) });
    });
    efectos.addEventListener("change", () => audio.efecto("correcto"));
    $("icono-onda").style.opacity = silenciado.checked ? 0.15 : 1;

    ui.btnComenzar.addEventListener("click", async () => {
      iniciado = true;
      ui.telonInicio.hidden = true;
      if (!seleccion) seleccionar(primeraVacia()[0], primeraVacia()[1]);
      ui.tablero.focus({ preventScroll: true });
      await audio.desbloquear();
      audio.iniciarMusica();
    });

    document.addEventListener("keydown", (evento) => {
      if (evento.target.closest("input, textarea, select, dialog")) return;
      if (evento.key === "Escape") {
        ui.panelAudio.hidden = true;
        return;
      }
      if (bloqueado()) return;
      const mover = { ArrowUp: [-1, 0], ArrowDown: [1, 0], ArrowLeft: [0, -1], ArrowRight: [0, 1] }[evento.key];
      if (mover) {
        evento.preventDefault();
        const actual = seleccion || { f: 0, c: 0 };
        seleccionar(actual.f + mover[0], actual.c + mover[1]);
        return;
      }
      if ((evento.ctrlKey || evento.metaKey) && evento.key.toLowerCase() === "z") {
        evento.preventDefault();
        deshacerNota();
        return;
      }
      if (evento.ctrlKey || evento.metaKey || evento.altKey) return;
      if (/^[1-9]$/.test(evento.key) && Number(evento.key) <= N) {
        evento.preventDefault();
        ingresar(Number(evento.key));
      } else if (evento.key === "n" || evento.key === "N") {
        cambiarModoNotas(!modoNotas);
      } else if (evento.key === "Backspace" || evento.key === "Delete") {
        evento.preventDefault();
        borrarNotas();
      }
    });

    // Resincroniza al volver a la pestaña, al recuperar la red y cada 15 s.
    document.addEventListener("visibilitychange", () => {
      if (document.visibilityState === "visible") consultarEstado();
    });
    window.addEventListener("online", () => consultarEstado());
    setInterval(() => { if (estado && !estado.finalizada) consultarEstado(); }, 15000);
    setInterval(tic, 250);
  }

  function primeraVacia() {
    for (let f = 0; f < N; f++) for (let c = 0; c < N; c++) if (!estado.tablero[f][c]) return [f, c];
    return [0, 0];
  }

  // --- Arranque ----------------------------------------------------------------------

  construir();
  conectarEventos();
  consultarEstado(true);
})();
