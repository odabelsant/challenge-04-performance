#!/usr/bin/env python3
"""
Generador de reportes y gráficas de rendimiento a partir de resultados reales de Grafana k6.

Características:
- Lee el JSON exportado por `handleSummary` en `scripts/products-load-test.js`.
- No inventa datos ni genera gráficas cuando no existe una ejecución real.
- Genera gráficas SVG nativas (sin dependencias externas) y PNG opcionales si `matplotlib` está disponible.
- Produce el reporte técnico en `docs/performance-report.md` con las 15 secciones requeridas,
  diferenciando métricas observadas, thresholds configurados y criterios pendientes de definición.
"""

from __future__ import annotations

import argparse
import html
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Genera reporte técnico y gráficas reales desde un resumen JSON de k6."
    )
    parser.add_argument(
        "--summary",
        type=Path,
        default=Path("results/summary-load.json"),
        help="Ruta al archivo JSON exportado por k6 (por defecto: results/summary-load.json).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("docs/performance-report.md"),
        help="Ruta del reporte Markdown de salida (por defecto: docs/performance-report.md).",
    )
    parser.add_argument(
        "--charts-dir",
        type=Path,
        default=Path("results"),
        help="Directorio donde se guardarán las gráficas generadas (por defecto: results).",
    )
    return parser.parse_args()


def get_metric_values(metrics: dict[str, Any], name: str) -> dict[str, Any]:
    metric = metrics.get(name, {})
    if isinstance(metric, dict) and "values" in metric:
        return metric["values"]
    return metric if isinstance(metric, dict) else {}


def fmt_num(value: Any, decimals: int = 2, suffix: str = "") -> str:
    if value is None:
        return "N/D"
    try:
        return f"{float(value):.{decimals}f}{suffix}"
    except (TypeError, ValueError):
        return "N/D"


def render_svg_bar_chart(
    title: str,
    subtitle: str,
    items: list[tuple[str, float, str]],
    output_path: Path,
    unit: str = "",
) -> None:
    """Genera una gráfica de barras horizontal/vertical en SVG usando solo librería estándar."""
    width = 760
    height = 400
    margin_left = 70
    margin_right = 30
    margin_top = 70
    margin_bottom = 65
    plot_w = width - margin_left - margin_right
    plot_h = height - margin_top - margin_bottom

    max_val = max((val for _, val, _ in items), default=0.0)
    if max_val <= 0:
        max_val = 1.0

    bar_count = max(len(items), 1)
    slot_w = plot_w / bar_count
    bar_w = min(64.0, slot_w * 0.58)

    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        f'<text x="{margin_left}" y="30" font-family="Arial, sans-serif" font-size="18" font-weight="bold" fill="#111827">{html.escape(title)}</text>',
        f'<text x="{margin_left}" y="50" font-family="Arial, sans-serif" font-size="12" fill="#4b5563">{html.escape(subtitle)}</text>',
        f'<line x1="{margin_left}" y1="{margin_top}" x2="{margin_left}" y2="{margin_top + plot_h}" stroke="#9ca3af" stroke-width="1"/>',
        f'<line x1="{margin_left}" y1="{margin_top + plot_h}" x2="{margin_left + plot_w}" y2="{margin_top + plot_h}" stroke="#9ca3af" stroke-width="1"/>',
    ]

    for idx in range(5):
        frac = idx / 4
        y_pos = margin_top + plot_h - (frac * plot_h)
        tick_val = max_val * frac
        lines.append(
            f'<line x1="{margin_left}" y1="{y_pos:.1f}" x2="{margin_left + plot_w}" y2="{y_pos:.1f}" stroke="#e5e7eb" stroke-width="1"/>'
        )
        lines.append(
            f'<text x="{margin_left - 8}" y="{y_pos + 4:.1f}" text-anchor="end" font-family="Arial, sans-serif" font-size="11" fill="#6b7280">{tick_val:.1f}</text>'
        )

    for i, (label, val, color) in enumerate(items):
        bar_h = (val / max_val) * plot_h if max_val > 0 else 0.0
        x_pos = margin_left + i * slot_w + (slot_w - bar_w) / 2
        y_pos = margin_top + plot_h - bar_h
        lines.append(
            f'<rect x="{x_pos:.1f}" y="{y_pos:.1f}" width="{bar_w:.1f}" height="{bar_h:.1f}" rx="4" fill="{color}"/>'
        )
        lines.append(
            f'<text x="{x_pos + bar_w / 2:.1f}" y="{y_pos - 6:.1f}" text-anchor="middle" font-family="Arial, sans-serif" font-size="11" font-weight="bold" fill="#111827">{val:.2f}{unit}</text>'
        )
        lines.append(
            f'<text x="{x_pos + bar_w / 2:.1f}" y="{margin_top + plot_h + 20}" text-anchor="middle" font-family="Arial, sans-serif" font-size="12" fill="#374151">{html.escape(label)}</text>'
        )

    lines.append("</svg>")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(lines), encoding="utf-8")


