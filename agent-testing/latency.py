import json
import os
import statistics
import time

os.environ["EVAL_MODE"] = ""

from f1_agent.agent import ask

PER_GROUP = 4
PAUSE_S = 45


def group(case: dict) -> str:
    if case["outputs"]["route"] != "data":
        return "general"  # general + out_of_scope: one LLM call only
    return case["metadata"]["difficulty"]


with open("agent-testing/test_cases.jsonl") as f:
    cases = [json.loads(line) for line in f]

times = {"easy": [], "hard": [], "general": []}

ask(cases[0]["inputs"]["question"])  # warm-up, not timed
time.sleep(PAUSE_S)

for name, group_times in times.items():
    for case in [c for c in cases if group(c) == name][:PER_GROUP]:
        start = time.perf_counter()
        ask(case["inputs"]["question"])
        group_times.append(time.perf_counter() - start)
        time.sleep(PAUSE_S)  # after the timing, so not counted

for name, t in times.items():
    print(
        f"{name}: median {statistics.median(t):.1f}s, max {max(t):.1f}s ({len(t)} questions)"
    )

data = times["easy"] + times["hard"]
print(f"all data questions: median {statistics.median(data):.1f}s")
