from aca.models import CodeChunk
from aca.retrieval.index import CodeIndex, tokenize


def test_tokenize_splits_identifiers():
    assert tokenize("validateLogin") == ["validate", "login"]
    assert tokenize("validate_login") == ["validate", "login"]
    assert "login" in tokenize("def handle_login(user):")


def _chunk(name, text):
    return CodeChunk(path=f"{name}.py", name=name, kind="function",
                     start_line=1, end_line=2, text=text)


def test_search_ranks_relevant_chunk_first():
    chunks = [
        _chunk("validate_login", "def validate_login(email, password): return True"),
        _chunk("render_footer", "def render_footer(): return '<footer/>'"),
        _chunk("parse_csv", "def parse_csv(path): return []"),
    ]
    index = CodeIndex(chunks)
    results = index.search("where is login validation handled", k=3)
    assert results[0].chunk.name == "validate_login"


def test_empty_index_returns_nothing():
    assert CodeIndex([]).search("anything") == []
