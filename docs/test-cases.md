# Matriz y Casos de Prueba de Performance

## Matriz Resumen

| ID | Escenario | Resultado esperado | Estado actual |
|---|---|---|---|
| PERF-001 | Validar dataset externo | 19 IDs válidos y únicos + fallos claros ante casos negativos | **PASS** (validado en runtime real de k6 v2.4.0) |
| PERF-002 | Ejecutar smoke test | Respuestas verificables | **PASS** (4/4 iteraciones, 16/16 checks, HTTP 200) |
| PERF-003 | Validar startup delay | Una espera por VU | **PASS** (`startup_delay_seconds.count=2`, `vus_max=2`, `iterations=4`) |
| PERF-004 | Ejecutar ramp-up | Incremento de 1 VU/s | **VERIFICADO EN CONFIG (`k6 inspect`) / EJECUCIÓN PENDIENTE** |
| PERF-005 | Ejecutar carga sostenida | 100 VUs durante 25 minutos | **VERIFICADO EN CONFIG (`k6 inspect`) / EJECUCIÓN PENDIENTE** |
| PERF-006 | Ejecutar ramp-down | Reducción de 1 VU/s | **VERIFICADO EN CONFIG (`k6 inspect`) / EJECUCIÓN PENDIENTE** |
| PERF-007 | Registrar métricas | Métricas disponibles y consistentes | **PASS** (todas presentes en `results/summary-smoke.json`) |
| PERF-008 | Generar reporte | Gráficas y resultados reales | **PASS (smoke)** / pendiente para `load` |

---

## PERF-001 — Validar dataset externo

- **Objetivo:** Verificar que `data/product-ids.json` exista, sea JSON válido y contenga exactamente 19 enteros únicos entre 1 y 19, cargados mediante `SharedArray`.
- **Precondiciones:** Archivo `data/product-ids.json` presente en el repositorio.
- **Datos:** `data/product-ids.json` (`productIds: [1..19]`).
- **Pasos:**
  1. Inspeccionar y validar la estructura de `data/product-ids.json`.
  2. Inicializar `scripts/products-load-test.js` con k6 para ejecutar la función de `SharedArray`.
- **Resultado esperado:** El script carga los 19 IDs sin lanzar excepciones de conteo, rango, tipo o duplicidad.
- **Métricas relacionadas:** N/A (fase de inicialización `init`).
- **Evidencia:** Validación JSON ejecutada con Python (`json.load`) sobre `data/product-ids.json`.
- **Resultado real:** **PASS** en k6 v2.4.0. Dataset oficial validado (19 enteros únicos del 1 al 19). También se ejecutaron 7 pruebas negativas con `k6 inspect -e DATASET_PATH=...` (`missing_file`, `invalid_json`, `empty_array`, `duplicate_id`, `out_of_range`, `wrong_type`, `wrong_root_type`): todas fallaron con código `107` y mensaje descriptivo.

---

## PERF-002 — Ejecutar smoke test

- **Objetivo:** Verificar conectividad, construcción de URL, parseo JSON y checks funcionales bajo carga mínima antes de cualquier prueba de carga.
- **Precondiciones:** `k6` instalado y acceso de red al `BASE_URL` configurado.
- **Datos:** `TEST_PROFILE=smoke`, `BASE_URL=https://fakestoreapi.com` (o entorno autorizado), `data/product-ids.json`.
- **Pasos:**
  1. Ejecutar `TEST_PROFILE=smoke k6 run scripts/products-load-test.js`.
  2. Revisar la salida en consola y el archivo `results/summary-smoke.json`.
- **Resultado esperado:** Status HTTP 200, respuesta JSON con `id`, `title`, `price`, coincidencia `res.json().id === productId` y generación de `results/summary-smoke.json`.
- **Métricas relacionadas:** `checks`, `http_req_failed`, `http_req_duration`, `request_success_rate`.
- **Evidencia:** `results/summary-smoke.json` (cuando se ejecute).
- **Resultado real:** **PASS**. Ejecutado `k6 run -e TEST_PROFILE=smoke scripts/products-load-test.js` (2 VUs × 2 iteraciones = 4 solicitudes en 9.1s). `http_reqs.count = 4`, `http_req_failed.rate = 0`, `request_success_rate.rate = 1`, `checks = 16/16 (100%)`. `http_req_duration`: `avg = 285.81 ms`, `p(50) = 229.23 ms`, `p(90) = 450.53 ms`, `p(95) = 490.08 ms`, `p(99) = 521.72 ms`, `max = 529.64 ms`.

