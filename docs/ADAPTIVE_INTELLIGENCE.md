# Inteligencia adaptativa y autoevaluación

## Ciclo
1. Registrar señales, decisiones, versión de estrategia, fills simulados, costos y resultado neto.
2. Evaluar métricas de operaciones paper realizadas; no confundir accuracy de clasificación con rentabilidad.
3. Vigilar ventanas móviles para detectar degradación.
4. Generar variantes acotadas de parámetros técnicos.
5. Comparar Champion y Challenger con los mismos activos, temporalidades, periodos y costos.
6. Someter el candidato a revisión humana. La promoción no es automática.

## Reglas de promoción iniciales
- Mínimo 30 operaciones paper cerradas para un candidato.
- Profit Factor mínimo 1.2.
- Drawdown máximo 10% y no peor que el Champion.
- Expectativa superior al Champion al menos 5%.
- Los umbrales son controles iniciales configurables, no prueba de rentabilidad.
- Requerir además validación walk-forward y un periodo forward/paper independiente antes de considerar adopción.

## Aprendizaje controlado
- XGBoost/LightGBM: modelos supervisados con etiquetas y evaluación temporal.
- Ollama: resumir informes, explicar cambios y generar hipótesis; no decide por sí solo ni modifica parámetros.
- Optimizador: propone experimentos dentro de rangos permitidos.
- Registro: cada configuración es versionada y conserva su historial.

## Inmutables de seguridad
- Riesgo por operación máximo 1%.
- Apalancamiento máximo 5x.
- Trading real deshabilitado.
- El sistema puede recomendar pausar una estrategia degradada; reanudar o promover requiere aprobación humana.
- Ningún proceso de aprendizaje puede cambiar límites de riesgo.

## Limitaciones
El módulo de comparación requiere reportes derivados de paper trades cerrados y equity marcada a mercado. El ledger actual es local y no sincronizado con Supabase. La integración end-to-end, controles de concurrencia, auditoría robusta y pruebas de datos reales aún están pendientes.
