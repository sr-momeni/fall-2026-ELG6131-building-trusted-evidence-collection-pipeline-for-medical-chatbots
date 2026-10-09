# Contributing
Use small feature branches and pull requests describing the problem, change, and validation. Keep generated evidence and secrets out of commits. Document source provenance and any new configuration.

Run `python -m unittest discover -s tests -v` before submitting code changes. Add tests for meaningful behavior, especially provenance preservation, duplicate handling, chunk boundaries, and metric correctness. Label unfinished stages clearly; do not report planned capabilities as implemented.

