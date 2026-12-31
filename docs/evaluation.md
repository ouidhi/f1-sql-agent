# Evaluation notes

Every model runs the same 30 questions with the same prompts, data dictionary and database.

| Measure | Script | Rate limiter |
|---|---|---|
| Correctness, tokens, cost | `agent-testing/test_script.py` (results in LangSmith) | On |
| Latency | `agent-testing/latency.py` (printed in the terminal) | Off |

## Why the main latency number uses only data questions

- A data question runs the full pipeline: 3 LLM calls, Neo4j, the SQL check and DuckDB.
- General and off-topic questions stop after 1 LLM call.
- Mixing them would lower the median and hide how long a real data question takes, so they are reported separately.

## Why latency differs

**Between the correctness run and the latency run:** the free tier allows a limited number of requests per minute, so the correctness run waits between calls. LangSmith counts that waiting, so its latency is not reported.

**Between models:**

| Cause | Due to the model? |
|---|---|
| LLM response time | Yes, the model and its provider together |
| Extra LLM call after bad SQL | Yes, the model wrote the bad SQL |
| Neo4j, SQL check, DuckDB | Mostly no, every model uses the same steps |
| Rate limits and API retries | No, this comes from the provider or plan |

## Why correctness differs

**Because of the model:**
- picking the wrong route or missing a table
- writing SQL that DuckDB rejects, even after one retry
- writing SQL that runs but answers a different question, such as using qualifying position instead of grid position

**Because of the test, so check these before blaming a model:**
- The scorer reads only the first row of the SQL result. A correct answer in another format or row can be marked wrong.
- The scorer does not check the written answer to data questions, so a bad summary of correct data still passes.
- The dictionary was improved while testing with Gemini, which may favour Gemini.
- With 30 questions, one answer moves the score by about 3 points, so small gaps mean little.
- A run that fails on a rate limit counts as wrong. Rerun it before comparing.

## Results

Run on 26–27 December 2026. Two dictionary fixes were made afterwards (margins must be positive, and filter drivers by name instead of `driverRef`). The full evaluation was not rerun, so these scores do not include them.

### LangSmith links

| What | Link |
|---|---|
| Dataset with both experiments | [View](https://smith.langchain.com/public/f5edffec-066d-4bd7-a11a-c9c46d9043e3/d) |
| Trace: a data question | [View](https://smith.langchain.com/public/e7ad3700-1bc1-4ef5-b377-c513851cf85f/r/01a2b591-3d9c-7615-8d29-0e895c5b6b45?start_time=2026-12-27T03%3A35%3A24.316487Z) |
| Trace: Gemini fails, Groq answers | [View](https://smith.langchain.com/public/1ebcb95e-fbf1-4b90-a291-18f401849e91/r/01a2b928-5a5e-7264-9af2-1c545b983a8d?start_time=2026-12-27T20%3A19%3A19.262448Z) |

Times in the dataset and the first trace include **rate limiter waiting**. See the latency table below for real speeds.

### Correctness

| Model | Easy | Hard | General / off-topic | Total | Correct route | Cost per data question |
|---|---|---|---|---|---|---|
| gemini-3.1-flash-lite | 11/11 | 11/13 | 6/6 | **28/30** | 30/30 | $0.0013 |
| openai/gpt-oss-120b (Groq) | 10/11 | 12/13 | 6/6 | **28/30** | 30/30 | $0.0019 |

Easy and hard are data questions. Cost is the average at list price, as calculated by LangSmith.

### Latency

| Model | Easy | Hard | General / off-topic | All data questions |
|---|---|---|---|---|
| gemini-3.1-flash-lite | 3.1s (max 3.2s) | 16.2s (max 70.3s) | 0.8s (max 32.0s) | **3.2s** |
| openai/gpt-oss-120b (Groq) | 3.0s (max 3.5s) | 3.5s (max 3.6s) | 0.7s (max 1.0s) | **3.4s** |

Medians of 4 questions per group. Both models ran with a 30s timeout and up to 4 attempts per LLM call. Gemini's high numbers come from single LLM calls that stalled, not from harder questions.

### What each model got wrong

| Model | Question | Mistake |
|---|---|---|
| Gemini | Smallest winning margin in 2024 | Subtracted the times the wrong way round, so it returned the largest margin |
| Gemini | Longest winning streak | Counted Hamilton's career wins (105) instead of consecutive wins |
| Groq | Hamilton's championships | Filtered on `lewis_hamilton`, but the key is `hamilton`. The dictionary's only example, `max_verstappen`, was misleading |
| Groq | Rounds Hamilton led in 2021 | Wrote the year as `2022021` |

All four queries were valid SQL, so the SQL check and retry could not catch them.

### Decision

Gemini is the main model and Groq is the fallback. Accuracy is tied. Gemini sometimes stalls on a single call, which a shorter timeout and a fallback can cover. Groq is steadier, but its free limits are too low for a main model.

## Limitations

- **Small test:** 30 questions show that the models are about equal, not identical. Each question was run once.
- **Latency is approximate:** it comes from 4 questions per group, on free plans, at different times.
- **The questions and the dictionary have the same author,** so real users may ask things in ways the test does not cover.
- **The fallback was not evaluated as a whole.** Each model was tested alone, so that one could not answer for the other.
