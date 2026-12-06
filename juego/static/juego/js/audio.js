/* Audio de la partida con Web Audio API.
 *
 * Los navegadores bloquean la reproducción automática: el contexto de audio se crea
 * y se reanuda solo dentro de una interacción del usuario (botón Comenzar).
 * Música y efectos tienen volúmenes separados; las preferencias se guardan en el perfil.
 */
(function () {
  "use strict";

  class SudokuAudio {
    constructor(config, opciones) {
      this.urlsEfectos = config.efectos;
      this.urlMusica = config.musica;
      this.pref = Object.assign(
        { volumen_musica: 50, volumen_efectos: 80, silenciado: false },
        config.preferencias
      );
      this.urlGuardar = opciones.urlGuardar;
      this.csrf = opciones.csrf;
      this.ctx = null;
      this.buffers = {};
      this.fuenteMusica = null;
      this.quiereMusica = false;
      this.cargas = Promise.resolve();
      this.temporizadorGuardar = null;
    }

    /** Debe llamarse dentro de un evento de usuario (clic, tecla, toque). */
    async desbloquear() {
      const Contexto = window.AudioContext || window.webkitAudioContext;
      if (!Contexto) return;
      if (!this.ctx) {
        this.ctx = new Contexto();
        this.maestro = this.ctx.createGain();
        this.gananciaMusica = this.ctx.createGain();
        this.gananciaEfectos = this.ctx.createGain();
        this.gananciaMusica.connect(this.maestro);
        this.gananciaEfectos.connect(this.maestro);
        this.maestro.connect(this.ctx.destination);
        this.gananciaMusica.gain.value = 0;
        this.aplicarVolumenes(false);
        this.cargas = this.cargarTodo();
      }
      if (this.ctx.state === "suspended") {
        try { await this.ctx.resume(); } catch (e) { /* se reintentará con la siguiente interacción */ }
      }
    }

    async cargar(nombre, url) {
      try {
        const respuesta = await fetch(url);
        if (!respuesta.ok) return; // archivo aún no agregado: el juego sigue en silencio
        const datos = await respuesta.arrayBuffer();
        // Callbacks para Safari antiguo; el catch evita el rechazo duplicado de la promesa moderna.
        this.buffers[nombre] = await new Promise((ok, falla) => {
          const promesa = this.ctx.decodeAudioData(datos, ok, falla);
          if (promesa && promesa.catch) promesa.catch(falla);
        });
      } catch (error) {
        console.warn("No se pudo cargar el audio", nombre, error);
      }
    }

    cargarTodo() {
      const tareas = Object.entries(this.urlsEfectos).map(([nombre, url]) => this.cargar(nombre, url));
      tareas.push(this.cargar("musica", this.urlMusica));
      return Promise.all(tareas);
    }

    efecto(nombre, retraso = 0) {
      if (!this.ctx || this.pref.silenciado) return;
      const buffer = this.buffers[nombre];
      if (!buffer) return;
      const fuente = this.ctx.createBufferSource();
      fuente.buffer = buffer;
      fuente.connect(this.gananciaEfectos);
      fuente.start(this.ctx.currentTime + retraso);
    }

    async iniciarMusica() {
      if (!this.ctx) return;
      this.quiereMusica = true;
      await this.cargas;
      if (!this.quiereMusica || this.fuenteMusica || !this.buffers.musica) return;
      const fuente = this.ctx.createBufferSource();
      fuente.buffer = this.buffers.musica;
      fuente.loop = true;
      fuente.connect(this.gananciaMusica);
      fuente.start();
      this.fuenteMusica = fuente;
      this.aplicarVolumenes(true);
    }

    detenerMusica() {
      this.quiereMusica = false;
      if (!this.ctx || !this.fuenteMusica) return;
      const t = this.ctx.currentTime;
      const ganancia = this.gananciaMusica.gain;
      ganancia.cancelScheduledValues(t);
      ganancia.setValueAtTime(ganancia.value, t);
      ganancia.linearRampToValueAtTime(0, t + 0.8);
      this.fuenteMusica.stop(t + 0.85);
      this.fuenteMusica = null;
    }

    aplicarVolumenes(suave = true) {
      if (!this.ctx) return;
      const t = this.ctx.currentTime;
      const constante = suave ? 0.25 : 0.01;
      const musica = this.fuenteMusica ? (this.pref.volumen_musica / 100) * 0.7 : 0;
      this.maestro.gain.setTargetAtTime(this.pref.silenciado ? 0 : 1, t, 0.03);
      this.gananciaMusica.gain.setTargetAtTime(musica, t, constante);
      this.gananciaEfectos.gain.setTargetAtTime(this.pref.volumen_efectos / 100, t, 0.03);
    }

    /** Cambia preferencias y las guarda en el perfil (con espera para no saturar). */
    cambiar(cambios) {
      Object.assign(this.pref, cambios);
      this.aplicarVolumenes(true);
      clearTimeout(this.temporizadorGuardar);
      this.temporizadorGuardar = setTimeout(() => this.guardar(), 500);
    }

    guardar() {
      fetch(this.urlGuardar, {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json", "X-CSRFToken": this.csrf },
        body: JSON.stringify(this.pref),
      }).catch(() => { /* la preferencia se reintentará en el siguiente cambio */ });
    }
  }

  window.SudokuAudio = SudokuAudio;
})();
