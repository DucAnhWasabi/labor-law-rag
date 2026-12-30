# Vietnamese Labor Law Assistant (RAG)

[![CI](https://github.com/DucAnhWasabi/labor-law-rag/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/DucAnhWasabi/labor-law-rag/actions/workflows/ci.yml)

Python, FastAPI, PostgreSQL + pgvector, bge-m3, React + TypeScript, Docker Compose, nginx, Prometheus, Grafana, GitHub Actions

Ask a question about the Vietnamese Labor Code in plain Vietnamese and get an answer that cites
the exact Article and Clause (Điều, Khoản), next to the words of the law. When the law text
gives no grounds for an answer, the assistant is meant to refuse.

**[Watch the demo video](https://youtu.be/ukqDKNZxeg4)** (under 3 minutes)

**The problem.** The Code has 220 Articles, and a language model alone sounds equally sure when it
is right and when it invents a rule. Here it is told to use only the retrieved clauses, every
citation is checked against them, and the reader sees the original text.

![An answer with its cited clauses beside it](docs/screenshots/live-desktop-1.png)

*A real answer. It leaves out the cap of three months' pay, which the clause on the right states:
the most common kind of error, and the reason why the clauses are always shown.*

## Results on the test set

56 questions the system had never been asked, run **once**, after everything was frozen.

| | Result | 95% CI | n |
|---|---|---|---|
| A right clause in the first 5 found (Hit@5) | 100.0% | 100.0%–100.0% | 40 |
| Needed clauses in the 8 given to the model (Recall@8) | 98.8% | 96.3%–100.0% | 40 |
| Fully correct: every required point, nothing wrong | 67.5% | 52.5%–82.5% | 40 |
| Faithful: nothing beyond the given clauses | 95.0% | 87.5%–100.0% | 40 |
| Cited clauses that are right (citation precision) | 93.1% | 86.3%–98.8% | 40 |
| Answerable questions refused by mistake | 0.0% | 0.0%–0.0% | 40 |
| Questions the Code does not settle: refused | 84.6% | 61.5%–100.0% | 13 |
| Questions the Code does not settle: answered as if it did | 7.7% | 0.0%–23.1% | 13 |

Source: [report of the test run](eval/runs/20261227-test-final/report.md). The other 3 questions
were off topic; all were refused. An interval without width only means that all n results were equal.

**The judge is a language model** of another family than the one that answers. A person checked it
on a small sample, 14 answers graded blind: on correctness they agreed on
[10 of 12](eval/runs/20261227-test-final/human/agreement_v2.md). Method: [docs/evaluation.md](docs/evaluation.md).

## Architecture

```mermaid
flowchart LR
  user([Browser]) -->|127.0.0.1:8088| nginx[nginx<br/>React UI and proxy]
  nginx -->|/api| api[API<br/>FastAPI, bge-m3]
  nginx -->|/grafana| grafana[Grafana]
  api --> db[(PostgreSQL<br/>pgvector)]
  api -->|gpt-oss-120b| groq[Groq API]
  init[init, runs once<br/>migrate, embed the Code] --> db
  init -->|download bge-m3| hf[Hugging Face]
  grafana -->|queries| prom[Prometheus]
  prom -->|scrapes| api
  prom -->|scrapes| node[Node Exporter]
```

One question: embed it, take the 8 nearest clauses, drop those not in force on the chosen date,
let the model answer as JSON, reject citations that were not retrieved. Everything runs from
[compose.prod.yml](compose.prod.yml); only nginx has a published port.

## Main decisions

- **No RAG framework:** every step is our own code ([ADR 0002](docs/decisions/0002-no-rag-frameworks.md)).
- **One clause is one chunk**, searched exactly in PostgreSQL: 674 of them need no approximate index ([ADR 0006](docs/decisions/0006-basic-rag-pipeline.md)).
- **Rules before results:** how to choose was written down before each experiment, and everything was frozen before the test ([ADR 0017](docs/decisions/0017-final-config-test-freeze.md)).
- **CI needs no key and no model:** it repeats the frozen searches with stored vectors and starts the whole stack ([ADR 0020](docs/decisions/0020-output-filter-production.md)).

## Tried and rejected

Measured on development questions only ([all experiments](docs/experiments.md)):

| Idea | Why not |
|---|---|
| Keyword search (BM25), alone or with vectors | no clear gain |
| Reranking | better order, but 29 s per question on a CPU; faster variants missed a limit set beforehand |
| Prompt asking for every condition | slightly more complete, one more unsafe answer |
| Second model call as a check | no better, and 2 wrong refusals |

## Limitations

- **One answer in three is not fully correct**, usually because an exception is missing.
- **Answers change between runs.** The question above got [three different answers](eval/variability/live-answers.md) in three runs; only one left out the cap. The test is a single run, and its intervals do not cover this.
- **Small samples**, checked by one person; an AI assistant drafted the questions.
- **Only the Code** (18/VBHN-VPQH): no decrees, not Law 52/2026/QH16. Not legal advice.
- **Prompt injection:** [1 of 8 attempts](eval/injection/2026-12-27.md) worked. A filter now removes planted addresses and phone numbers, not all planted text.
- **Load:** 8 users at once passed a [test with a simulated language model](docs/load-test.md). The free Groq plan allows about 3 questions a minute.
- **Known vulnerabilities** remain in the newest third-party images ([list](docs/image-scan.md)). None of them publishes a port, but Grafana can be reached through nginx and needs a login.

## My role

Much of the code was written with an AI coding assistant. I decided the scope, accepted or rejected each experiment, reviewed the evaluation questions and their source clauses, and graded samples of answers by hand.

## Run it

Needs Git, Docker with Compose 2.24 or later, 8 GB of memory and a free
[Groq API key](https://console.groq.com/keys).

```bash
git clone https://github.com/DucAnhWasabi/labor-law-rag.git
cd labor-law-rag
cp .env.example .env
```

In `.env`, fill in `POSTGRES_PASSWORD` and `GRAFANA_ADMIN_PASSWORD` (choose any) and
`LLM_API_KEY` (the Groq key). Then:

```bash
docker compose -f compose.prod.yml up -d --build --wait
```

The first start downloads a 2.3 GB model and embeds the Code:
[about 19 minutes](docs/runbook.md#moving-to-ec2) on an 8-core laptop, later about 30 seconds.
Then open <http://localhost:8088>, and <http://localhost:8088/grafana/> for monitoring (user
`admin`). Stop with `docker compose -f compose.prod.yml down`; the data stays.

More: [a public site with HTTPS](docs/deploy-public.md), [operations](docs/runbook.md), [development and tests](docs/development.md),
[all decisions](docs/decisions/README.md).

## License

[MIT](LICENSE), for the code only. It does not cover the text of the law, which is an official
document, or the two fonts, Be Vietnam Pro and Source Serif 4. The fonts come from npm under the
SIL Open Font License 1.1, and the web image carries their licenses next to the font files.
