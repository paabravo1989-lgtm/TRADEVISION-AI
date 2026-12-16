# TradeVision AI — Derivatives Intelligence v0.1

## Estado
Primera entrega aislada de conexión y captura de derivados. No envía órdenes ni genera BUY/SELL.

## Referencias GitHub
- Carry Desk: patrón de cliente CMC, caché, consultas por activo/exchange y captura histórica local.
- CoinMarketCap Divergence: registrar snapshots; los datos latest no reconstruyen posicionamiento histórico.
- OpenCMC TypeScript: referencia de rutas API.

## Endpoints consultados
- `/v5/cryptocurrency/derivatives/market-pairs/list/latest`
- `/v5/exchange/derivatives/market-pairs/list/latest`
- `/v5/exchange/derivatives/list`

Los esquemas pueden variar por endpoint y plan. Se conserva el JSON original y los campos ausentes quedan como NULL. Las liquidaciones se dejan para una fase posterior hasta validar disponibilidad, parámetros y esquema con la cuenta real.

## Configuración PowerShell
```powershell
$env:CMC_PRO_API_KEY="TU_CLAVE"
$env:DERIVATIVES_SYMBOLS="BTC,ETH,BNB,SOL,XRP"
python -m tradevision_derivatives.cli --symbol BTC
python -m tradevision_derivatives.cli --universe
python -m unittest discover -s tests
```

No subir claves ni archivos `.env` a GitHub.

## Limitaciones
- El histórico empieza cuando se ejecuta la captura; no se inventa histórico anterior.
- Variaciones 1h/4h/24h requieren snapshots comparables y todavía no se calculan.
- No se generan señales direccionales a partir de una lectura aislada.
- No se promedia funding entre contratos sin validar unidades e intervalos.
- No se suman Open Interest heterogéneos sin comprobar comparabilidad.
- Integrar al dashboard principal después de auditar la aplicación completa.
