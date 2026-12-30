from open_alpr.anpr.recognition import registry


class DummyEngine:
    def predict(self, image):
        return []


def test_create_engine_uses_registered_provider(monkeypatch):
    monkeypatch.setattr(
        registry,
        "engine_factories",
        lambda: {"dummy": lambda config: DummyEngine()},
    )

    engine = registry.create_engine({"name": "dummy"})

    assert isinstance(engine, DummyEngine)
    assert engine.predict(None) == []


def test_create_engine_rejects_unknown_provider(monkeypatch):
    monkeypatch.setattr(registry, "engine_factories", lambda: {})

    try:
        registry.create_engine({"name": "missing"})
    except ValueError as exc:
        assert "Unknown ALPR engine" in str(exc)
    else:
        raise AssertionError("Expected an unknown engine error")


def test_create_engine_requires_predict_method(monkeypatch):
    monkeypatch.setattr(
        registry,
        "engine_factories",
        lambda: {"broken": lambda config: object()},
    )

    try:
        registry.create_engine({"name": "broken"})
    except TypeError as exc:
        assert "predict(image)" in str(exc)
    else:
        raise AssertionError("Expected an invalid provider error")
