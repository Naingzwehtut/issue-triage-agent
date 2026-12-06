import pytest

from triage.repo import RepoAccessError, RepoBrowser


def test_list_files(repo):
    files = repo.list_files()
    assert "tinytracker/auth.py" in files
    assert repo.list_files("docs/") == ["docs/install.md"]


def test_search_finds_line(repo):
    hits = repo.search('encode("ascii")')
    assert hits[0]["path"] == "tinytracker/export.py"
    assert hits[0]["line"] > 0


def test_search_requires_three_chars(repo):
    with pytest.raises(RepoAccessError):
        repo.search("ab")


def test_read_file_numbers_lines(repo):
    out = repo.read_file("tinytracker/auth.py", 1, 3)
    assert out["content"].splitlines()[0].strip().startswith("1")
    assert out["end"] == 3


@pytest.mark.parametrize("path", ["../pyproject.toml", "../../README.md", "/etc/passwd"])
def test_path_traversal_blocked(repo, path):
    with pytest.raises(RepoAccessError):
        repo.read_file(path)


def test_secret_files_hidden(tmp_path):
    (tmp_path / ".env").write_text("TOKEN=x")
    (tmp_path / "app.py").write_text("print('TOKEN')")
    browser = RepoBrowser(tmp_path)
    assert browser.list_files() == ["app.py"]
    assert all(h["path"] != ".env" for h in browser.search("TOKEN"))
    with pytest.raises(RepoAccessError):
        browser.read_file(".env")


def test_missing_file(repo):
    with pytest.raises(RepoAccessError):
        repo.read_file("nope.py")
