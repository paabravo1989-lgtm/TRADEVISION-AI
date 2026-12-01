from app.integrations.contracts import EngineDescriptor, EngineId, EngineStatus


# Discovery metadata only. No external engine is launched or marked available yet.
ENGINE_CATALOG: tuple[EngineDescriptor, ...] = (
    EngineDescriptor(engine_id=EngineId.LEAN, display_name="LEAN", upstream_url="https://github.com/QuantConnect/Lean", integration_mode="isolated .NET/Docker process", notes="First candidate for multi-asset historical backtests."),
    EngineDescriptor(engine_id=EngineId.JESSE, display_name="Jesse", upstream_url="https://github.com/jesse-ai/jesse", integration_mode="isolated Python environment", notes="Strategy research, optimization and paper-trade result export."),
    EngineDescriptor(engine_id=EngineId.FREQTRADE, display_name="Freqtrade", upstream_url="https://github.com/freqtrade/freqtrade", integration_mode="isolated service/API", notes="Crypto dry-run only; GPL-3.0 distribution review required."),
    EngineDescriptor(engine_id=EngineId.HUMMINGBOT, display_name="Hummingbot", upstream_url="https://github.com/hummingbot/hummingbot", integration_mode="isolated bot process", notes="Deferred until market-microstructure simulation is available."),
    EngineDescriptor(engine_id=EngineId.TENSORTRADE, display_name="TensorTrade", upstream_url="https://github.com/tensortrade-org/tensortrade", integration_mode="isolated research environment", notes="Reinforcement-learning research only."),
    EngineDescriptor(engine_id=EngineId.FINRL, display_name="FinRL", upstream_url="https://github.com/AI4Finance-Foundation/FinRL", integration_mode="isolated research environment", notes="Original research framework; evaluate FinRL-X separately."),
    EngineDescriptor(engine_id=EngineId.FINRL_X, display_name="FinRL-X", upstream_url="https://github.com/AI4Finance-Foundation/FinRL-Trading", integration_mode="isolated Python environment", notes="Additional upstream candidate; not a replacement for requested FinRL."),
)


def list_engines() -> list[EngineDescriptor]:
    """Return catalog metadata without probing or launching third-party code."""
    return list(ENGINE_CATALOG)


def get_engine(engine_id: EngineId) -> EngineDescriptor | None:
    return next((engine for engine in ENGINE_CATALOG if engine.engine_id == engine_id), None)
