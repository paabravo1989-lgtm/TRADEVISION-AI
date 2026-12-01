# Auditoría de motores open source e integración — TRADEVISION AI

Fecha de auditoría: 2026-12-01  
Repositorio destino: `paabravo1989-lgtm/TRADEVISION-AI`  
Rama de trabajo: `integration/audit-six-open-source-engines`  
Alcance: inspección documental inicial de README, licencia y manifiestos disponibles. No equivale todavía a auditoría de código, ejecución, seguridad ni benchmark.

## 1. Principios

- Los seis repositorios de terceros permanecen intactos. No se harán commits, forks ni cambios en sus ramas como parte de esta integración.
- TRADEVISION AI consume motores por procesos/adaptadores separados cuando sea viable; no se mezclan dependencias incompatibles en el entorno Python principal.
- No se activa trading real. La primera integración será lectura de datos, investigación, backtesting y paper trading.
- Cada resultado debe conservar motor, versión/commit, configuración, dataset, intervalo, costos y fecha de ejecución.
- Los resultados publicados por los proyectos upstream son afirmaciones de sus respectivos README, no benchmarks reproducidos por TRADEVISION.

## 2. Repositorios auditados

| Proyecto | Fuente | Licencia observada | Hallazgo documental |
|---|---|---|---|
| Freqtrade | https://github.com/freqtrade/freqtrade | GPL-3.0-only | Bot cripto con dry-run, backtesting, optimización, FreqAI y soporte de exchanges spot/futuros. README indica Python 3.12+; el pyproject inspeccionado declara Python >=3.12 y extras para ML/RL. |
| Jesse | https://github.com/jesse-ai/jesse | MIT | Framework Python para investigación, estrategias, backtesting, optimización, paper/live, ML, métricas, Monte Carlo y pruebas de significancia. |
| Hummingbot | https://github.com/hummingbot/hummingbot | Apache-2.0 | Framework de bots y conectores CEX/DEX. README recomienda instalación Conda/Miniconda, compilación de extensiones y CLI; documenta paper trading con conector simulado. |
| TensorTrade | https://github.com/tensortrade-org/tensortrade | Apache-2.0 | Framework composable de RL: entornos, observadores, action schemes, reward schemes y feeds. README indica Python 3.12+. Su documentación muestra costos de comisión relevantes y la necesidad de evaluar contra buy-and-hold. |
| LEAN | https://github.com/QuantConnect/Lean | Apache-2.0 | Motor algorítmico orientado a eventos, modular y multi-activo; CLI permite investigación, backtest y optimización local con Docker. El motor es principalmente .NET/C#, por lo que debe permanecer aislado del runtime Python. |
| FinRL (original) | https://github.com/AI4Finance-Foundation/FinRL | MIT | El README upstream lo posiciona como framework clásico educativo/investigación y dirige a FinRL-X para arquitectura moderna y producción. Requirements incluyen dependencias pesadas (Ray, Stable-Baselines3, TA-Lib, Selenium, etc.). |
| FinRL-X / FinRL-Trading (referencia adicional upstream) | https://github.com/AI4Finance-Foundation/FinRL-Trading | Apache-2.0 | El README de FinRL lo señala como evolución recomendada. Arquitectura modular weight-centric: datos, estrategia, backtest y ejecución; declara Python 3.11+ y ejecución paper/live vía Alpaca. Se evalúa como candidato adicional, no sustituye al FinRL solicitado. |

## 3. Matriz de decisión

| Motor | Uso propuesto | Prioridad | Modo de integración | Decisión |
|---|---|---:|---|---|
| LEAN | Backtesting de acciones/ETF y evaluación multi-activo | P1 | Proceso/CLI aislado, Docker; adaptador de resultados | Prototipar primero para acciones y benchmarks reproducibles |
| Jesse | Investigación de estrategias, optimización, métricas y paper | P1 | Servicio/CLI aislado; exportación de trades y métricas | Prototipar estrategias en paralelo al motor interno |
| Freqtrade | Investigación y simulación de estrategias cripto | P1 | Instancia independiente en dry-run; API/exportación normalizada | Integrar solo como servicio separado; revisión GPL obligatoria antes de distribuir |
| FinRL-X | Selección, asignación, timing y overlays de riesgo para acciones | P2 | Pipeline aislado, resultados en pesos de cartera | Evaluar frente a FinRL original por recomendación upstream |
| TensorTrade | Laboratorio de RL y entornos experimentales | P3 | Entorno aislado de entrenamiento | No poner en el camino crítico de señales ni producción |
| Hummingbot | Market making y arbitraje | P3 | Instancia independiente con paper connector | Posponer hasta que exista simulación de microestructura y riesgo operacional |

## 4. Riesgos y compatibilidad

### Python y dependencias

- El proyecto TRADEVISION declara Python >=3.11.
- Freqtrade inspeccionado declara Python >=3.12 y dependencias actuales de NumPy/Pandas; no instalarlo en el mismo entorno virtual que el core.
- TensorTrade inspeccionado documenta Python 3.12+ y entrenamiento con Ray/RLlib como opción recomendada.
- FinRL original tiene un requirements amplio y heterogéneo; su instalación conjunta con el core podría causar conflictos y consumo elevado.
- FinRL-X declara Python 3.11+ en su README y es candidato más razonable para evaluación, pero su instalación y tests aún no se han ejecutado.
- Jesse y Hummingbot requieren pruebas de instalación en entornos limpios antes de fijar versiones.
- LEAN debe ejecutarse mediante su entorno .NET/Docker/CLI separado, no como dependencia Python del core.
- El entorno local del usuario previamente reportado usa Python 3.14.5 y 16 GB RAM. No se presume compatibilidad efectiva solo por la etiqueta de versión: debe probarse en contenedores o entornos limpios.

