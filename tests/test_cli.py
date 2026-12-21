import json

from vnstyle.cli import main


def _f(tmp_path, name, text):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return str(p)


def test_check_and_rewrite(tmp_path, capsys, ai_text):
    f = _f(tmp_path, "ai.txt", ai_text)
    assert main(["check", f]) == 0
    assert "vnstyle rewrite" in capsys.readouterr().out
    assert main(["rewrite", f]) == 0
    out = capsys.readouterr().out
    assert "Câu gốc" in out and "Gợi ý" in out and "--apply" in out
    assert main(["rewrite", f, "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["n_hits"] == len(data["hints"]) > 0 and "**" not in data["draft"]
    assert main(["rewrite", f, "--apply", "--auto-only"]) == 0
    applied = capsys.readouterr().out
    assert "##" not in applied and "**" not in applied
    assert main(["rewrite", f, "--prompt"]) == 0
    assert "Bản nháp:" in capsys.readouterr().out


def test_rewrite_stdin(monkeypatch, capsys):
    import io

    monkeypatch.setattr("sys.stdin", io.StringIO("genre: blog_essay\n---\nMón này thực sự rất ngon."))
    assert main(["rewrite", "-", "--apply"]) == 0
    assert capsys.readouterr().out.strip() == "Món này rất ngon."


def test_voice_commands(tmp_path, capsys, human_text, ai_text):
    d = tmp_path / "bai"
    d.mkdir()
    for i in range(5):
        (d / f"{i}.txt").write_text(human_text + "\nThêm câu." * i, encoding="utf-8")
    assert main(["voice", "build", "--input", str(d), "--name", "toi"]) == 0
    assert "Đã ghi" in capsys.readouterr().out
    assert main(["voice", "build", "--input", str(d), "--name", "toi"]) == 1  # exists, no --force
    assert main(["voice", "build", "--input", str(d), "--name", "toi", "--force"]) == 0
    assert main(["voice", "list"]) == 0
    assert capsys.readouterr().out.strip().endswith("toi")
    assert main(["voice", "show", "toi"]) == 0
    assert "Giọng 'toi'" in capsys.readouterr().out
    f = _f(tmp_path, "ai.txt", ai_text)
    assert main(["check", f, "--voice", "toi"]) == 0
    assert "[giọng]" in capsys.readouterr().out
    assert main(["check", f, "--voice", "toi", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["voice"]["score"] > 40
    assert main(["rewrite", f, "--voice", "toi"]) == 0
    assert main(["check", f, "--voice", "khong-co"]) == 1
    assert "Không có profile giọng" in capsys.readouterr().err
    assert main(["voice", "build", "--input", str(tmp_path / "khong"), "--name", "x"]) == 1
    assert main(["voice", "delete", "toi"]) == 0 and main(["voice", "delete", "toi"]) == 1
