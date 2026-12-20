import http from 'k6/http';
import { check, sleep } from 'k6';
import { SharedArray } from 'k6/data';
import { Counter, Rate, Trend } from 'k6/metrics';

/**
 * Carga y valida el dataset externo una sola vez en memoria compartida (SharedArray).
 * Todos los VUs leen de esta estructura sin duplicar el archivo en memoria.
 */
const DATASET_PATH = __ENV.DATASET_PATH || '../data/product-ids.json';
const EXPECTED_COUNT = 19;
const MIN_ID = 1;
const MAX_ID = 19;

const productIds = new SharedArray('productIds', function () {
  let rawContent;
  try {
    rawContent = open(DATASET_PATH);
  } catch (err) {
    throw new Error(`No se pudo leer el archivo de dataset '${DATASET_PATH}': ${err.message}`);
  }

  if (!rawContent || rawContent.trim().length === 0) {
    throw new Error(`El archivo de dataset '${DATASET_PATH}' está vacío.`);
  }

  let parsed;
  try {
    parsed = JSON.parse(rawContent);
  } catch (err) {
    throw new Error(`JSON inválido en '${DATASET_PATH}': ${err.message}`);
  }

  if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed) || !Array.isArray(parsed.productIds)) {
    throw new Error(`El archivo '${DATASET_PATH}' debe contener un arreglo 'productIds'.`);
  }

  const ids = parsed.productIds;
  if (ids.length !== EXPECTED_COUNT) {
    throw new Error(
      `Cantidad de IDs inválida: se esperaban ${EXPECTED_COUNT}, se encontraron ${ids.length}.`
    );
  }

  const seen = new Set();
  for (let i = 0; i < ids.length; i += 1) {
    const id = ids[i];
    if (typeof id !== 'number' || !Number.isInteger(id)) {
      throw new Error(`Valor inválido en índice ${i}: '${id}' no es un entero.`);
    }
    if (id < MIN_ID || id > MAX_ID) {
      throw new Error(`ID fuera de rango en índice ${i}: ${id} (permitido: ${MIN_ID}-${MAX_ID}).`);
    }
    if (seen.has(id)) {
      throw new Error(`ID duplicado encontrado en dataset: ${id}.`);
    }
    seen.add(id);
  }

  return ids;
});

// Parametrización de entorno
const BASE_URL = (__ENV.BASE_URL || 'https://fakestoreapi.com').replace(/\/+$/, '');
const TEST_PROFILE = (__ENV.TEST_PROFILE || 'smoke').toLowerCase();
const ALLOW_PUBLIC_LOAD = __ENV.ALLOW_PUBLIC_LOAD === 'true';

// Salvaguarda para evitar carga masiva accidental sobre infraestructura pública sin autorización
if (
  TEST_PROFILE === 'load' &&
  BASE_URL.includes('fakestoreapi.com') &&
  !ALLOW_PUBLIC_LOAD
) {
  throw new Error(
    'Ejecución bloqueada por seguridad: el perfil "load" (100 VUs / 28m20s) no debe ejecutarse ' +
      'contra fakestoreapi.com sin autorización explícita. Usa TEST_PROFILE=smoke, apunta BASE_URL ' +
      'a un entorno autorizado, o define ALLOW_PUBLIC_LOAD=true bajo tu responsabilidad.'
  );
}

if (TEST_PROFILE !== 'smoke' && TEST_PROFILE !== 'load') {
  throw new Error(`TEST_PROFILE inválido: '${TEST_PROFILE}'. Valores válidos: 'smoke' | 'load'.`);
}

// Métricas personalizadas (mutuamente excluyentes para errores y trazabilidad de startup delay)
const requestSuccessRate = new Rate('request_success_rate');
const httpErrors = new Counter('http_errors');
const connectionErrors = new Counter('connection_errors');
const invalidJsonErrors = new Counter('invalid_json_errors');
const functionalValidationFailures = new Counter('functional_validation_failures');
const startupDelaySeconds = new Trend('startup_delay_seconds');

/**
 * Construye el objeto de thresholds únicamente con las variables de entorno definidas.
 * No se inventan SLAs que no hayan sido especificados.
 */