---

## PERF-003 — Validar startup delay

- **Objetivo:** Confirmar que cada VU espera entre 4 y 8 segundos una única vez antes de su primera solicitud y no repite la espera en iteraciones siguientes.
- **Precondiciones:** Script `scripts/products-load-test.js` con variable de estado por VU `hasStarted`.
- **Datos:** Métrica personalizada `startup_delay_seconds` y `vus_max`.
- **Pasos:**
  1. Ejecutar smoke test o carga controlada.
  2. Comparar `startup_delay_seconds.count` contra `vus_max` e `iterations.count`.
- **Resultado esperado:** `startup_delay_seconds.count === vus_max` (una muestra por cada VU iniciado) y todos los valores en el rango `[4, 8)` segundos, mientras `iterations.count` supera a `vus_max`.
- **Métricas relacionadas:** `startup_delay_seconds`, `vus_max`, `iterations`.
- **Evidencia:** Sección `metrics.startup_delay_seconds` en `results/summary-*.json`.
- **Resultado real:** **PASS**. En `results/summary-smoke.json`: `vus_max = 2`, `iterations = 4`, `startup_delay_seconds.count = 2` (`min = 7.03 s`, `avg = 7.20 s`, `max = 7.37 s`). Confirma exactamente 1 espera en `[4, 8)` segundos por cada VU.

---

## PERF-004 — Ejecutar ramp-up

- **Objetivo:** Verificar el incremento gradual de 0 a 100 VUs a razón de 1 VU/segundo durante 100 segundos.
- **Precondiciones:** Entorno autorizado configurado en `BASE_URL` y `TEST_PROFILE=load`.
- **Datos:** Escenario `ramping-vus`, etapa 1 `{ duration: '100s', target: 100 }`.
- **Pasos:**
  1. Ejecutar `TEST_PROFILE=load BASE_URL=<entorno_autorizado> k6 run --out json=results/raw-load.json scripts/products-load-test.js`.
  2. Observar la progresión de `vus` entre `t=0s` y `t=100s`.
- **Resultado esperado:** Los VUs activos ascienden progresivamente de 0 a 100 en 100 segundos.
- **Métricas relacionadas:** `vus`, `http_reqs`, `http_req_duration`.
- **Evidencia:** Serie temporal `results/raw-load.json` y salida de consola de k6.
- **Resultado real:** **VERIFICADO EN CONFIG (`k6 inspect`) / EJECUCIÓN COMPLETA PENDIENTE**. Se confirmó `stages[0] = { duration: "1m40s", target: 100 }` en k6 v2.4.0 y bloqueo de seguridad (`rc=107`) al intentar correr `load` contra `fakestoreapi.com`.

---

## PERF-005 — Ejecutar carga sostenida

- **Objetivo:** Evaluar estabilidad, latencia y tasa de errores manteniendo 100 VUs constantes durante 25 minutos.
- **Precondiciones:** Etapa de ramp-up completada hacia entorno autorizado.
- **Datos:** Escenario `ramping-vus`, etapa 2 `{ duration: '25m', target: 100 }`.
- **Pasos:**
  1. Mantener ejecución continua durante los 25 minutos de meseta.
  2. Monitorear latencia y errores a lo largo de la ventana sostenida.
- **Resultado esperado:** `vus` se mantiene en 100 durante 25 minutos sin caídas abruptas del generador de carga; métricas completas registradas.
- **Métricas relacionadas:** `http_req_duration` (avg, p50, p90, p95, p99, max), `http_reqs.rate`, `http_req_failed`, `http_errors`, `connection_errors`.
- **Evidencia:** `results/summary-load.json` y `results/raw-load.json`.
- **Resultado real:** **VERIFICADO EN CONFIG (`k6 inspect`) / EJECUCIÓN COMPLETA PENDIENTE**. Confirmado `stages[1] = { duration: "25m0s", target: 100 }` en k6 v2.4.0.

