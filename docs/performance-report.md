# Reporte Técnico de Performance

> **ESTADO: PENDIENTE DE EJECUCIÓN**
>
> Este documento es una plantilla oficial preparada para recibir resultados reales de Grafana k6. No contiene métricas simuladas ni gráficas inventadas. Una vez ejecutada la prueba contra un entorno autorizado, ejecuta:
> `python3 scripts/generate-report.py --summary results/summary-load.json`

## 1. Objetivo

Evaluar el comportamiento de latencia, throughput, estabilidad y tasa de errores del endpoint `GET /products/{ID}` bajo el perfil obligatorio de carga (ramp-up de 100s hasta 100 VUs, meseta de 25 minutos con 100 VUs, ramp-down de 100s hasta 0 VUs; duración total 28m 20s).

## 2. Servicio evaluado

- **Endpoint:** `GET {BASE_URL}/products/{ID}`
- **Referencia pública del desafío:** `https://fakestoreapi.com/products/{ID}`
- **Entorno ejecutado:** PENDIENTE DE EJECUCIÓN

## 3. Herramienta y versión

- **Herramienta de carga:** Grafana k6 (versión: PENDIENTE DE EJECUCIÓN)
- **Script:** `scripts/products-load-test.js`
- **Generador de reporte:** `scripts/generate-report.py`

## 4. Configuración del entorno

- **Perfil:** `TEST_PROFILE=load` (o `smoke` para verificación inicial)
- **Thresholds configurados:**

| Variable de entorno | Estado | Valor |
|---|---|---|
| `P95_THRESHOLD_MS` | PENDIENTE DE DEFINICIÓN | No definido |
| `P99_THRESHOLD_MS` | PENDIENTE DE DEFINICIÓN | No definido |
| `ERROR_RATE_THRESHOLD` | PENDIENTE DE DEFINICIÓN | No definido |

## 5. Dataset

- **Archivo:** `data/product-ids.json`
- **Contenido:** 19 IDs enteros únicos del `1` al `19`.
- **Mecanismo de carga:** `SharedArray` con validación de existencia, cantidad, unicidad, rango y tipo entero.

## 6. Perfil de carga

- **Executor:** `ramping-vus` (`startVUs: 0`)
- **Etapa 1 (Ramp-up):** 0 -> 100 VUs en `100s` (1 VU/s).
- **Etapa 2 (Carga sostenida):** 100 VUs constantes durante `25m`.
- **Etapa 3 (Ramp-down):** 100 -> 0 VUs en `100s` (1 VU/s).
- **Startup delay:** Espera aleatoria única por VU de 4 a 8 segundos antes de su primera petición.

## 7. Resultados

> **PENDIENTE DE EJECUCIÓN** — Ejecutar k6 y luego `scripts/generate-report.py` para poblar esta tabla con datos reales.

| Categoría | Métrica | Valor observado |
|---|---|---|
| Carga | Total de solicitudes (`http_reqs`) | PENDIENTE |
| Carga | Requests per second (`http_reqs.rate`) | PENDIENTE |
| Carga | Iteraciones (`iterations`) | PENDIENTE |
| Carga | VUs máximos (`vus_max`) | PENDIENTE |
| Carga | Datos recibidos / enviados | PENDIENTE |
| Calidad | Porcentaje de solicitudes exitosas | PENDIENTE |
| Calidad | Porcentaje de errores (`http_req_failed`) | PENDIENTE |
| Calidad | Errores HTTP / Errores de conexión | PENDIENTE |
| Calidad | Checks exitosos y fallidos | PENDIENTE |

## 8. Análisis de latencia

> **PENDIENTE DE EJECUCIÓN**

| Estadístico | Valor observado (`http_req_duration`) |
|---|---|
| Average (`avg`) | PENDIENTE |
| p50 (`p(50)`) | PENDIENTE |
| p90 (`p(90)`) | PENDIENTE |
| p95 (`p(95)`) | PENDIENTE |
| p99 (`p(99)`) | PENDIENTE |
| Máximo (`max`) | PENDIENTE |

## 9. Análisis de throughput

PENDIENTE DE EJECUCIÓN. Se analizarán las peticiones por segundo (`http_reqs.rate`) y bytes transferidos por segundo una vez completada la corrida en entorno autorizado.

## 10. Tasa de errores

PENDIENTE DE EJECUCIÓN. Se desglosarán errores HTTP (`status >= 400`), errores de conexión (`status === 0` / `error_code`) y fallos de validación funcional (`checks`).

## 11. Comportamiento durante la carga sostenida

PENDIENTE DE EJECUCIÓN. Se evaluará la estabilidad de latencia y throughput durante los 25 minutos con 100 VUs activos.

## 12. Posibles cuellos de botella

PENDIENTE DE EJECUCIÓN. Se identificarán una vez observada la relación entre latencia media, percentiles altos (`p95`, `p99`), throughput y errores del servidor bajo prueba.

## 13. Limitaciones

- El endpoint de referencia (`fakestoreapi.com`) es un servicio público de terceros; no se debe generar carga sostenida de 100 VUs contra él sin autorización explícita.
- En el entorno de desarrollo actual no se encuentra instalado el binario `k6`, por lo que la ejecución real queda diferida a un entorno con `k6` y autorización de red/infraestructura.
- No existen SLAs definidos en el desafío; los thresholds son parametrizables mediante variables de entorno.

## 14. Recomendaciones

1. Ejecutar primero `TEST_PROFILE=smoke` para validar conectividad y contratos de respuesta.
2. Apuntar `BASE_URL` a un entorno autorizado (QA/Staging/Mock controlado) antes de ejecutar `TEST_PROFILE=load`.
3. Definir formalmente `P95_THRESHOLD_MS`, `P99_THRESHOLD_MS` y `ERROR_RATE_THRESHOLD` según objetivos de negocio.

## 15. Conclusión

La arquitectura de pruebas, el dataset validado, el perfil `ramping-vus`, el startup delay único por VU y el generador automático de reportes están listos y verificados a nivel de código. La evaluación cuantitativa permanece **PENDIENTE DE EJECUCIÓN** hasta contar con una corrida real autorizada.