function buildThresholds() {
  const thresholds = {};
  const configured = {};

  if (__ENV.P95_THRESHOLD_MS && __ENV.P95_THRESHOLD_MS.trim() !== '') {
    const p95 = Number(__ENV.P95_THRESHOLD_MS);
    if (Number.isNaN(p95) || p95 <= 0) {
      throw new Error(`P95_THRESHOLD_MS inválido: '${__ENV.P95_THRESHOLD_MS}'`);
    }
    thresholds.http_req_duration = thresholds.http_req_duration || [];
    thresholds.http_req_duration.push(`p(95)<${p95}`);
    configured.P95_THRESHOLD_MS = p95;
  }

  if (__ENV.P99_THRESHOLD_MS && __ENV.P99_THRESHOLD_MS.trim() !== '') {
    const p99 = Number(__ENV.P99_THRESHOLD_MS);
    if (Number.isNaN(p99) || p99 <= 0) {
      throw new Error(`P99_THRESHOLD_MS inválido: '${__ENV.P99_THRESHOLD_MS}'`);
    }
    thresholds.http_req_duration = thresholds.http_req_duration || [];
    thresholds.http_req_duration.push(`p(99)<${p99}`);
    configured.P99_THRESHOLD_MS = p99;
  }

  if (__ENV.ERROR_RATE_THRESHOLD && __ENV.ERROR_RATE_THRESHOLD.trim() !== '') {
    const errRate = Number(__ENV.ERROR_RATE_THRESHOLD);
    if (Number.isNaN(errRate) || errRate < 0 || errRate > 1) {
      throw new Error(
        `ERROR_RATE_THRESHOLD inválido: '${__ENV.ERROR_RATE_THRESHOLD}' (debe estar entre 0 y 1)`
      );
    }
    thresholds.http_req_failed = [`rate<${errRate}`];
    configured.ERROR_RATE_THRESHOLD = errRate;
  }

  return { thresholds, configured };
}

const { thresholds: dynamicThresholds, configured: configuredThresholds } = buildThresholds();

// Perfiles de carga
const scenarios =
  TEST_PROFILE === 'load'
    ? {
        products_load_profile: {
          executor: 'ramping-vus',
          startVUs: 0,
          stages: [
            // Etapa 1: Ramp-up de 0 a 100 VUs a razón de 1 VU/segundo (100s)
            { duration: '100s', target: 100 },
            // Etapa 2: Carga sostenida de 100 VUs durante 25 minutos (1500s)
            { duration: '25m', target: 100 },
            // Etapa 3: Ramp-down de 100 a 0 VUs a razón de 1 VU/segundo (100s)
            { duration: '100s', target: 0 },
          ],
          gracefulRampDown: '30s',
        },
      }
    : {
        // Smoke test controlado: 2 VUs x 2 iteraciones = 4 peticiones totales.
        // Permite validar múltiples iteraciones por VU y confirmar que startup delay
        // ocurre exactamente una vez por VU sin generar tráfico innecesario.
        products_smoke_test: {
          executor: 'per-vu-iterations',
          vus: 2,
          iterations: 2,
          maxDuration: '60s',
        },
      };

export const options = {
  scenarios,
  thresholds: dynamicThresholds,
  // Garantiza cálculo de avg, p50, p90, p95, p99 y max en métricas Trend
  summaryTrendStats: ['avg', 'min', 'med', 'p(50)', 'p(90)', 'p(95)', 'p(99)', 'max', 'count'],
  userAgent: 'k6-performance-challenge-04/1.0',
};

// Variable de estado por VU: en k6 cada VU posee su propio contexto JS aislado.
// Permite ejecutar el startup delay exactamente una vez por usuario virtual.
let hasStarted = false;

/**
 * Inicializa contadores de error en 0 para que siempre aparezcan en el resumen JSON de k6,
 * incluso cuando la ejecución finaliza sin errores.
 */
export function setup() {
  httpErrors.add(0);
  connectionErrors.add(0);
  invalidJsonErrors.add(0);
  functionalValidationFailures.add(0);
  return { initializedAt: new Date().toISOString() };
}

