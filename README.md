# Desafío 04 — Performance Testing con Grafana k6

Solución profesional, reproducible y documentada de pruebas de rendimiento sobre `GET /products/{ID}` utilizando **Grafana k6**, dataset externo con `SharedArray`, startup delay único por VU, perfil `ramping-vus` de 28 minutos y 20 segundos, thresholds configurables por entorno y generación automatizada de reportes y gráficas a partir de resultados reales.

---

## 1. Requisitos

- **Grafana k6** (`v2.4.0` verificado en macOS Apple Silicon `darwin/arm64`)
- **Python 3.10+** (`3.14.4` verificado; `scripts/generate-report.py` usa únicamente librería estándar con generación SVG nativa, por lo que no requiere `requirements.txt` ni dependencias externas obligatorias; `matplotlib` es opcional solo si se desean PNG adicionales)
- **Git**

## 2. Instalación de k6

### macOS (Homebrew)
```bash
brew install k6
```

### Linux (Debian/Ubuntu)
```bash
sudo gpg -k
sudo gpg --no-default-keyring --keyring /usr/share/keyrings/k6-archive-keyring.gpg --keyserver hkp://keyserver.ubuntu.com:80 --recv-keys C5AD17C747E3415A3642D57D77C6C491D6AC1D69
echo "deb [signed-by=/usr/share/keyrings/k6-archive-keyring.gpg] https://dl.k6.io/deb stable main" | sudo tee /etc/apt/sources.list.d/k6.list
sudo apt-get update && sudo apt-get install k6
```

### Windows (winget / Chocolatey)
```powershell
winget install k6 --source winget
```

Verificar instalación:
```bash
k6 version
```

---

## 3. Estructura del proyecto

```text
challenge-04-performance/
├── scripts/
│   ├── products-load-test.js     # Script principal k6 (smoke y load)
│   └── generate-report.py        # Generador de gráficas y reporte técnico real
├── data/
│   └── product-ids.json          # Dataset externo (IDs 1 al 19)
├── results/
│   └── .gitkeep                  # Carpeta de salidas JSON y gráficas
├── docs/
│   ├── test-cases.md             # Matriz y casos PERF-001 a PERF-008
│   ├── performance-strategy.md   # Diseño técnico, perfil y controles de seguridad
│   └── performance-report.md     # Reporte técnico (plantilla o datos reales)
├── .env.example                  # Referencia de variables de entorno
├── .gitignore
└── README.md
```

---

## 4. Dataset externo

Archivo: `data/product-ids.json`

Contiene los 19 identificadores enteros únicos del `1` al `19` bajo la clave `productIds`. El script lo carga una sola vez en memoria compartida con `SharedArray` y valida:
- Existencia y contenido no vacío.
- Formato JSON válido y arreglo `productIds`.
- Exactamente 19 elementos.
- Tipo entero sin valores inválidos.
- Rango `1..19` y unicidad.

---

## 5. Variables de entorno

| Variable | Por defecto | Descripción |
|---|---|---|
| `BASE_URL` | `https://fakestoreapi.com` | URL base del servicio bajo prueba. |
| `TEST_PROFILE` | `smoke` | Perfil a ejecutar: `smoke` (`per-vu-iterations`: 2 VUs × 2 iteraciones = 4 peticiones) o `load` (`ramping-vus`: 100 VUs / 28m 20s). |
| `DATASET_PATH` | `../data/product-ids.json` | Ruta del dataset externo (permite pruebas negativas sin modificar el archivo oficial). |
| `ALLOW_PUBLIC_LOAD` | `false` | Salvaguarda: debe ser `true` para permitir `load` contra `fakestoreapi.com`. |
| `P95_THRESHOLD_MS` | *(vacío)* | Límite opcional en ms para `p(95)` de `http_req_duration`. |
| `P99_THRESHOLD_MS` | *(vacío)* | Límite opcional en ms para `p(99)` de `http_req_duration`. |
| `ERROR_RATE_THRESHOLD` | *(vacío)* | Límite opcional (0 a 1) para `http_req_failed`. |
| `SUMMARY_OUTPUT` | `results/summary-${TEST_PROFILE}.json` | Ruta de exportación del resumen JSON. |

