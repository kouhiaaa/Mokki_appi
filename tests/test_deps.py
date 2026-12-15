from app.deps import db_path


def test_db_path_defaults_to_mokki_db(monkeypatch):
    monkeypatch.delenv("MOKKI_DB_PATH", raising=False)
    assert db_path() == "mokki.db"


def test_db_path_reads_env_override(monkeypatch):
    monkeypatch.setenv("MOKKI_DB_PATH", "/data/mokki.db")
    assert db_path() == "/data/mokki.db"
