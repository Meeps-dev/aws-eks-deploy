import pytest
from sqlalchemy.engine import make_url

from app.bootstrap import build_admin_url, scram_verifier


def test_admin_url_uses_separate_credentials(tmp_path):
    (tmp_path / "username").write_text("meeps_admin")
    (tmp_path / "password").write_text("test-admin-password")

    app_url = make_url(
        "postgresql+asyncpg://meeps_auth_app:test-password"
        "@db.example.com:5432/social_auth"
    )

    admin_url = build_admin_url(app_url, tmp_path)

    assert admin_url.username == "meeps_admin"
    assert admin_url.password == "test-admin-password"
    assert admin_url.database == "social_auth"
    assert admin_url.host == app_url.host


def test_bootstrap_rejects_admin_as_application_role(tmp_path):
    url = make_url(
        "postgresql+asyncpg://meeps_admin:test-password"
        "@db.example.com:5432/social_auth"
    )

    with pytest.raises(RuntimeError):
        build_admin_url(url, tmp_path)


def test_scram_verifier_does_not_contain_plaintext():
    password = "A" * 43
    verifier = scram_verifier(password)

    assert verifier.startswith("SCRAM-SHA-256$4096:")
    assert password not in verifier


def test_rejects_weak_bootstrap_password():
    with pytest.raises(ValueError):
        scram_verifier("weak-password")