---

## 6. Ejecución del smoke test

El smoke test utiliza el executor `per-vu-iterations` (`2 VUs × 2 iteraciones = 4 solicitudes totales`, `maxDuration: 60s`) para validar conectividad, lectura del JSON, startup delay único por VU y checks funcionales con tráfico mínimo. **No sustituye una prueba de carga ni debe extrapolarse a 100 VUs.**

```bash
k6 run -e TEST_PROFILE=smoke scripts/products-load-test.js
```

---

## 7. Ejecución del perfil completo (28m 20s)

> **Advertencia de seguridad:** No ejecutes el perfil completo contra infraestructura pública sin autorización explícita. Apunta `BASE_URL` a un entorno autorizado.

Perfil obligatorio (`ramping-vus`):
1. **Ramp-up:** `0 -> 100 VUs` en `100s` (1 VU/s).
2. **Carga sostenida:** `100 VUs` constantes durante `25m`.
3. **Ramp-down:** `100 -> 0 VUs` en `100s` (1 VU/s).
4. **Cierre limpio (`gracefulRampDown`):** hasta `30s` adicionales si quedan iteraciones en curso al bajar los VUs.

```bash
k6 run \
  -e TEST_PROFILE=load \
  -e BASE_URL=https://tu-entorno-autorizado.local \
  --out json=results/raw-load.json \
  scripts/products-load-test.js
```

---

## 8. Configuración de thresholds

No se asume ningún SLA no especificado. Si tu equipo define criterios de aceptación, pásalos por entorno:

```bash
TEST_PROFILE=load \
BASE_URL=https://tu-entorno-autorizado.local \
P95_THRESHOLD_MS=800 \
P99_THRESHOLD_MS=1500 \
ERROR_RATE_THRESHOLD=0.01 \
k6 run scripts/products-load-test.js
```

Si alguno de los thresholds configurados se incumple, `k6` terminará con código de salida distinto de `0`.

---

## 9. Exportación de resultados y generación de gráficas

`handleSummary` exporta automáticamente el resumen estructurado en `results/summary-smoke.json` o `results/summary-load.json`.

Para generar las gráficas reales (`.svg`, y `.png` si `matplotlib` está instalado) y actualizar `docs/performance-report.md`:

```bash
# Desde el perfil load
python3 scripts/generate-report.py --summary results/summary-load.json

# O desde el smoke test
python3 scripts/generate-report.py --summary results/summary-smoke.json
```

---

## 10. Interpretación de métricas

- **Latencia (`http_req_duration`):**
  - `avg`: promedio general (sensible a valores extremos).
  - `p(50)`: mediana; experiencia típica del 50% de las solicitudes.
  - `p(90)`, `p(95)`, `p(99)`: comportamiento de la cola de latencia; clave para detectar degradación bajo concurrencia.
  - `max`: peor caso observado.
- **Carga:**
  - `http_reqs.rate`: solicitudes por segundo (RPS) sostenidas.
  - `iterations`: ciclos completos ejecutados.
  - `vus` / `vus_max`: concurrencia activa y máxima alcanzada.
  - `data_received` / `data_sent`: throughput de red.
- **Calidad:**
  - `request_success_rate`: porcentaje de peticiones con HTTP 200, JSON válido e ID coincidente.
  - `http_req_failed`: tasa de error HTTP reportada por k6.
  - `http_errors`, `connection_errors`, `invalid_json_errors` y `functional_validation_failures`: contadores mutuamente excluyentes inicializados en `0` durante `setup()` para evitar doble conteo y asegurar su presencia en el JSON.
  - `checks`: tasa de cumplimiento de aserciones funcionales.
