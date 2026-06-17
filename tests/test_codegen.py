import os
import tempfile

from aca.codegen import apply_edits, read_scope
from aca.llm import extract_json
from aca.models import FileEdit


def test_extract_json_from_fenced_block():
    text = 'Here you go:\n```json\n{"edits": [{"path": "a.py"}]}\n```\nDone.'
    assert extract_json(text) == {"edits": [{"path": "a.py"}]}


def test_extract_json_bare_object():
    assert extract_json('prefix {"a": 1} suffix') == {"a": 1}


def test_apply_edits_creates_and_modifies():
    with tempfile.TemporaryDirectory() as root:
        with open(os.path.join(root, "old.py"), "w") as fh:
            fh.write("print('old')\n")
        apply_edits(
            root,
            [
                FileEdit(path="old.py", action="modify", content="print('new')\n"),
                FileEdit(path="pkg/new.py", action="create", content="X = 1\n"),
            ],
        )
        with open(os.path.join(root, "old.py")) as fh:
            assert fh.read() == "print('new')\n"
        with open(os.path.join(root, "pkg/new.py")) as fh:
            assert fh.read() == "X = 1\n"


def test_read_scope_marks_missing_files():
    with tempfile.TemporaryDirectory() as root:
        scope = read_scope(root, ["does_not_exist.py"])
        assert "does not exist yet" in scope
