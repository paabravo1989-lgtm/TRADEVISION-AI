# TRADEVISION AI

Plataforma independiente de inteligencia de mercado, análisis cuantitativo, backtesting y paper trading para acciones, ETFs y criptoactivos.

> Estado: MVP en construcción. Solo simulación; no conecta brokers ni envía órdenes reales.

## Arquitectura

- **Market data:** proveedores para acciones/ETFs y cripto; normalización OHLCV.
- **Technical engine:** EMA 50/200, RSI, MACD, volumen relativo, ADX y ATR.
- **Signal engine:** LONG, SHORT o WAIT con reglas explícitas y motivos.
- **ML layer:** XGBoost/LightGBM para estimar resultados netos de costos; entrenamiento walk-forward.
- **Risk engine:** sizing por riesgo monetario, stops por ATR/estructura, límites diarios.
- **Backtesting:** comisiones, slippage, funding cuando corresponda y prevención de look-ahead.
- **AI assistant:** Ollama local (Qwen3 4B) para explicación y síntesis; no genera precios ni sustituye controles.
- **Paper trading:** ledger auditable y persistencia prevista en Supabase.
- **Dashboard/API:** visualización y servicios locales.

## Principios

1. No prometer rentabilidad ni 3% diario.
2. No habilitar trading real en el MVP.
3. Medir rendimiento neto de costos y drawdown.
4. Separar entrenamiento, validación y prueba cronológicamente.
5. Validar con walk-forward antes de considerar cualquier despliegue.
6. Mantener este repositorio independiente de SAP, CONIA y ToroBRAVO.

## Inicio rápido

Requiere Python 3.11 o superior.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
pytest
```

## Configuración

Copia `.env.example` a `.env`. Las claves privadas nunca deben subirse al repositorio.

## Seguridad y limitaciones

Este proyecto es software experimental y educativo, no asesoría financiera. Los resultados históricos no garantizan resultados futuros. Los futuros y el apalancamiento pueden producir pérdidas superiores a las esperadas. Mantener paper trading hasta completar validación independiente.

## Roadmap

- [x] Repositorio independiente creado.
- [ ] Motor técnico y señales explicables.
- [ ] Backtesting robusto y pruebas.
- [ ] Modelos XGBoost/LightGBM con walk-forward.
- [ ] Gestión de riesgo y simulación de futuros.
- [ ] Ollama local.
- [ ] Supabase y ledger persistente.
- [ ] Dashboard de métricas y auditoría.
