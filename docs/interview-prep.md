# Interview preparation

25 hard questions about this repository, without answers. Each names what to read first. Line
numbers are those of the commit that last changed this file.

## AI

1. The test set shows Hit@5 of 1.000, yet only 0.675 of the answers are fully correct. Where is the quality lost, and what would you change first?
   Read: [report.md:13-29](../eval/runs/20261227-test-final/report.md#L13-L29), [evaluation.md, typical failures](evaluation.md#typical-failures-on-test)
2. Hit@1 is much higher on test than on dev. Does this show that the system generalises, that the test set is easier, or neither? How would you find out?
   Read: [split.py:37-61](../backend/app/evaluation/split.py#L37-L61), [evaluation.md, limitations](evaluation.md#6-limitations)
3. What exactly does your bootstrap interval cover when the test was run once? Which sources of variation does it miss, and what does [1.000, 1.000] mean?
   Read: [metrics.py:90-108](../backend/app/evaluation/metrics.py#L90-L108), [live-answers.md](../eval/variability/live-answers.md)
4. The same question gave three different answers. No temperature or seed is sent. Why not, what would sending them guarantee, and what would it do to your frozen evaluation?
   Read: [openai_compatible.py:134-146](../backend/app/providers/openai_compatible.py#L134-L146), [live-answers.md](../eval/variability/live-answers.md)
5. Kappa for "faithful" is 0.00 although 11 of 12 grades agree. How is that possible, and why should anyone trust this judge?
   Read: [agreement_v2.md](../eval/runs/20261227-test-final/human/agreement_v2.md), [judge.py:72-86](../backend/app/evaluation/judge.py#L72-L86)
6. The judge gives a status per point and the code computes the grade. Why not ask the model for the grade? What happens when it returns the same point twice, or forgets one?
   Read: [judge.py:233-240](../backend/app/evaluation/judge.py#L233-L240), [judge.py:328-360](../backend/app/evaluation/judge.py#L328-L360)
7. Your own selection rule, fixed before the run, picked the reranker, and you still left it out. Is that not changing the rule after seeing the result? What would have to change for you to take it?
   Read: [retrieval report:18-39](../eval/runs/20261225-retrieval-dev/report.md#L18-L39), [ADR 0013](decisions/0013-retrieval-experiment.md)
8. Prompt G1 raised the share of fully correct answers and was rejected for one more unsafe answer out of 13. Is a rule that can turn on one item a good rule?
   Read: [compare_gen.py:237-246](../backend/app/evaluation/compare_gen.py#L237-L246), [ADR 0015](decisions/0015-g1-near-scope-classes-quiz-b2.md)
9. What does "citation checked" prove, and what does it not prove? Construct an answer that passes the check and is still wrong.
   Read: [pipeline.py:174-208](../backend/app/rag/pipeline.py#L174-L208)
10. There is no similarity threshold, so refusing rests on the model. Why, and how would you choose a threshold without looking at the test set?
    Read: [prompt.py:36-42](../backend/app/rag/prompt.py#L36-L42), [pipeline.py:149-151](../backend/app/rag/pipeline.py#L149-L151)

## Backend

11. A request times out after 45 seconds. What happens to the thread, its slot, the LLM call and the tokens already reserved?
    Read: [runtime.py:125-151](../backend/app/api/runtime.py#L125-L151), [guard.py:232-260](../backend/app/rag/guard.py#L232-L260)
12. Two API processes reserve the last tokens of the daily budget at the same moment. Walk through the transaction. Why an advisory lock, and not a row lock or SERIALIZABLE?
    Read: [guard.py:119-163](../backend/app/rag/guard.py#L119-L163)
13. You run one API worker. Which parts break or become wrong with two, and which already work?
    Read: [Dockerfile.prod:32-36](../backend/Dockerfile.prod#L32-L36), [limits.py:22-56](../backend/app/api/limits.py#L22-L56), [runtime.py:68-107](../backend/app/api/runtime.py#L68-L107)
14. Why is embedding behind a lock while four questions run at once? What does the load test say this costs, and what would you do about it?
    Read: [guard.py:263-275](../backend/app/rag/guard.py#L263-L275), [load-test.md, bottlenecks](load-test.md#bottlenecks-in-order)
15. What goes into the cache key, and what would be served wrongly if one item were missing? Is a language model answer safe to cache for a day?
    Read: [runtime.py:41-65](../backend/app/api/runtime.py#L41-L65), [ask.py:30-46](../backend/app/api/ask.py#L30-L46)
16. Search has no vector index, and every search first counts the rows. When does each of these stop being acceptable, and what would you do then?
    Read: [retrieval.py:81-134](../backend/app/rag/retrieval.py#L81-L134)
17. A clause was amended and the user asks about a date before that. Why refuse in the top 3 but only warn below? What does the user miss in the second case?
    Read: [versioning.py:69-105](../backend/app/rag/versioning.py#L69-L105)
18. Article 219 quotes whole Articles of other laws. How does the parser avoid taking them for its own, and how do you know that no sentence of the source was lost?
    Read: [parser.py:127-145](../backend/app/law/parser.py#L127-L145), [integrity.py:77-105](../backend/app/law/integrity.py#L77-L105)

## DevOps

19. A client sends its own `X-Forwarded-For`. Follow it to the rate limiter. What breaks when a load balancer is put in front of nginx?
    Read: [nginx.conf:73-77](../infra/nginx/nginx.conf#L73-L77), [limits.py:59-78](../backend/app/api/limits.py#L59-L78)
20. CI never loads the embedding model and never calls the language model. What does a green build prove about answer quality, and which regressions can pass?
    Read: [ci.yml:60-67](../.github/workflows/ci.yml#L60-L67), [vectors.py:46-61](../backend/app/evaluation/vectors.py#L46-L61), [parity.py:1-30](../backend/app/evaluation/parity.py#L1-L30)
21. Known HIGH and CRITICAL vulnerabilities remain in the database image. How do you decide whether that is acceptable, and what limits the damage here?
    Read: [image-scan.md](image-scan.md), [compose.prod.yml:13-18](../compose.prod.yml#L13-L18), [compose.prod.yml:231-235](../compose.prod.yml#L231-L235)
22. `init` runs migrations on every start. What happens when a migration fails, and how do you go back to a version that does not know the newest one?
    Read: [compose.prod.yml:67-85](../compose.prod.yml#L67-L85), [runbook.md, update](runbook.md#update-and-going-back-to-an-earlier-version)
23. How do you know that a backup can be restored? What is lost between the backup and `--replace`, and how long is the product down?
    Read: [restore.sh:34-60](../scripts/restore.sh#L34-L60), [backup.sh:15-24](../scripts/backup.sh#L15-L24)
24. Metrics contain no question and no address. Where could high-cardinality or private data still get in, and what stops it?
    Read: [metrics.py:136-162](../backend/app/metrics.py#L136-L162), [nginx.conf:23-25](../infra/nginx/nginx.conf#L23-L25)
25. The load test passes at 8 users with a simulated model. What does that number say about real use, what does it hide, and what is the first bottleneck after a paid plan?
    Read: [run.py:1-15](../infra/loadtest/run.py#L1-L15), [load-test.md](load-test.md), [eval/load/2026-12-28.md](../eval/load/2026-12-28.md)