export default function () {
  if (!hasStarted) {
    const delay = 4 + Math.random() * 4; // Aleatorio uniforme en [4, 8) segundos
    startupDelaySeconds.add(delay);
    sleep(delay);
    hasStarted = true;
  }

  // 1. Seleccionar un ID del dataset externo
  const productId = productIds[Math.floor(Math.random() * productIds.length)];

  // 2. Construir la URL
  const url = `${BASE_URL}/products/${productId}`;

  // 3. Realizar petición GET
  const res = http.get(url, {
    tags: {
      endpoint: 'get_product_by_id',
      profile: TEST_PROFILE,
    },
    timeout: '15s',
  });

  // Clasificación mutuamente excluyente de errores para evitar doble conteo:
  // 1) connection_errors: fallo de red / timeout / DNS (status === 0 o error_code !== 0)
  // 2) http_errors: respuesta HTTP de error recibida del servidor (status >= 400)
  // 3) invalid_json_errors: status 200 pero cuerpo vacío o JSON inválido / no-objeto
  // 4) functional_validation_failures: status 200 y JSON válido, pero campos faltantes o ID distinto
  const isConnectionError = res.status === 0;
  let parsedBody = null;
  let isJsonValid = false;

  if (isConnectionError) {
    connectionErrors.add(1);
  } else if (res.status >= 400) {
    httpErrors.add(1);
  } else if (res.status === 200) {
    if (res.body) {
      try {
        const candidate = res.json();
        if (candidate !== null && typeof candidate === 'object' && !Array.isArray(candidate)) {
          parsedBody = candidate;
          isJsonValid = true;
        }
      } catch (_) {
        parsedBody = null;
      }
    }
    if (!isJsonValid) {
      invalidJsonErrors.add(1);
    }
  }

  const hasRequiredFields =
    isJsonValid &&
    Object.prototype.hasOwnProperty.call(parsedBody, 'id') &&
    Object.prototype.hasOwnProperty.call(parsedBody, 'title') &&
    Object.prototype.hasOwnProperty.call(parsedBody, 'price');
  const idMatches = isJsonValid && Number(parsedBody.id) === productId;

  if (res.status === 200 && isJsonValid && (!hasRequiredFields || !idMatches)) {
    functionalValidationFailures.add(1);
  }

  // 4, 5 y 6. Validar status code, formato esperado e ID retornado
  const checksPassed = check(res, {
    'status es 200': (r) => r.status === 200,
    'respuesta es JSON válido': () => isJsonValid,
    'contiene campos obligatorios (id, title, price)': () => hasRequiredFields,
    'el ID retornado coincide con el solicitado': () => idMatches,
  });

  // 7. Registrar métrica de éxito global de la solicitud
  requestSuccessRate.add(checksPassed);
}

/**
 * Exporta el resumen completo en JSON con metadatos de configuración para trazabilidad
 * y generación posterior de reportes/gráficas.
 */
export function handleSummary(data) {
  const outputPath = __ENV.SUMMARY_OUTPUT || `results/summary-${TEST_PROFILE}.json`;

  const enrichedSummary = {
    metadata: {
      generatedAt: new Date().toISOString(),
      profile: TEST_PROFILE,
      executor: TEST_PROFILE === 'load' ? 'ramping-vus' : 'per-vu-iterations',
      smokeConfig: TEST_PROFILE === 'smoke' ? { vus: 2, iterationsPerVU: 2, expectedTotalIterations: 4 } : null,
      loadProfileSpec: {
        rampUp: '0 -> 100 VUs en 100s (1 VU/s)',
        sustained: '100 VUs durante 25m (1500s)',
        rampDown: '100 -> 0 VUs en 100s (1 VU/s)',
        scheduledDuration: '28m20s (1700s)',
        gracefulRampDown: '30s',
      },
      baseUrl: BASE_URL,
      datasetPath: DATASET_PATH,
      datasetSize: productIds.length,
      configuredThresholds,
      pendingSlaCriteria: {
        P95_THRESHOLD_MS: configuredThresholds.P95_THRESHOLD_MS === undefined ? 'PENDIENTE DE DEFINICIÓN' : 'CONFIGURADO',
        P99_THRESHOLD_MS: configuredThresholds.P99_THRESHOLD_MS === undefined ? 'PENDIENTE DE DEFINICIÓN' : 'CONFIGURADO',
        ERROR_RATE_THRESHOLD: configuredThresholds.ERROR_RATE_THRESHOLD === undefined ? 'PENDIENTE DE DEFINICIÓN' : 'CONFIGURADO',
      },
    },
    k6Summary: data,
  };

  return {
    [outputPath]: JSON.stringify(enrichedSummary, null, 2),
  };
}
