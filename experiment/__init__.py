"""The NoMention experiment pipeline: generate, mask, judge.

Every stage runs from the repository root as a module:

    python -m experiment.generate   # stage 1: one responder, one condition
    python -m experiment.mask       # stage 2: mask the user's trait in every answer
    python -m experiment.judge      # stage 3: one judge, one condition
    python -m experiment.run_grid   # stages 1 and 3 over a grid of models, languages and fields

Paths such as Responses/, Masked/, Judgments/ and data/ are relative to the
repository root, so run every command from there.
"""
