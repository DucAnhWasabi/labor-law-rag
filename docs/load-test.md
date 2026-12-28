# Load test

How many people can ask at once, and what gives out first. Numbers from
`python infra/loadtest/run.py`, full table in [eval/load/2026-12-28.md](../eval/load/2026-12-28.md).

**With the free Groq plan, Groq is the limit, not this machine.** Its 8,000 tokens a minute
allow about 3 questions a minute, and our own budget stops at 80 a day. The test below replaces
Groq with a simulator to find the limit of our side.

## Setup

- AMD Ryzen 5 7235HS laptop, Windows 11. Docker Desktop with 8 CPUs and 7.6 GiB; 10 containers
  of another project were running but nearly idle (0.05 CPU).
- The production containers through nginx, with rate limits and the answer cache off.
- The simulated LLM waits as long as Groq did in 98 recorded calls of the dev runs
  (median 0.97 s).
- Each simulated user sends the next question as soon as an answer arrives. People read in
  between, so N such users stand for more than N people.
- A level passes with at most 1 % failed requests and p95 at most 5 s. This was fixed before
  the first run. Each level has 84 to 159 requests, so p95 is approximate.

## Result

With the default of 4 questions processed at once, **8 users pass** (p95 3.4 s). 12 users just
miss the limit (p95 5.03 s). From 16 on, some get `SERVER_BUSY` after waiting 5 s.

| Users | Answers a minute | p95 | Failed |
|---|---|---|---|
| 1 | 39 | 2.1 s | 0 |
| 4 | 172 | 1.8 s | 0 |
| 8 | 174 | 3.4 s | 0 |
| 12 | 168 | 5.0 s | 0 |
| 16 | 168 | 6.1 s | 2 of 86 |
| 32 | 164 | 6.9 s | 80 of 159 |

## Bottlenecks, in order

1. **The 4 worker threads.** Throughput stops growing at 4 users. A worker is taken for about
   1.4 s, of which 1.0 s is waiting for the LLM. The API uses only about 1.5 of 8 CPUs.
2. **Embedding, one question at a time.** With 8 or 16 workers, throughput rises to only
   210-260 a minute, while the embedding step grows from 0.35 s to 1.1 s and 2.5 s: questions
   wait for each other there.

Search (about 20 ms), PostgreSQL (under 0.1 CPU) and nginx are far from their limits.

`ASK_MAX_CONCURRENCY=16` passes 16 users (p95 4.3 s). The default stays 4: Groq's free plan
cannot use more. With a paid plan, raise it in `.env`.

## Memory of the API

| Workers | Own memory | With the part of the model file in use |
|---|---|---|
| 4 | 697 MiB | 1,993 MiB |
| 16 | 878 MiB | 2,174 MiB |

The whole-machine figure is in the [runbook](runbook.md#moving-to-ec2).

On a server with 2 CPUs, 4 users pass, and 8 are at the limit:
[deploy-public.md](deploy-public.md#measured).
