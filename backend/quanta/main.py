"""ASGI composition root. Business behavior lives in services and domain modules."""

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

import quanta
from quanta.api.routes import (
    accounts,
    artifacts,
    assistant,
    catalog,
    certificates,
    contracts,
    datasets,
    experiments,
    health,
    lab_jobs,
    labs,
    learning,
    market_sim,
    model_registry,
    research,
    risk,
    simulator,
    strategies,
    streams,
    workbench,
    workspace,
)
from quanta.core import audit
from quanta.core.http import request_guards
from quanta.db.session import initialize
from quanta.domain.errors import DomainError
from quanta.services import labjobs
from quanta.services.experiments import start_workers


@asynccontextmanager
async def lifespan(app):
    initialize()
    audit.prune()
    # Embedded mode only: an external worker (QUANTA_WORKER=external) runs the jobs.
    start_workers()
    labjobs.start_workers()
    yield


app = FastAPI(title="Quanta API", version=quanta.__version__, lifespan=lifespan)
app.middleware("http")(request_guards)
for routes in (
    health,
    accounts,
    catalog,
    learning,
    workspace,
    research,
    experiments,
    strategies,
    artifacts,
    workbench,
    model_registry,
    streams,
    datasets,
    risk,
    simulator,
    market_sim,
    contracts,
    labs,
    lab_jobs,
    assistant,
    certificates,
):
    app.include_router(routes.router)


@app.exception_handler(DomainError)
async def domain_error_response(request: Request, error: DomainError):
    return JSONResponse({"detail": error.detail}, status_code=409 if error.conflict else 422)
