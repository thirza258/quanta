"""Hyperparameter optimization (labs M7): search spaces, optimizers and studies.

A study searches a strategy's parameters on validation data only and evaluates the
best configuration once on the untouched test window. None of these modules is in
`provenance.ENGINE_SOURCES`: a study never changes what an ordinary run computes, so
stored runs keep their engine digest. A study's provenance carries its own digest of
these sources (`study.engine_sha256`).
"""