def try_render_png_charts(
    charts_dir: Path,
    latency_items: list[tuple[str, float, str]],
    quality_items: list[tuple[str, float, str]],
) -> list[Path]:
    """Genera gráficas PNG adicionales si matplotlib está instalado."""
    try:
        import matplotlib.pyplot as plt  # type: ignore
    except ImportError:
        return []

    generated: list[Path] = []

    fig, ax = plt.subplots(figsize=(8, 4.5))
    labels = [x[0] for x in latency_items]
    values = [x[1] for x in latency_items]
    colors = [x[2] for x in latency_items]
    bars = ax.bar(labels, values, color=colors)
    ax.set_title("Distribución de Latencia HTTP (ms)")
    ax.set_ylabel("Milisegundos (ms)")
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    for bar, val in zip(bars, values):
        ax.text(bar.get_x() + bar.get_width() / 2, val, f"{val:.2f}", ha="center", va="bottom", fontsize=9)
    png_latency = charts_dir / "latency-percentiles.png"
    fig.tight_layout()
    fig.savefig(png_latency, dpi=150)
    plt.close(fig)
    generated.append(png_latency)

    fig, ax = plt.subplots(figsize=(7, 4))
    q_labels = [x[0] for x in quality_items]
    q_values = [x[1] for x in quality_items]
    q_colors = [x[2] for x in quality_items]
    bars = ax.bar(q_labels, q_values, color=q_colors)
    ax.set_title("Indicadores de Calidad y Errores (%)")
    ax.set_ylabel("Porcentaje (%)")
    ax.set_ylim(0, 105)
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    for bar, val in zip(bars, q_values):
        ax.text(bar.get_x() + bar.get_width() / 2, val, f"{val:.2f}%", ha="center", va="bottom", fontsize=9)
    png_quality = charts_dir / "quality-summary.png"
    fig.tight_layout()
    fig.savefig(png_quality, dpi=150)
    plt.close(fig)
    generated.append(png_quality)

    return generated


