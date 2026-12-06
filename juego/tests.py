"""Pruebas del juego (casos S1–S6 de la ficha y pruebas comunes C03–C11).

Se ejecutan dentro del contenedor con:  docker compose exec web python manage.py test
"""
import json
import random
from datetime import timedelta
from io import StringIO

from django.contrib.auth.models import User
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from . import servicios, sudoku
from .models import EstadoPartida, Movimiento, Partida, PlantillaSudoku
from .niveles import GRACIA_SEGUNDOS, NIVELES


def crear_plantilla(clave, semilla=1):
    nivel = NIVELES[clave]
    inicial, solucion, _ = sudoku.generar_sudoku(nivel.tamano, nivel.casillas_iniciales, random.Random(semilla))
    cadena = sudoku.serializar(inicial)
    return PlantillaSudoku.objects.create(
        tamano=nivel.tamano,
        dificultad=clave,
        casillas_iniciales=nivel.casillas_iniciales,
        tablero_inicial=cadena,
        solucion=sudoku.serializar(solucion),
        huella=sudoku.huella(nivel.tamano, cadena),
    )


class AlgoritmosSudokuTests(TestCase):
    def test_s1_plantillas_generadas_tienen_solucion_unica_y_sin_repeticiones(self):
        for clave, nivel in NIVELES.items():
            rng = random.Random(42)
            for _ in range(3):
                inicial, solucion, _ = sudoku.generar_sudoku(nivel.tamano, nivel.casillas_iniciales, rng)
                with self.subTest(nivel=clave):
                    self.assertTrue(sudoku.es_solucion_valida(solucion))
                    self.assertEqual(sudoku.contar_soluciones(inicial, limite=3), 1)
                    self.assertEqual(sum(1 for fila in inicial for v in fila if v), nivel.casillas_iniciales)
                    self.assertEqual(sudoku.resolver(inicial), solucion)

    def test_contador_se_detiene_al_encontrar_dos_soluciones(self):
        vacio = [[0] * 9 for _ in range(9)]
        self.assertEqual(sudoku.contar_soluciones(vacio, limite=2), 2)
        repetido = [[0] * 6 for _ in range(6)]
        repetido[0][0] = repetido[0][5] = 4
        self.assertEqual(sudoku.contar_soluciones(repetido), 0)

    def test_permutar_digitos_conserva_validez_y_unicidad(self):
        inicial, solucion, _ = sudoku.generar_sudoku(9, 30, random.Random(5))
        permutacion = sudoku.permutacion_digitos(123, 9)
        nueva_solucion = sudoku.deserializar(
            sudoku.aplicar_permutacion(sudoku.serializar(solucion), permutacion), 9)
        nuevo_inicial = sudoku.deserializar(
            sudoku.aplicar_permutacion(sudoku.serializar(inicial), permutacion), 9)
        self.assertTrue(sudoku.es_solucion_valida(nueva_solucion))
        self.assertEqual(sudoku.contar_soluciones(nuevo_inicial), 1)
        self.assertEqual(sudoku.permutacion_digitos(123, 9), permutacion)  # determinista

    def test_conflictos_y_zonas_completas(self):
        tablero = [[0] * 6 for _ in range(6)]
        tablero[0][4] = 3   # misma fila
        tablero[4][1] = 3   # misma columna
        tablero[1][2] = 3   # mismo bloque (2 × 3)
        self.assertEqual(sudoku.conflictos(tablero, 0, 1, 3), [[0, 4], [1, 2], [4, 1]])
        tablero[2] = [1, 2, 3, 4, 5, 6]
        self.assertIn({"tipo": "fila", "indice": 2}, sudoku.zonas_completas(tablero, 2, 0))


class ComandosTests(TestCase):
    def test_generar_y_verificar_sudokus(self):
        salida = StringIO()
        call_command("generar_sudokus", cantidad=2, semilla=3, stdout=salida)
        self.assertEqual(PlantillaSudoku.objects.count(), 6)
        for clave in NIVELES:
            self.assertEqual(PlantillaSudoku.objects.filter(dificultad=clave).count(), 2)
        self.assertIn("CPU", salida.getvalue())
        verificacion = StringIO()
        call_command("verificar_sudokus", stdout=verificacion)
        self.assertIn("6 plantillas verificadas", verificacion.getvalue())

    def test_huella_impide_plantillas_duplicadas(self):
        plantilla = crear_plantilla("facil")
        with self.assertRaises(IntegrityError), transaction.atomic():
            PlantillaSudoku.objects.create(
                tamano=6, dificultad="facil", casillas_iniciales=18,
                tablero_inicial=plantilla.tablero_inicial, solucion=plantilla.solucion,
                huella=plantilla.huella,
            )


