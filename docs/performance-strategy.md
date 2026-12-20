# Estrategia de Performance Testing — Desafío 04

## 1. Propósito y enfoque

Esta estrategia define el diseño, ejecución segura y análisis de pruebas de rendimiento sobre el endpoint `GET /products/{ID}` utilizando **Grafana k6**, con énfasis en reproducibilidad, observabilidad de métricas reales y separación estricta entre configuración, datos externos, lógica de carga, resultados y reportes.

## 2. Arquitectura del proyecto

- `data/product-ids.json`: Fuente externa única de identificadores de producto (1 al 19).
- `scripts/products-load-test.js`: Script principal de k6 con carga eficiente (`SharedArray`), validaciones estructurales del dataset, startup delay único por VU, perfiles `smoke` y `load`, métricas nativas/personalizadas y exportación de resumen JSON.
- `scripts/generate-report.py`: Procesador de resultados reales que genera gráficas SVG (y PNG si `matplotlib` está disponible) y actualiza `docs/performance-report.md` sin inventar datos.
- `results/`: Almacén local de artefactos de ejecución (ignorado en Git salvo `.gitkeep`).
- `docs/`: Estrategia, matriz de casos de prueba y reporte técnico.

## 3. Dataset externo y `SharedArray`

El script lee `data/product-ids.json` dentro de un bloque `SharedArray` en tiempo de inicialización (`init context`).

- **Por qué `SharedArray`:** En k6, cada usuario virtual (VU) ejecuta en su propio runtime de JavaScript. Sin `SharedArray`, cada VU duplicaría el JSON en memoria. Con `SharedArray`, el arreglo se parsea una sola vez y se comparte de solo lectura entre todos los VUs.
- **Validaciones ejecutadas al inicio:**
  1. Existencia y lectura no vacía del archivo.
  2. Validez sintáctica del JSON y presencia de la propiedad `productIds`.
  3. Cantidad exacta de 19 elementos.
  4. Tipo entero válido en cada posición (sin `null`, strings ni decimales).
  5. Rango estricto `[1, 19]`.
  6. Unicidad mediante `Set` (sin duplicados).

## 4. Perfil de carga obligatorio (`ramping-vus`)

Cuando `TEST_PROFILE=load`, el escenario `products_load_profile` utiliza el executor `ramping-vus` con `startVUs: 0` y tres etapas explícitas:

| Etapa | Configuración en `stages` | Comportamiento | Duración |
|---|---|---|---|
| **Ramp-up** | `{ duration: '100s', target: 100 }` | Incremento lineal de 0 a 100 VUs (1 VU/segundo). | 100 segundos (1m 40s) |
| **Carga sostenida** | `{ duration: '25m', target: 100 }` | Meseta constante con 100 VUs activos simultáneos. | 25 minutos (1500s) |
| **Ramp-down** | `{ duration: '100s', target: 0 }` | Reducción lineal de 100 a 0 VUs (1 VU/segundo). | 100 segundos (1m 40s) |

- **Duración total de etapas:** `100s + 1500s + 100s = 1700s` (**28 minutos y 20 segundos**), sin contar inicialización.
- **`gracefulRampDown`:** Configurado en `30s`. Si al reducir VUs (o al finalizar el escenario) todavía existe una iteración HTTP en curso, k6 le otorga hasta 30 segundos para completarse antes de interrumpirla; por ello, la duración real de pared puede superar ligeramente los `28m 20s` programados.

## 5. Startup delay aleatorio (una sola vez por VU)

Cada VU ejecuta una espera aleatoria uniforme entre **4 y 8 segundos** (`4 + Math.random() * 4`) antes de enviar su primera petición HTTP:

```javascript
let hasStarted = false;

export default function () {
  if (!hasStarted) {
    const delay = 4 + Math.random() * 4;
    startupDelaySeconds.add(delay);
    sleep(delay);
    hasStarted = true;
  }
  // Solicitud HTTP...
}
```

