import pytest

from f1_agent import agent


def test_valid_select_passes():
    assert agent.check_sql({"sql": "SELECT surname FROM drivers"})["error"] is None


@pytest.mark.parametrize(
    "sql",
    [
        "DROP TABLE drivers",
        "DELETE FROM drivers",
        "UPDATE drivers SET surname = 'x'",
        "CREATE TABLE x AS SELECT * FROM drivers",
        "SELECT 1; DROP TABLE drivers",  # two statements
        "SELECT nope FROM drivers",  # column doesn't exist
        "SELECT * FROM read_text('README.md')",  # reads a local file
    ],
)
def test_bad_sql_is_blocked(sql):
    assert agent.check_sql({"sql": sql})["error"] is not None


def test_rows_are_capped():
    result = agent.execute_sql({"sql": "SELECT * FROM lap_times"})
    assert len(result["rows"]) == agent.MAX_ROWS
    assert result["truncated"] is True


def test_slow_query_is_stopped(monkeypatch):
    monkeypatch.setattr(agent, "TIMEOUT_S", 0.5)  # don't wait the full 10s
    slow = "SELECT count(*) FROM lap_times a, lap_times b WHERE a.milliseconds * b.lap % 7 = 3"
    result = agent.execute_sql({"sql": slow})
    assert "interrupt" in result["error"].lower()
