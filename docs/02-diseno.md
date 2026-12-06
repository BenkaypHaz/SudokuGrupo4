# Fase 2 · Diseño (H2 · Revisión 1)

## 1. Pantallas y navegación

```mermaid
flowchart LR
    I[Inicio] --> L[Inicio de sesión / Registro]
    I --> INS[Instrucciones]
    I --> CL[Clasificación]
    L --> J[Selección de dificultad]
    INS --> J
    J --> T[Tablero]
    T --> R[Resultado]
    R --> J
    R --> H[Historial]
    R --> CL
    H --> R
    P[Perfil] -.-> J
```

| Pantalla | Ruta | Contenido |
|---|---|---|
| Inicio | `/` | Nombre del juego, Jugar / Continuar, Instrucciones, Clasificación, resumen de niveles |
| Registro / inicio de sesión | `/cuentas/registro/`, `/cuentas/login/` | Usuario único, correo válido, contraseña con validadores de Django |
| Instrucciones | `/instrucciones/` | Reglas, controles de teclado, ratón y táctil, ejemplo ilustrado, tabla de niveles y fórmula |
| Selección de dificultad | `/jugar/` | Tarjeta por nivel con tablero, bloques, iniciales, tiempo, errores, pistas, conflictos y multiplicador |
| Tablero | `/partidas/<uuid>/` | Cuadrícula con bloques marcados, teclado numérico, tiempo, errores, pistas, notas, sonido, abandonar |
| Resultado | `/partidas/<uuid>/resultado/` | Sello del resultado, puntaje y su cálculo, duración, errores, pistas, movimientos, tablero final |
| Historial | `/historial/` | Partidas paginadas: fecha, nivel, resultado, duración, errores, puntaje |
| Perfil | `/perfil/` | Totales, estadísticas por nivel, alias y preferencias de audio |
| Clasificación | `/clasificacion/?nivel=` | Top 10 por nivel, un registro por jugador |

Dirección visual: revista de pasatiempos japonesa (Sudoku nació en la editorial Nikoli). Papel cálido, tinta negra, sello *hanko* bermellón como acento, números del jugador en índigo. Tipografías Shippori Mincho B1 (títulos y números) y Zen Kaku Gothic New (texto). Modo claro y oscuro automáticos. Utilizable desde 360 px sin desplazamiento horizontal (verificado).

## 2. Modelo de datos

```mermaid
erDiagram
    User ||--|| PerfilJugador : "1:1"
    User ||--o{ Partida : juega
    Partida ||--o{ Movimiento : registra
    PlantillaSudoku ||--o{ Partida : "plantilla_id en estado_juego"

    User {
        int id
        string username "único"
        string email
        string password "hash"
    }
    PerfilJugador {
        int user_id "1:1"
        string alias
        int volumen_musica "0-100"
        int volumen_efectos "0-100"
        bool silenciado
    }
    PlantillaSudoku {
        int id
        int tamano "6 o 9"
        string dificultad
        int casillas_iniciales
        string tablero_inicial "81 dígitos, 0 = vacía"
        string solucion
        string huella "SHA-256, único"
        float tiempo_generacion_ms
    }
    Partida {
        uuid id
        int usuario_id
        string dificultad
        string estado
        datetime inicio_servidor
        int limite_segundos
        datetime fin_servidor
        int duracion_segundos
        int puntaje
        int errores
        int movimientos
        json estado_juego "plantilla_id, tablero_inicial, tablero_actual, pistas, reveladas"
        bigint semilla "permutación de dígitos"
    }
    Movimiento {
        int id
        uuid partida_id
        int numero "secuencia"
        string tipo "numero / pista"
        json datos "f, c, valor, correcto"
        json respuesta "se repite si llega duplicada"
        datetime creado_en
        bool aceptado
    }
```

Restricciones e índices:

| Modelo | Restricción / índice | Para qué |
|---|---|---|
| `Partida` | `UniqueConstraint(usuario) WHERE estado = 'EN_CURSO'` | Solo una partida en curso por usuario |
| `Partida` | Índice `(dificultad, estado, puntaje)` | Clasificación |
| `Partida` | Índice `(usuario, -inicio_servidor)` | Historial |
| `Movimiento` | `UniqueConstraint(partida, numero)` | Una jugada no se aplica dos veces |
| `PlantillaSudoku` | `huella` única | Sin tableros duplicados |

La solución vive solo en `PlantillaSudoku`. Cada partida aplica a la plantilla una permutación de dígitos derivada de `semilla`: el tablero sigue siendo válido y de solución única, pero dos partidas con la misma plantilla se ven distintas.

## 3. Rutas