- **Por qué se aplica una sola vez:** En k6, las variables declaradas fuera de `export default function ()` pertenecen al ámbito privado de cada VU y persisten entre iteraciones de ese mismo VU. Al cambiar `hasStarted` a `true` tras el primer `sleep`, las iteraciones posteriores del mismo VU omiten el retardo.
- **Efecto en la distribución de solicitudes:**
  - Evita que los VUs recién creados disparen su primera petición exactamente en el mismo milisegundo (*thundering herd* / picos artificiales sincronizados).
  - Suaviza la entrada de tráfico real durante el ramp-up sin distorsionar la tasa máxima ni el throughput durante la meseta sostenida de 25 minutos.

## 6. Métricas recopiladas

### Latencia (`http_req_duration`)
Configurado con `summaryTrendStats: ['avg', 'min', 'med', 'p(50)', 'p(90)', 'p(95)', 'p(99)', 'max', 'count']` para capturar:
- `avg`, `p(50)`, `p(90)`, `p(95)`, `p(99)` y `max`.

### Carga
- `http_reqs` (total y `rate` en req/s).
- `iterations` (total y tasa).
- `vus` y `vus_max` (VUs activos y pico).
- `data_received` y `data_sent` (throughput de red).

### Calidad
- `http_req_failed` (porcentaje de solicitudes fallidas).
- `request_success_rate` (métrica personalizada: porcentaje de solicitudes con HTTP 200, JSON válido e ID coincidente).
- `http_errors` (contador mutuamente excluyente de respuestas con `status >= 400`).
- `connection_errors` (contador mutuamente excluyente de fallos de red/conexión con `status === 0`).
- `invalid_json_errors` (contador de respuestas HTTP 200 con cuerpo vacío o JSON inválido / no-objeto).
- `functional_validation_failures` (contador de respuestas HTTP 200 con JSON válido pero campos faltantes o `id` distinto al solicitado).
- `checks` (conteo y porcentaje de aserciones exitosas y fallidas).

> Los 4 contadores de error se inicializan en `0` durante `setup()` para garantizar su presencia explícita en el JSON exportado incluso cuando no ocurre ningún fallo.

## 7. Thresholds vs. SLA

El script **no define SLAs ficticios**. Los thresholds se activan únicamente si se configuran por variables de entorno:

- `P95_THRESHOLD_MS` -> agrega `p(95)<{valor}` a `http_req_duration`.
- `P99_THRESHOLD_MS` -> agrega `p(99)<{valor}` a `http_req_duration`.
- `ERROR_RATE_THRESHOLD` -> agrega `rate<{valor}` a `http_req_failed`.

Si una variable queda vacía, el criterio queda registrado como **PENDIENTE DE DEFINICIÓN** en el JSON exportado y en el reporte final. Cuando sí se configuran y alguno falla, k6 finaliza con código de salida distinto de cero (útil para CI/CD).

## 8. Ejecución segura y riesgo sobre servicios externos

`https://fakestoreapi.com` es un servicio público compartido de demostración. Ejecutar 100 VUs durante 28 minutos y 20 segundos sin autorización puede:
- Degradar el servicio para otros usuarios o disparar bloqueos/rate-limiting por IP.
- Generar resultados sesgados por límites de infraestructura ajena en lugar de la capacidad real de la aplicación.

**Controles implementados:**
1. Perfil por defecto: `TEST_PROFILE=smoke` (2 VUs por 15 segundos) para validación funcional del script.
2. Parametrización de entorno mediante `BASE_URL` para apuntar a un ambiente autorizado (staging/QA/mock local).
3. Bloqueo preventivo en el script: si `TEST_PROFILE=load` apunta a `fakestoreapi.com`, la ejecución se aborta salvo que se declare explícitamente `ALLOW_PUBLIC_LOAD=true`.
