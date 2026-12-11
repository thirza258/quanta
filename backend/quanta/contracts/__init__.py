"""Shared data contracts across the labs (PRD §9.2, build-queue item 4).

- `schemas`: the `Order`, `Execution` and `Simulation` contracts, one shape for the C++
  order book, the market simulator and the paper-trading simulator.
- `adapters`: pure functions from each source's own records to the contracts. They read
  what the sources already return and store; no source changes its behaviour or format.
- `ids`: the content-addressed `execution_config_id` and `environment_id` of a research
  run.

See docs/RESEARCH_PLATFORM.md, "Shared contracts and stable ids".
"""