def build_report_markdown(
    summary_path: Path,
    metadata: dict[str, Any],
    k6_data: dict[str, Any],
    chart_paths: list[Path],
) -> str:
    metrics = k6_data.get("metrics", {})
    dur = get_metric_values(metrics, "http_req_duration")
    reqs = get_metric_values(metrics, "http_reqs")
    iters = get_metric_values(metrics, "iterations")
    vus_max = get_metric_values(metrics, "vus_max")
    vus = get_metric_values(metrics, "vus")
    failed = get_metric_values(metrics, "http_req_failed")
    checks = get_metric_values(metrics, "checks")
    data_rx = get_metric_values(metrics, "data_received")
    data_tx = get_metric_values(metrics, "data_sent")
    req_success = get_metric_values(metrics, "request_success_rate")
    http_err = get_metric_values(metrics, "http_errors")
    conn_err = get_metric_values(metrics, "connection_errors")
    json_err = get_metric_values(metrics, "invalid_json_errors")
    func_err = get_metric_values(metrics, "functional_validation_failures")
    startup = get_metric_values(metrics, "startup_delay_seconds")

    p50 = dur.get("p(50)", dur.get("med"))
    total_reqs = reqs.get("count", 0)
    rps = reqs.get("rate", 0.0)
    total_iters = iters.get("count", 0)
    max_vus = vus_max.get("max", vus_max.get("value", vus.get("max")))

    # En k6, http_req_failed.passes cuenta solicitudes FALLIDAS y fails cuenta solicitudes EXITOSAS.
    fail_rate = failed.get("rate")
    if fail_rate is None and failed.get("passes") is not None and failed.get("fails") is not None:
        total_f = failed["passes"] + failed["fails"]
        fail_rate = (failed["passes"] / total_f) if total_f else 0.0
    fail_pct = (float(fail_rate) * 100.0) if fail_rate is not None else None
    success_pct = (
        float(req_success["rate"]) * 100.0
        if req_success.get("rate") is not None
        else (100.0 - fail_pct if fail_pct is not None else None)
    )

    checks_pass = checks.get("passes", 0)
    checks_fail = checks.get("fails", 0)
    checks_total = checks_pass + checks_fail
    checks_rate = (checks_pass / checks_total * 100.0) if checks_total else None

    configured_thresholds = metadata.get("configuredThresholds", {})
    pending_sla = metadata.get("pendingSlaCriteria", {})
    profile = metadata.get("profile", "desconocido")
    base_url = metadata.get("baseUrl", "N/D")
    generated_at = metadata.get("generatedAt", datetime.now(timezone.utc).isoformat())

    charts_md = "\n".join(f"- `{p.as_posix()}`" for p in chart_paths) if chart_paths else "- No se generaron gráficas."

    thresholds_rows = []
    for key in ("P95_THRESHOLD_MS", "P99_THRESHOLD_MS", "ERROR_RATE_THRESHOLD"):
        if key in configured_thresholds:
            thresholds_rows.append(f"| `{key}` | Configurado | `{configured_thresholds[key]}` |")
        else:
            status = pending_sla.get(key, "PENDIENTE DE DEFINICIÓN")
            thresholds_rows.append(f"| `{key}` | {status} | No definido |")
    thresholds_table = "\n".join(thresholds_rows)

    is_smoke = profile == "smoke"
    scope_banner = (
        "> **ALCANCE:** Estos resultados corresponden exclusivamente al **smoke test controlado** "
        "(2 VUs × 2 iteraciones = 4 solicitudes). **NO representan ni deben extrapolarse** al perfil "
        "de carga completa (100 VUs durante 25 minutos)."
        if is_smoke
        else "> **ALCANCE:** Resultados generados a partir del perfil `load` ejecutado contra el entorno configurado."
    )

    return f"""# Reporte Técnico de Performance

> Generado automáticamente el `{datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")}` a partir de datos reales en `{summary_path.as_posix()}`.

{scope_banner}

## 1. Objetivo

Evaluar el comportamiento de latencia, throughput, estabilidad y tasa de errores del endpoint `GET /products/{{ID}}` bajo el perfil `{profile}`, utilizando datos externos reproducibles y métricas nativas de Grafana k6.

## 2. Servicio evaluado

- **URL base ejecutada:** `{base_url}`
- **Endpoint:** `GET /products/{{ID}}`
- **Perfil ejecutado:** `{profile}` (`{metadata.get("executor", "N/D")}`)
- **Fecha de ejecución registrada:** `{generated_at}`

## 3. Herramienta y versión

- **Motor de carga:** Grafana k6 (resumen JSON exportado vía `handleSummary`).
- **Procesamiento de reporte:** `scripts/generate-report.py` (Python {sys.version.split()[0]}, solo librería estándar; SVG nativo sin dependencias externas obligatorias).

## 4. Configuración del entorno

- **Archivo de resumen fuente:** `{summary_path.as_posix()}`
- **Thresholds configurados vs. criterios pendientes:**

| Variable de entorno | Estado | Valor |
|---|---|---|
{thresholds_table}

## 5. Dataset

- **Archivo:** `{metadata.get("datasetPath", "../data/product-ids.json")}`
- **Cantidad de IDs cargados:** `{metadata.get("datasetSize", 19)}` (enteros únicos del 1 al 19 mediante `SharedArray`).

## 6. Perfil de carga

### A. Perfil ejecutado en este reporte (`{profile}`)
- **Executor:** `{metadata.get("executor", "N/D")}`
- **VUs máximos observados:** `{fmt_num(max_vus, 0)}`
- **Startup delay (`startup_delay_seconds`):** `{int(startup.get("count", 0))}` registros (min `{fmt_num(startup.get("min"), 2, " s")}`, avg `{fmt_num(startup.get("avg"), 2, " s")}`, max `{fmt_num(startup.get("max"), 2, " s")}`).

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
| Carga | Total de solicitudes (`http_reqs`) | {int(total_reqs)} |
| Carga | Requests per second (`http_reqs.rate`) | {fmt_num(rps, 2, " req/s")} |
| Carga | Iteraciones (`iterations`) | {int(total_iters)} |
| Carga | VUs máximos (`vus_max`) | {fmt_num(max_vus, 0)} |
| Startup | Registros `startup_delay_seconds` | {int(startup.get("count", 0))} (esperado = VUs iniciados) |
| Carga | Datos recibidos (`data_received`) | {fmt_num(data_rx.get("count", 0) / 1024.0, 2, " KB")} |
| Carga | Datos enviados (`data_sent`) | {fmt_num(data_tx.get("count", 0) / 1024.0, 2, " KB")} |
| Calidad | Solicitudes exitosas (`request_success_rate`) | {fmt_num(success_pct, 2, "%")} |
| Calidad | Tasa de error HTTP (`http_req_failed`) | {fmt_num(fail_pct, 2, "%")} |
| Calidad | Errores HTTP (`status >= 400`) | {int(http_err.get("count", 0))} |
| Calidad | Errores de conexión (`status === 0`) | {int(conn_err.get("count", 0))} |
| Calidad | Errores JSON inválido (`invalid_json_errors`) | {int(json_err.get("count", 0))} |
| Calidad | Fallos funcionales (`functional_validation_failures`) | {int(func_err.get("count", 0))} |
| Calidad | Checks exitosos / fallidos | {checks_pass} exitosos / {checks_fail} fallidos ({fmt_num(checks_rate, 2, "%")}) |

### Gráficas generadas con datos reales

{charts_md}

## 8. Análisis de latencia

| Estadístico | Valor observado (`http_req_duration`) |
|---|---|
| Average (`avg`) | {fmt_num(dur.get("avg"), 2, " ms")} |
| Mediana / p50 (`p(50)`) | {fmt_num(p50, 2, " ms")} |
| p90 (`p(90)`) | {fmt_num(dur.get("p(90)"), 2, " ms")} |
| p95 (`p(95)`) | {fmt_num(dur.get("p(95)"), 2, " ms")} |
| p99 (`p(99)`) | {fmt_num(dur.get("p(99)"), 2, " ms")} |
| Máximo (`max`) | {fmt_num(dur.get("max"), 2, " ms")} |

## 9. Análisis de throughput

- **Tasa promedio de solicitudes:** {fmt_num(rps, 2, " req/s")} sobre {int(total_reqs)} peticiones totales.
- **Tráfico transferido:** {fmt_num(data_rx.get("count", 0) / 1024.0, 2, " KB")} recibidos y {fmt_num(data_tx.get("count", 0) / 1024.0, 2, " KB")} enviados.

## 10. Tasa de errores

- **Errores de conexión (`status === 0`):** {int(conn_err.get("count", 0))}
- **Errores HTTP (`status >= 400`):** {int(http_err.get("count", 0))}
- **JSON inválido en HTTP 200:** {int(json_err.get("count", 0))}
- **Fallos de validación funcional (campos o ID):** {int(func_err.get("count", 0))}
- **Tasa `http_req_failed`:** {fmt_num(fail_pct, 2, "%")}

## 11. Comportamiento durante la carga sostenida

- {"**PENDIENTE DE EJECUCIÓN.** El smoke test actual solo verifica conectividad y contrato con 2 VUs y 2 iteraciones por VU; la estabilidad de 25 minutos con 100 VUs requiere un entorno autorizado." if is_smoke else "Evaluado con los datos agregados del perfil `load`. Complementar con `--out json=...` para análisis temporal minuto a minuto."}

## 12. Posibles cuellos de botella

- Con solo 4 solicitudes en modo `smoke`, no es válido inferir cuellos de botella de saturación ni de concurrencia. La brecha `p(50)` vs `p(95)`/`p(99)` debe evaluarse durante la meseta de 100 VUs en un entorno autorizado.

## 13. Limitaciones

- `https://fakestoreapi.com` es un servicio público de terceros; no se ejecuta carga sostenida de 100 VUs sin autorización explícita.
- No se declara cumplimiento de SLA mientras `P95_THRESHOLD_MS`, `P99_THRESHOLD_MS` y `ERROR_RATE_THRESHOLD` permanezcan pendientes de definición.

## 14. Recomendaciones

- Definir thresholds formales (`P95_THRESHOLD_MS`, `P99_THRESHOLD_MS`, `ERROR_RATE_THRESHOLD`) antes de integrar como gate de CI/CD.
- Ejecutar `TEST_PROFILE=load` únicamente contra un entorno autorizado con telemetría de servidor (CPU, memoria, conexiones activas, tasa de errores).

## 15. Conclusión

- Los valores mostrados provienen exactamente de `{summary_path.as_posix()}` sin extrapolación ni datos ficticios.
"""