class PuntajeTests(TestCase):
    def test_ejemplo_de_la_ficha(self):
        puntaje, detalle = servicios.calcular_puntaje(NIVELES["normal"], 312, 2, 0)
        self.assertEqual(puntaje, 1968)  # (1200 + 312 − 200) × 1.5
        self.assertEqual(detalle["subtotal"], 1312)

    def test_pistas_multiplicador_y_minimo(self):
        self.assertEqual(servicios.calcular_puntaje(NIVELES["facil"], 100, 1, 2)[0], 1000)
        self.assertEqual(servicios.calcular_puntaje(NIVELES["dificil"], 0, 15, 0)[0], 200)  # mínimo 100 × 2.0

    def test_redondeo_al_entero_mas_cercano(self):
        self.assertEqual(servicios.redondear(2.5), 3)
        self.assertEqual(servicios.redondear(2.4), 2)
        self.assertEqual(servicios.calcular_puntaje(NIVELES["normal"], 0.6, 0, 0)[0], 1802)  # 1201 × 1.5 = 1801.5


@override_settings(SECURE_SSL_REDIRECT=False)
class PartidaTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        for clave in NIVELES:
            crear_plantilla(clave)
        cls.ana = User.objects.create_user("ana", "ana@ejemplo.com", "ClaveSegura.2026")
        cls.beto = User.objects.create_user("beto", "beto@ejemplo.com", "ClaveSegura.2026")

    def setUp(self):
        self.client.force_login(self.ana)

    # --- utilidades -------------------------------------------------------------

    def nueva(self, clave="facil", usuario=None):
        return servicios.crear_partida(usuario or self.ana, clave)

    def solucion(self, partida):
        return sudoku.deserializar(servicios.solucion_de(partida), NIVELES[partida.dificultad].tamano)

    def vacias(self, partida):
        partida.refresh_from_db()
        tamano = NIVELES[partida.dificultad].tamano
        actual = partida.estado_juego["tablero_actual"]
        return [(f, c) for f in range(tamano) for c in range(tamano) if actual[f * tamano + c] == "0"]

    def jugar(self, partida, numero, tipo="numero", f=0, c=0, valor=None):
        datos = {"numero": numero, "tipo": tipo, "f": f, "c": c}
        if valor is not None:
            datos["valor"] = valor
        return self.client.post(reverse("juego:api_accion", args=[partida.pk]),
                                data=json.dumps(datos), content_type="application/json")

    def incorrecto(self, partida, f, c):
        correcto = self.solucion(partida)[f][c]
        return 1 if correcto != 1 else 2

    def retroceder_reloj(self, partida, segundos):
        Partida.objects.filter(pk=partida.pk).update(inicio_servidor=timezone.now() - timedelta(seconds=segundos))
        partida.refresh_from_db()

    # --- reglas ---------------------------------------------------------------

    def test_numero_correcto_queda_fijo(self):
        partida = self.nueva()
        f, c = self.vacias(partida)[0]
        r = self.jugar(partida, 1, f=f, c=c, valor=self.solucion(partida)[f][c])
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["resultado"], "correcto")
        self.assertEqual(r.json()["partida"]["tablero"][f][c], self.solucion(partida)[f][c])
        self.assertNotIn("solucion", r.json()["partida"])  # la solución no sale mientras se juega

    def test_s3_numero_incorrecto_se_rechaza_y_suma_error(self):
        partida = self.nueva()
        f, c = self.vacias(partida)[0]
        r = self.jugar(partida, 1, f=f, c=c, valor=self.incorrecto(partida, f, c))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["resultado"], "incorrecto")
        partida.refresh_from_db()
        self.assertEqual(partida.errores, 1)
        self.assertEqual(r.json()["partida"]["tablero"][f][c], 0)
        self.assertFalse(Movimiento.objects.get(partida=partida).aceptado)

    def test_s2_modificar_casilla_inicial_se_rechaza(self):
        partida = self.nueva()
        inicial = partida.estado_juego["tablero_inicial"]
        i = next(i for i, ch in enumerate(inicial) if ch != "0")
        r = self.jugar(partida, 1, f=i // 6, c=i % 6, valor=int(inicial[i]))
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.json()["error"], "casilla_inicial")
        self.assertFalse(Movimiento.objects.filter(partida=partida).exists())

    def test_s4_numero_fuera_de_rango_responde_400(self):
        partida = self.nueva("facil")
        f, c = self.vacias(partida)[0]
        r = self.jugar(partida, 1, f=f, c=c, valor=7)  # 7 en un tablero 6 × 6
        self.assertEqual(r.status_code, 400)
        self.assertEqual(self.jugar(partida, 1, f=6, c=0, valor=1).status_code, 400)
        partida.refresh_from_db()
        self.assertEqual(partida.errores, 0)

    def test_s5_superar_los_errores_permitidos_pierde(self):
        partida = self.nueva("facil")  # 5 errores permitidos: se pierde al cometer el 6.º
        f, c = self.vacias(partida)[0]
        malo = self.incorrecto(partida, f, c)
        for numero in range(1, 6):
            self.jugar(partida, numero, f=f, c=c, valor=malo)
        partida.refresh_from_db()
        self.assertEqual(partida.estado, EstadoPartida.EN_CURSO)
        r = self.jugar(partida, 6, f=f, c=c, valor=malo)
        partida.refresh_from_db()
        self.assertEqual(partida.estado, EstadoPartida.PERDIDA)
        self.assertEqual(partida.puntaje, 0)
        self.assertIn("solucion", r.json()["partida"])

    def test_conflictos_solo_se_resaltan_si_el_nivel_lo_permite(self):
        for clave, esperado in (("facil", True), ("dificil", False)):
            Partida.objects.filter(usuario=self.ana).delete()
            partida = self.nueva(clave)
            tamano = NIVELES[clave].tamano
            actual = sudoku.deserializar(partida.estado_juego["tablero_inicial"], tamano)
            # Un valor que ya está en la fila de la casilla vacía produce conflicto.
            f, c = next((f, c) for f, c in self.vacias(partida) if any(actual[f]))
            repetido = next(v for v in actual[f] if v)
            r = self.jugar(partida, 1, f=f, c=c, valor=repetido)
            with self.subTest(nivel=clave):
                self.assertEqual(bool(r.json()["conflictos"]), esperado)

    def test_c04_c08_victoria_con_puntaje_calculado_en_el_servidor(self):
        partida = self.nueva("facil")
        self.retroceder_reloj(partida, 100)
        solucion = self.solucion(partida)
        vacias = self.vacias(partida)
        f, c = vacias[0]
        self.jugar(partida, 1, f=f, c=c, valor=self.incorrecto(partida, f, c))
        r = self.jugar(partida, 2, tipo="pista", f=f, c=c)
        self.assertEqual(r.json()["valor"], solucion[f][c])
        for numero, (f, c) in enumerate(vacias[1:], start=3):
            r = self.jugar(partida, numero, f=f, c=c, valor=solucion[f][c])
        partida.refresh_from_db()
        self.assertEqual(partida.estado, EstadoPartida.GANADA)
        restantes = 360 - partida.duracion_segundos
        self.assertIn(restantes, (259, 260))
        # (1200 + restantes − 100·1 error − 100·1 pista) × 1.0
        self.assertEqual(partida.puntaje, 1200 + restantes - 100 - 100)
        self.assertEqual(r.json()["partida"]["puntaje"], partida.puntaje)

    def test_pistas_limitadas_por_nivel(self):
        partida = self.nueva("facil")  # 2 pistas
        vacias = self.vacias(partida)
        for numero, (f, c) in enumerate(vacias[:2], start=1):
            self.assertEqual(self.jugar(partida, numero, tipo="pista", f=f, c=c).status_code, 200)
        r = self.jugar(partida, 3, tipo="pista", f=vacias[2][0], c=vacias[2][1])
        self.assertEqual((r.status_code, r.json()["error"]), (400, "sin_pistas"))
        Partida.objects.filter(usuario=self.ana).delete()
        dificil = self.nueva("dificil")  # sin pistas
        f, c = self.vacias(dificil)[0]
        self.assertEqual(self.jugar(dificil, 1, tipo="pista", f=f, c=c).status_code, 400)

    # --- tiempo ---------------------------------------------------------------

    def test_c07_tiempo_agotado(self):
        partida = self.nueva("facil")
        self.retroceder_reloj(partida, 360 + GRACIA_SEGUNDOS + 1)
        datos = self.client.get(reverse("juego:api_estado", args=[partida.pk])).json()
        self.assertEqual(datos["estado"], EstadoPartida.TIEMPO_AGOTADO)
        self.assertEqual(datos["segundos_restantes"], 0)
        self.assertIn("solucion", datos)
        partida.refresh_from_db()
        self.assertEqual((partida.puntaje, partida.duracion_segundos), (0, 360))

    def test_jugada_en_el_margen_de_gracia_se_acepta_y_cierra_por_tiempo(self):
        partida = self.nueva("facil")
        self.retroceder_reloj(partida, 361)  # 1 s tarde, dentro de los 2 s de gracia
        f, c = self.vacias(partida)[0]
        r = self.jugar(partida, 1, f=f, c=c, valor=self.solucion(partida)[f][c])
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["resultado"], "correcto")
        self.assertEqual(r.json()["partida"]["estado"], EstadoPartida.TIEMPO_AGOTADO)

    def test_c09_recargar_no_reinicia_el_tiempo_ni_crea_otra_partida(self):
        partida = self.nueva("normal")
        self.retroceder_reloj(partida, 50)
        for _ in range(2):
            self.assertEqual(self.client.get(partida.get_absolute_url()).status_code, 200)
        datos = self.client.get(reverse("juego:api_estado", args=[partida.pk])).json()
        self.assertAlmostEqual(datos["segundos_restantes"], 850, delta=1.5)
        self.assertEqual(Partida.objects.filter(usuario=self.ana).count(), 1)

    def test_cierre_perezoso_al_consultar_el_historial(self):
        partida = self.nueva("facil")
        self.retroceder_reloj(partida, 400)
        self.client.get(reverse("juego:historial"))
        partida.refresh_from_db()
        self.assertEqual(partida.estado, EstadoPartida.TIEMPO_AGOTADO)
        self.assertEqual(partida.fin_servidor, partida.inicio_servidor + timedelta(seconds=360))

    # --- finalización, duplicados y secuencia ------------------------------------

    def test_c06_tras_el_final_no_se_acepta_ninguna_accion(self):
        partida = self.nueva()
        r = self.client.post(reverse("juego:api_abandonar", args=[partida.pk]))
        self.assertEqual(r.json()["partida"]["estado"], EstadoPartida.ABANDONADA)
        f, c = self.vacias(partida)[0]
        r = self.jugar(partida, 1, f=f, c=c, valor=self.solucion(partida)[f][c])
        self.assertEqual(r.status_code, 409)
        self.assertEqual(r.json()["error"], "partida_finalizada")

    def test_c10_jugada_duplicada_no_se_aplica_dos_veces(self):
        partida = self.nueva()
        f, c = self.vacias(partida)[0]
        malo = self.incorrecto(partida, f, c)
        primera = self.jugar(partida, 1, f=f, c=c, valor=malo).json()
        segunda = self.jugar(partida, 1, f=f, c=c, valor=malo).json()
        self.assertTrue(segunda["duplicada"])
        self.assertEqual(segunda["partida"], primera["partida"])
        partida.refresh_from_db()
        self.assertEqual((partida.errores, partida.movimientos), (1, 1))
        self.assertEqual(Movimiento.objects.filter(partida=partida).count(), 1)

    def test_numero_de_secuencia_usado_con_otra_jugada_o_fuera_de_orden(self):
        partida = self.nueva()
        (f, c), (f2, c2) = self.vacias(partida)[:2]
        self.jugar(partida, 1, f=f, c=c, valor=self.solucion(partida)[f][c])
        r = self.jugar(partida, 1, f=f2, c=c2, valor=1)
        self.assertEqual((r.status_code, r.json()["error"]), (409, "secuencia_usada"))
        r = self.jugar(partida, 5, f=f2, c=c2, valor=1)
        self.assertEqual((r.status_code, r.json()["error"]), (409, "secuencia_fuera_de_orden"))
        self.assertEqual(r.json()["partida"]["siguiente_numero"], 2)

    def test_c10_cierre_idempotente(self):
        partida = self.nueva()
        url = reverse("juego:api_abandonar", args=[partida.pk])
        self.assertEqual(self.client.post(url).status_code, 200)
        self.assertEqual(self.client.post(url).status_code, 409)
        partida.refresh_from_db()
        self.assertEqual((partida.estado, partida.puntaje), (EstadoPartida.ABANDONADA, 0))
        self.assertFalse(servicios._finalizar(partida, EstadoPartida.GANADA, timezone.now()))

    def test_una_sola_partida_en_curso_por_usuario(self):
        anterior = self.nueva()
        url = reverse("juego:nueva_partida")
        self.client.post(url, {"dificultad": "normal"})  # sin confirmar: no crea nada
        self.assertEqual(Partida.objects.filter(usuario=self.ana).count(), 1)
        self.client.post(url, {"dificultad": "normal", "confirmar": "1"})
        anterior.refresh_from_db()
        self.assertEqual(anterior.estado, EstadoPartida.ABANDONADA)
        self.assertEqual(Partida.objects.filter(usuario=self.ana, estado=EstadoPartida.EN_CURSO).count(), 1)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Partida.objects.create(usuario=self.ana, dificultad="facil", limite_segundos=360, semilla=1)

    # --- privacidad, listados y salud ---------------------------------------------

    def test_c03_partida_ajena_responde_404(self):
        partida = self.nueva(usuario=self.beto)
        rutas = [
            ("get", reverse("juego:partida", args=[partida.pk])),
            ("get", reverse("juego:resultado", args=[partida.pk])),
            ("get", reverse("juego:api_estado", args=[partida.pk])),
            ("post", reverse("juego:api_abandonar", args=[partida.pk])),
        ]
        for metodo, url in rutas:
            with self.subTest(url=url):
                self.assertEqual(getattr(self.client, metodo)(url).status_code, 404)
        self.assertEqual(self.jugar(partida, 1, f=0, c=0, valor=1).status_code, 404)

    def test_api_sin_sesion_responde_401_y_paginas_redirigen(self):
        partida = self.nueva()
        self.client.logout()
        self.assertEqual(self.client.get(reverse("juego:api_estado", args=[partida.pk])).status_code, 401)
        r = self.client.get(reverse("juego:jugar"))
        self.assertRedirects(r, reverse("cuentas:login") + "?next=" + reverse("juego:jugar"))

    def test_c11_clasificacion_un_registro_por_usuario_con_desempate(self):
        fin = timezone.now()

        def ganada(usuario, puntaje, duracion, minutos_atras):
            return Partida.objects.create(
                usuario=usuario, dificultad="normal", estado=EstadoPartida.GANADA, puntaje=puntaje,
                duracion_segundos=duracion, limite_segundos=900, semilla=1,
                fin_servidor=fin - timedelta(minutes=minutos_atras),
            )

        ganada(self.ana, 1500, 400, 30)
        ganada(self.ana, 1200, 300, 20)
        ganada(self.beto, 1500, 350, 10)  # mismo puntaje que Ana pero más rápido
        carla = User.objects.create_user("carla", "carla@ejemplo.com", "ClaveSegura.2026")
        ganada(carla, 1800, 500, 5)
        Partida.objects.create(usuario=carla, dificultad="facil", estado=EstadoPartida.GANADA,
                               puntaje=9999, duracion_segundos=10, limite_segundos=360, semilla=1)
        r = self.client.get(reverse("juego:clasificacion") + "?nivel=normal")
        registros = list(r.context["registros"])
        self.assertEqual([(p.usuario.username, p.puntaje) for p in registros],
                         [("carla", 1800), ("beto", 1500), ("ana", 1500)])

    def test_estadisticas_del_perfil(self):
        partida = self.nueva("facil")
        self.client.post(reverse("juego:api_abandonar", args=[partida.pk]))
        r = self.client.get(reverse("perfil"))
        totales = r.context["estadisticas"]["totales"]
        self.assertEqual((totales["jugadas"], totales["ganadas"], totales["perdidas"]), (1, 0, 1))

    def test_salud(self):
        self.client.logout()
        r = self.client.get(reverse("juego:salud"))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["base_de_datos"], "ok")
