import os

from langsmith import evaluate

os.environ.setdefault("EVAL_MODE", "1")

from f1_agent.agent import ask
from f1_agent.config import GOOGLE_MODEL


def target(inputs: dict) -> dict:
    r = ask(inputs["question"])
    return {k: r.get(k) for k in ("route", "tables", "sql", "rows", "answer")}


def found(expected, values) -> bool:
    options = expected if isinstance(expected, list) else [expected]
    return any(
        v == o if isinstance(o, (int, float)) else o.lower() in str(v).lower()
        for o in options
        for v in values
    )


def route_correct(outputs: dict, reference_outputs: dict) -> bool:
    return outputs.get("route") == reference_outputs["route"]


def answer_correct(outputs: dict, reference_outputs: dict) -> bool:
    if not route_correct(outputs, reference_outputs):
        return False
    if reference_outputs["route"] == "data":
        values = (outputs["rows"] or [[]])[0]  # first row of the SQL result
    else:
        values = [outputs["answer"] or ""]
    return all(found(e, values) for e in reference_outputs["expected"])


if __name__ == "__main__":
    evaluate(
        target,
        data="f1-test-v2",
        evaluators=[route_correct, answer_correct],
        experiment_prefix=GOOGLE_MODEL,
        max_concurrency=2,  # stay under Gemini rate limits
    )
