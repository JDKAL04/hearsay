import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("privacy_scan", Path(__file__).parent.parent / "tools" / "privacy_scan.py")
ps = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ps)


def test_scan_finds_ids_names_and_secrets(tmp_path):
    f = tmp_path / "a.txt"
    f.write_text("x 76561190000000001 y Gloomwalker sk-123 76561190000000002 7656119000000000123", encoding="utf-8")
    found = ps.scan([f], {"76561190000000001", "76561190000000099"}, {"gloomwalker", "Ab"}, {"key": "sk-123", "none": ""})
    assert sorted(p.split(": ")[1] for p in found) == ["1 Steam ID(s)", "key", "player name"]


def test_missing_dist_fails(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(ps, "ROOT", tmp_path)
    assert ps.main() == 1
    assert "web/dist missing" in capsys.readouterr().out
