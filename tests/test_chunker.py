import os
import tempfile

from aca.retrieval.chunker import chunk_repo


def _write(root, rel, content):
    path = os.path.join(root, rel)
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w") as fh:
        fh.write(content)


def test_chunks_python_by_function_and_class():
    with tempfile.TemporaryDirectory() as root:
        _write(
            root,
            "mod.py",
            "import os\n\n\ndef alpha():\n    return 1\n\n\nclass Beta:\n    def m(self):\n        return 2\n",
        )
        chunks = chunk_repo(root)
        names = {c.name for c in chunks}
        assert "alpha" in names
        assert "Beta" in names
        alpha = next(c for c in chunks if c.name == "alpha")
        assert alpha.kind == "function"
        assert "return 1" in alpha.text


def test_skips_vendored_dirs():
    with tempfile.TemporaryDirectory() as root:
        _write(root, "node_modules/pkg/index.py", "def x():\n    return 0\n")
        _write(root, "app.py", "def y():\n    return 0\n")
        chunks = chunk_repo(root)
        paths = {c.path for c in chunks}
        assert "app.py" in paths
        assert not any("node_modules" in p for p in paths)


def test_falls_back_to_windows_for_unparseable_python():
    with tempfile.TemporaryDirectory() as root:
        _write(root, "broken.py", "def oops(:\n    this is not valid python\n")
        chunks = chunk_repo(root)
        assert any(c.path == "broken.py" for c in chunks)
