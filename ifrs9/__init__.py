"""IFRS 9 / ECL benchmarking extraction pipeline (fully offline, rules-based).

No LLM / external API is used. Extraction is deterministic: a value is either
read from (or derived from) a disclosed figure with a citation, or it is reported
as NOT_DISCLOSED. The pipeline never fabricates data.
"""

__version__ = "0.1.0"