---

## PERF-006 — Ejecutar ramp-down

- **Objetivo:** Validar la reducción gradual de 100 a 0 VUs a razón de 1 VU/segundo durante 100 segundos.
- **Precondiciones:** Etapa de carga sostenida finalizada.
- **Datos:** Escenario `ramping-vus`, etapa 3 `{ duration: '100s', target: 0 }`.
- **Pasos:**
  1. Observar el descenso de `vus` entre el minuto 26:40 y el minuto 28:20.
  2. Confirmar cierre limpio de iteraciones en curso (`gracefulRampDown`).
- **Resultado esperado:** VUs descienden de 100 a 0 en 100 segundos; duración total de etapas = 28m 20s.
- **Métricas relacionadas:** `vus`, `iterations`, `http_reqs`.
- **Evidencia:** `results/summary-load.json` y log de finalización de k6.
- **Resultado real:** **VERIFICADO EN CONFIG (`k6 inspect`) / EJECUCIÓN COMPLETA PENDIENTE**. Confirmado `stages[2] = { duration: "1m40s", target: 0 }` y `gracefulRampDown = "30s"` en k6 v2.4.0.

---

## PERF-007 — Registrar métricas

- **Objetivo:** Confirmar que todas las métricas obligatorias de latencia, carga y calidad quedan exportadas en el resumen JSON.
- **Precondiciones:** Ejecución finalizada de k6 (`smoke` o `load`).
- **Datos:** `handleSummary` y `summaryTrendStats`.
- **Pasos:**
  1. Inspeccionar `results/summary-load.json` (o `summary-smoke.json`).
  2. Verificar presencia de `avg`, `p(50)`, `p(90)`, `p(95)`, `p(99)`, `max`, `http_reqs`, `iterations`, `vus_max`, `http_req_failed`, `checks`, `http_errors`, `connection_errors`, `request_success_rate`.
- **Resultado esperado:** Todas las métricas requeridas están presentes con valores numéricos reales.
- **Métricas relacionadas:** Todas las definidas en la sección 8 del desafío.
- **Evidencia:** Archivo JSON generado por `handleSummary`.
- **Resultado real:** **PASS**. Todas las métricas obligatorias (`avg`, `p(50)`, `p(90)`, `p(95)`, `p(99)`, `max`, `http_reqs`, `iterations`, `vus_max`, `http_req_failed`, `checks`, `request_success_rate`, `startup_delay_seconds`, `http_errors`, `connection_errors`, `invalid_json_errors`, `functional_validation_failures`, `data_received`, `data_sent`) están presentes en `results/summary-smoke.json`.

---

## PERF-008 — Generar reporte

- **Objetivo:** Producir gráficas reales y el reporte técnico `docs/performance-report.md` a partir del JSON exportado por k6.
- **Precondiciones:** Existencia de `results/summary-load.json` (o `results/summary-smoke.json`) con datos reales.
- **Datos:** `scripts/generate-report.py`.
- **Pasos:**
  1. Ejecutar `python3 scripts/generate-report.py --summary results/summary-load.json`.
  2. Verificar creación de `results/latency-percentiles.svg`, `results/quality-summary.svg` y actualización de `docs/performance-report.md`.
- **Resultado esperado:** Reporte con las 15 secciones completas y gráficas generadas exclusivamente con datos reales.
- **Métricas relacionadas:** Todas las incluidas en el resumen JSON.
- **Evidencia:** Gráficas en `results/` y documento `docs/performance-report.md`.
- **Resultado real:** **PASS (smoke)** / pendiente para `load`. `python3 scripts/generate-report.py --summary results/summary-smoke.json` generó `docs/performance-report.md`, `results/latency-percentiles.svg` y `results/quality-summary.svg` con datos reales de k6 v2.4.0.