def main() -> int:
    args = parse_args()
    if not args.summary.exists():
        print(
            f"[INFO] No se encontró el archivo de resultados reales '{args.summary}'.\n"
            "No se generarán gráficas ni métricas ficticias. "
            "Ejecuta primero k6 (smoke o load) para generar el resumen JSON.",
            file=sys.stderr,
        )
        return 1

    try:
        payload = json.loads(args.summary.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        print(f"[ERROR] El archivo '{args.summary}' no es un JSON válido: {exc}", file=sys.stderr)
        return 2

    metadata = payload.get("metadata", {})
    k6_data = payload.get("k6Summary", payload)
    metrics = k6_data.get("metrics", {})
    if not metrics:
        print(f"[ERROR] El archivo '{args.summary}' no contiene sección 'metrics' de k6.", file=sys.stderr)
        return 2

    dur = get_metric_values(metrics, "http_req_duration")
    latency_items = [
        ("avg", float(dur.get("avg") or 0.0), "#3b82f6"),
        ("p50", float(dur.get("p(50)", dur.get("med")) or 0.0), "#2563eb"),
        ("p90", float(dur.get("p(90)") or 0.0), "#f59e0b"),
        ("p95", float(dur.get("p(95)") or 0.0), "#f97316"),
        ("p99", float(dur.get("p(99)") or 0.0), "#ef4444"),
        ("max", float(dur.get("max") or 0.0), "#991b1b"),
    ]

    failed = get_metric_values(metrics, "http_req_failed")
    req_success = get_metric_values(metrics, "request_success_rate")
    checks = get_metric_values(metrics, "checks")

    fail_pct = float(failed.get("rate") or 0.0) * 100.0
    success_pct = (
        float(req_success["rate"]) * 100.0
        if req_success.get("rate") is not None
        else max(0.0, 100.0 - fail_pct)
    )
    checks_pass = checks.get("passes", 0)
    checks_fail = checks.get("fails", 0)
    checks_pct = (checks_pass / (checks_pass + checks_fail) * 100.0) if (checks_pass + checks_fail) else 0.0

    quality_items = [
        ("Éxito (%)", success_pct, "#10b981"),
        ("Checks OK (%)", checks_pct, "#059669"),
        ("Error HTTP (%)", fail_pct, "#ef4444"),
    ]

    svg_latency = args.charts_dir / "latency-percentiles.svg"
    svg_quality = args.charts_dir / "quality-summary.svg"

    render_svg_bar_chart(
        title="Distribución de Latencia HTTP (ms)",
        subtitle=f"Fuente: {args.summary.as_posix()} | Perfil: {metadata.get('profile', 'N/D')}",
        items=latency_items,
        output_path=svg_latency,
        unit=" ms",
    )
    render_svg_bar_chart(
        title="Indicadores de Calidad y Errores (%)",
        subtitle=f"Fuente: {args.summary.as_posix()} | Perfil: {metadata.get('profile', 'N/D')}",
        items=quality_items,
        output_path=svg_quality,
        unit="%",
    )

    generated_charts = [svg_latency, svg_quality]
    generated_charts.extend(try_render_png_charts(args.charts_dir, latency_items, quality_items))

    report_md = build_report_markdown(args.summary, metadata, k6_data, generated_charts)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report_md, encoding="utf-8")

    print(f"[OK] Reporte generado en: {args.output}")
    for chart in generated_charts:
        print(f"[OK] Gráfica generada en: {chart}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
