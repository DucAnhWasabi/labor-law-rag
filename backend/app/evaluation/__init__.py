"""Evaluation suite: dataset, dev/test split, review CLI, metrics, LLM judge, runner.

Entry points (run from backend/):

    python -m app.evaluation.split    # assign dev/test once, stratified by type
    python -m app.evaluation.review   # verify draft questions against the law text
    python -m app.evaluation.run      # answer + judge the verified questions of a split
    python -m app.evaluation.report   # metrics with bootstrap 95% CIs from a run
"""
