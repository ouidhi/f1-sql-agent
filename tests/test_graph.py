from types import SimpleNamespace

from f1_agent import agent


class FakeLLM:
    """Stands in for Gemini/Groq: returns prepared replies in order."""

    def __init__(self, pick, replies=()):
        self.pick = pick
        self.replies = list(replies)

    def with_structured_output(self, *args, **kwargs):
        return SimpleNamespace(invoke=lambda prompt: self.pick)

    def invoke(self, prompt):
        return SimpleNamespace(text=self.replies.pop(0))


DATA = agent.TablePick(route="data", tables=["drivers"])
GOOD = "SELECT count(*) AS n FROM drivers"
BAD = "SELECT nope FROM drivers"
EMPTY = "SELECT surname FROM drivers WHERE surname = 'Nobody'"


def run(monkeypatch, llm):
    monkeypatch.setattr(agent, "llm", llm)
    monkeypatch.setattr(agent, "join_path", lambda tables: [])  # no Neo4j
    return agent.ask("test question")


def test_out_of_scope_never_writes_sql(monkeypatch):
    pick = agent.TablePick(route="out_of_scope", answer="Sorry, F1 only.")
    result = run(monkeypatch, FakeLLM(pick))
    assert result["answer"] == "Sorry, F1 only."
    assert "sql" not in result


def test_bad_sql_is_retried(monkeypatch):
    result = run(monkeypatch, FakeLLM(DATA, [BAD, GOOD, "There are many drivers."]))
    assert result["attempts"] == 2
    assert result["sql"] == GOOD
    assert "There are many drivers." in result["answer"]


def test_gives_up_after_two_bad_queries(monkeypatch):
    result = run(monkeypatch, FakeLLM(DATA, [BAD, BAD]))
    assert result["attempts"] == 2
    assert result["answer"].startswith("Sorry")


def test_no_rows_returned(monkeypatch):
    result = run(monkeypatch, FakeLLM(DATA, [EMPTY]))
    assert result["rows"] == []
    assert "No matching data" in result["answer"]
