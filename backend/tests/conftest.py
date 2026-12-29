from app.db import cfg, engine

if not engine.url.database.endswith("_test") or cfg.mode != "demo":
    raise RuntimeError(
        "Set MODE=demo and point DATABASE_URL to a disposable database ending in _test."
    )
