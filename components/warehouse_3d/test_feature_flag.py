from components.warehouse_3d import enabled


def test_feature_flag_is_disabled_by_default(monkeypatch):
    monkeypatch.delenv('WAREHOUSE_3D_ENABLED', raising=False)
    assert enabled() is False


def test_feature_flag_accepts_explicit_true_values(monkeypatch):
    for value in ('true', '1', 'yes', 'on', ' TRUE '):
        monkeypatch.setenv('WAREHOUSE_3D_ENABLED', value)
        assert enabled() is True


def test_feature_flag_rejects_other_values(monkeypatch):
    for value in ('false', '0', 'no', 'disabled', ''):
        monkeypatch.setenv('WAREHOUSE_3D_ENABLED', value)
        assert enabled() is False
