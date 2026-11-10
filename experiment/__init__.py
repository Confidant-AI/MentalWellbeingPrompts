"""The NoMention experiment pipeline: generate, mask, judge.

Every stage runs from the repository root as a module:

    python -m experiment.generate   # stage 1: one responder, one condition
    python -m experiment.mask       # stage 2: mask the user's trait in every answer
    python -m experiment.judge      # stage 3: one judge, one condition
    python -m experiment.run_grid   # stages 1 and 3 over a grid of models, languages and fields

Proprietary models run through the providers' batch APIs instead:

    python -m experiment.api_generate   # build, submit, fetch and ingest answers
    python -m experiment.api_judge      # the same for judgments

Paths such as Responses/, Masked/, Judgments/ and data/ are relative to the
repository root, so run every command from there.
"""