| Método y ruta | Función | Acceso |
|---|---|---|
| `GET /` | Pantalla principal | Público |
| `GET, POST /cuentas/registro/` · `/cuentas/login/` | Registro e inicio de sesión | Público |
| `POST /cuentas/logout/` | Cierre de sesión (GET responde 405) | Sesión |
| `GET /instrucciones/` | Instrucciones | Público |
| `GET /jugar/` | Selección de dificultad | Sesión |
| `POST /partidas/nueva/` | Crea la partida (`confirmar=1` abandona la que esté en curso) | Sesión |
| `GET /partidas/<uuid>/` | Página del juego | Solo el dueño (404) |
| `GET /api/partidas/<uuid>/estado/` | Estado público y segundos restantes | Solo el dueño (401/404) |
| `POST /api/partidas/<uuid>/accion/` | Jugada con número de secuencia (JSON) | Solo el dueño |
| `POST /api/partidas/<uuid>/abandonar/` | Abandono | Solo el dueño |
| `GET /partidas/<uuid>/resultado/` | Pantalla final | Solo el dueño |
| `GET, POST /perfil/` · `GET /historial/` | Estadísticas, preferencias e historial | Sesión |
| `POST /api/perfil/audio/` | Guarda volumen y silencio | Sesión (401) |
| `GET /clasificacion/?nivel=facil\|normal\|dificil` | Clasificación por dificultad | Público |
| `GET /salud/` | 200 si la base responde, 503 si no | Público |
| `/admin/` | Administración de Django | Superusuario |

Códigos de la API de acciones:

| Código | Cuándo |
|---|---|
| 200 | Jugada aplicada (correcta, incorrecta o pista), o repetición de una ya aplicada (`"duplicada": true`) |
| 400 | JSON mal formado, fuera de rango, casilla inicial o resuelta, sin pistas. No se aplica ni consume número |
| 401 | Sin sesión |
| 404 | La partida no existe o es de otro usuario |
| 409 | Partida terminada, número ya usado para otra jugada o fuera de orden. Incluye el estado actual para resincronizar |

## 4. Flujo de una jugada: el navegador propone, Django decide

```mermaid
sequenceDiagram
    participant N as Navegador
    participant C as Caddy
    participant D as Django (Gunicorn)
    participant P as PostgreSQL
    N->>C: POST /api/partidas/ID/accion/ {numero: 7, f, c, valor} + CSRF
    C->>D: reenvía por la red frontend
    D->>P: SELECT ... FOR UPDATE (bloquea la partida)
    D->>D: ¿número 7 ya existe? → devuelve la misma respuesta
    D->>D: ¿venció el tiempo (+2 s)? → TIEMPO_AGOTADO, 409
    D->>D: valida rango y casilla; compara con la solución
    D->>P: guarda tablero, errores y Movimiento #7 (único)
    D-->>N: 200 {resultado, conflictos, zonas, partida: {tablero, segundos_restantes, siguiente_numero}}
    Note over N: Si la red falla, reintenta con el MISMO número 7
```

## 5. Arquitectura de servicios

```mermaid
flowchart LR
    U[Navegador<br/>computadora o teléfono] -- "HTTPS 443<br/>(80 redirige)" --> PX
    subgraph VM[VM Linux en la nube · Docker Engine]
        subgraph FE[red frontend]
            PX[proxy · Caddy 2<br/>TLS, /static/, reenvío]
            W[web · Gunicorn + Django<br/>3 workers · :8000 sin publicar<br/>límite 1 CPU / 512 MB]
        end
        subgraph BE[red backend · internal]
            DB[(db · PostgreSQL 16<br/>:5432 sin publicar)]
        end
        W --- BE
        PX -- "web:8000" --> W
        W -- "db:5432" --> DB
        V1[(volumen pgdata)] --- DB
        V2[(volumen static)] --- W
        V2 -. solo lectura .- PX
        V3[(caddy_data<br/>certificados)] --- PX
    end
```

| Componente | Función | Puertos y red |
|---|---|---|
| Navegador | Muestra el juego, captura acciones, reproduce audio | Se conecta a 443 |
| proxy (Caddy) | Termina TLS, redirige HTTP→HTTPS, sirve `/static/`, reenvía a Gunicorn | Único que publica 80 y 443. Red frontend |
| web (Gunicorn + Django) | Aplicación con 3 procesos trabajadores | 8000 sin publicar. Redes frontend y backend |
| db (PostgreSQL 16) | Usuarios, partidas, movimientos y plantillas | 5432 solo en backend (`internal: true`) |
| `pgdata` | Datos de PostgreSQL; sobreviven a recrear el contenedor | — |
| `static` | Resultado de `collectstatic`, leído por el proxy | — |

## 6. Decisiones técnicas

| Problema | Decisión |
|---|---|
| Generar tableros es costoso en CPU | Comando aparte (`generar_sudokus`) que llena la biblioteca; el juego en línea solo elige una plantilla |
| Solución única | Backtracking con heurística de mínimos candidatos y máscaras de bits; al excavar se cuentan soluciones deteniéndose en 2 |
| Doble clic o reintento de red | Número de secuencia por jugada + `UniqueConstraint(partida, numero)` + respuesta guardada |
| Dos peticiones simultáneas | `select_for_update()` sobre la partida dentro de una transacción |
| Cierre doble / puntaje duplicado | `UPDATE … WHERE estado = 'EN_CURSO'`: solo una transición posible |
| Pestaña cerrada | El tiempo corre en el servidor; cierre perezoso al consultar |
| Secretos | Variables de entorno desde `.env` (fuera del repositorio) |
| Logs | Django y Gunicorn escriben a la salida estándar → `docker compose logs web` |
