# Reporte Técnico de Performance

> Generado automáticamente el `2026-12-20 05:28:51 UTC` a partir de datos reales en `results/summary-smoke.json`.

> **ALCANCE:** Estos resultados corresponden exclusivamente al **smoke test controlado** (2 VUs × 2 iteraciones = 4 solicitudes). **NO representan ni deben extrapolarse** al perfil de carga completa (100 VUs durante 25 minutos).

## 1. Objetivo

Evaluar el comportamiento de latencia, throughput, estabilidad y tasa de errores del endpoint `GET /products/{ID}` bajo el perfil `smoke`, utilizando datos externos reproducibles y métricas nativas de Grafana k6.

## 2. Servicio evaluado

- **URL base ejecutada:** `https://fakestoreapi.com`
- **Endpoint:** `GET /products/{ID}`
- **Perfil ejecutado:** `smoke` (`per-vu-iterations`)
- **Fecha de ejecución registrada:** `2026-12-20T05:28:26.396Z`

## 3. Herramienta y versión

- **Motor de carga:** Grafana k6 (resumen JSON exportado vía `handleSummary`).
- **Procesamiento de reporte:** `scripts/generate-report.py` (Python 3.14.4, solo librería estándar; SVG nativo sin dependencias externas obligatorias).

## 4. Configuración del entorno

- **Archivo de resumen fuente:** `results/summary-smoke.json`
- **Thresholds configurados vs. criterios pendientes:**

| Variable de entorno | Estado | Valor |
|---|---|---|
| `P95_THRESHOLD_MS` | PENDIENTE DE DEFINICIÓN | No definido |
| `P99_THRESHOLD_MS` | PENDIENTE DE DEFINICIÓN | No definido |
| `ERROR_RATE_THRESHOLD` | PENDIENTE DE DEFINICIÓN | No definido |

## 5. Dataset

- **Archivo:** `../data/product-ids.json`
- **Cantidad de IDs cargados:** `19` (enteros únicos del 1 al 19 mediante `SharedArray`).

## 6. Perfil de carga

### A. Perfil ejecutado en este reporte (`smoke`)
- **Executor:** `per-vu-iterations`
- **VUs máximos observados:** `2`
- **Startup delay (`startup_delay_seconds`):** `2` registros (min `6.02 s`, avg `6.90 s`, max `7.78 s`).

### B. Perfil obligatorio de carga completa (NO ejecutado contra servicio público)
- **Executor:** `ramping-vus` (`startVUs: 0`)
- **Ramp-up:** `0 -> 100 VUs` en `100s` (1 VU/s).
- **Carga sostenida:** `100 VUs` durante `25m` (`1500s`).
- **Ramp-down:** `100 -> 0 VUs` en `100s` (1 VU/s).
- **Duración programada de etapas:** `28m 20s` (`1700s`), más hasta `30s` de `gracefulRampDown` si quedan iteraciones activas.

## 7. Resultados

### Métricas observadas

| Categoría | Métrica | Valor observado |
|---|---|---|
| Carga | Total de solicitudes (`http_reqs`) | 4 |
| Carga | Requests per second (`http_reqs.rate`) | 0.46 req/s |
| Carga | Iteraciones (`iterations`) | 4 |
| Carga | VUs máximos (`vus_max`) | 2 |
| Startup | Registros `startup_delay_seconds` | 2 (esperado = VUs iniciados) |
| Carga | Datos recibidos (`data_received`) | 11.50 KB |
| Carga | Datos enviados (`data_sent`) | 3.60 KB |
| Calidad | Solicitudes exitosas (`request_success_rate`) | 100.00% |
| Calidad | Tasa de error HTTP (`http_req_failed`) | 0.00% |
| Calidad | Errores HTTP (`status >= 400`) | 0 |
| Calidad | Errores de conexión (`status === 0`) | 0 |
| Calidad | Errores JSON inválido (`invalid_json_errors`) | 0 |
| Calidad | Fallos funcionales (`functional_validation_failures`) | 0 |
| Calidad | Checks exitosos / fallidos | 16 exitosos / 0 fallidos (100.00%) |

### Gráficas generadas con datos reales

- `results/latency-percentiles.svg`
- `results/quality-summary.svg`

## 8. Análisis de latencia

| Estadístico | Valor observado (`http_req_duration`) |
|---|---|
| Average (`avg`) | 395.36 ms |
| Mediana / p50 (`p(50)`) | 371.05 ms |
| p90 (`p(90)`) | 627.44 ms |
| p95 (`p(95)`) | 644.11 ms |
| p99 (`p(99)`) | 657.45 ms |
| Máximo (`max`) | 660.78 ms |

## 9. Análisis de throughput

- **Tasa promedio de solicitudes:** 0.46 req/s sobre 4 peticiones totales.
- **Tráfico transferido:** 11.50 KB recibidos y 3.60 KB enviados.

## 10. Tasa de errores

- **Errores de conexión (`status === 0`):** 0
- **Errores HTTP (`status >= 400`):** 0
- **JSON inválido en HTTP 200:** 0
- **Fallos de validación funcional (campos o ID):** 0
- **Tasa `http_req_failed`:** 0.00%

## 11. Comportamiento durante la carga sostenida

- **PENDIENTE DE EJECUCIÓN.** El smoke test actual solo verifica conectividad y contrato con 2 VUs y 2 iteraciones por VU; la estabilidad de 25 minutos con 100 VUs requiere un entorno autorizado.

## 12. Posibles cuellos de botella

- Con solo 4 solicitudes en modo `smoke`, no es válido inferir cuellos de botella de saturación ni de concurrencia. La brecha `p(50)` vs `p(95)`/`p(99)` debe evaluarse durante la meseta de 100 VUs en un entorno autorizado.

## 13. Limitaciones

- `https://fakestoreapi.com` es un servicio público de terceros; no se ejecuta carga sostenida de 100 VUs sin autorización explícita.
- No se declara cumplimiento de SLA mientras `P95_THRESHOLD_MS`, `P99_THRESHOLD_MS` y `ERROR_RATE_THRESHOLD` permanezcan pendientes de definición.

## 14. Recomendaciones

- Definir thresholds formales (`P95_THRESHOLD_MS`, `P99_THRESHOLD_MS`, `ERROR_RATE_THRESHOLD`) antes de integrar como gate de CI/CD.
- Ejecutar `TEST_PROFILE=load` únicamente contra un entorno autorizado con telemetría de servidor (CPU, memoria, conexiones activas, tasa de errores).

## 15. Conclusión

- Los valores mostrados provienen exactamente de `results/summary-smoke.json` sin extrapolación ni datos ficticios.