### Licencias

- GPL-3.0 de Freqtrade: principal alerta. Mantenerlo como proceso/servicio independiente y revisar con asesoría legal las obligaciones exactas antes de distribuir una solución que lo incorpore o derive de él. La separación por proceso no constituye por sí sola una garantía legal.
- MIT y Apache-2.0 permiten reutilización bajo sus condiciones; conservar avisos de copyright, licencias y avisos aplicables. Apache-2.0 también contiene concesiones y condiciones de patentes.
- Este documento no es dictamen legal. Antes de redistribuir binarios, imágenes Docker o código derivado, conservar el texto de licencia y auditar avisos/notices y dependencias transitivas.

### Hardware y ejecución

- Con 16 GB RAM, no entrenar TensorTrade/FinRL y ejecutar Ollama/modelos simultáneamente como comportamiento predeterminado.
- Orquestador con ejecución secuencial y límites de memoria/CPU; jobs de entrenamiento manuales y cancelables.
- LEAN, Hummingbot y Freqtrade se mantienen fuera del proceso web principal.
- No usar ejecución en vivo, claves de exchange ni credenciales de broker en esta fase.

## 5. Arquitectura de integración propuesta

```
TRADEVISION UI / API
        |
Orquestador + registro de experimentos
        |
Contrato común de datos / resultados
        |
  +-----+---------+----------+----------+---------+
  |               |          |          |         |
LEAN adapter   Jesse      Freqtrade  FinRL-X  RL Lab
(backtest)    adapter     (dry-run)  adapter  TensorTrade
  |               |          |          |         |
  +---------------+----------+----------+---------+
                          |
                 Normalizador de resultados
                          |
       Risk checks + evaluación + paper ledger
                          |
                Supabase (persistencia)
                          |
               Ollama (explicación local)
```

El contrato común debe incluir como mínimo:

- `engine_id`, `engine_version`, `strategy_id`, `strategy_version`
- `asset_class`, `symbol`, `timeframe`, `currency`
- `dataset_id`, `data_vendor`, `period_start`, `period_end`
- `timestamp_decision`, `timestamp_execution`, `side`, `quantity`, `price`
- comisiones, spread/slippage, funding cuando aplique
- PnL bruto/neto, exposición, drawdown y métricas de riesgo
- `run_id`, configuración serializada, commit SHA y logs reproducibles

Los motores no deben compartir ni mutar directamente el ledger. Cada adaptador entrega resultados normalizados; TRADEVISION valida y registra.

## 6. Fases de implementación

### Fase A — Preparación (esta rama)

- Registrar hallazgos y riesgos.
- Definir el contrato de adaptadores y el registro de motores.
- No copiar código upstream todavía.

### Fase B — Pruebas de compatibilidad aisladas

- Construir Dockerfiles/entornos independientes y fijar commits upstream.
- Ejecutar smoke tests de instalación y ejemplo mínimo para LEAN, Jesse, Freqtrade y FinRL-X.
- Medir RAM, CPU, tiempo de arranque y duración de backtest con un dataset pequeño.
- Documentar fallos y dependencias opcionales.

### Fase C — Primeros adaptadores

- Priorizar LEAN y Jesse para backtesting de acciones/ETF.
- Integrar Freqtrade como motor cripto externo en dry-run, sujeto a revisión GPL.
- Importar operaciones y métricas mediante contrato común.
- Agregar tests de contrato y reproducibilidad.

### Fase D — Investigación IA y ejecución especializada

- Evaluar FinRL-X antes de desplegar FinRL original.
- Mantener TensorTrade como laboratorio de RL aislado.
- Hummingbot queda para una fase posterior con simulación de spread, profundidad, fills parciales, inventario y riesgo de exchange.

### Criterios de aceptación

- Los repositorios originales no reciben cambios.
- El core instala y ejecuta sus tests sin depender de motores externos.
- Cada motor externo tiene entorno fijado, versión registrada y smoke test.
- Resultados se normalizan y persisten sin pérdida de moneda, timestamps ni costos.
- No se habilitan órdenes reales ni se almacenan API keys de trading.
- Ninguna estrategia se declara rentable sin validación out-of-sample, costos realistas, benchmarks y pruebas de robustez.

## 7. Lo que todavía NO está verificado

Esta auditoría es documental inicial. Aún no se han:
- clonado los seis proyectos en un entorno de ejecución;
- ejecutado sus suites de pruebas o benchmarks;
- revisado todas sus dependencias transitivas ni licencias de terceros;
- auditado sus APIs internas o estabilidad de interfaces;
- integrado adaptadores funcionales en TRADEVISION AI;
- validado resultados financieros de manera independiente.

Por tanto, las prioridades son decisiones de arquitectura provisionales, no una afirmación de compatibilidad o rendimiento ya demostrado.
