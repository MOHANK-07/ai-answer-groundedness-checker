from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError
from starlette.middleware.trustedhost import TrustedHostMiddleware

from grounded import CheckError

from . import service
from .schemas import Submission

app = FastAPI(title="GroundCheck")
app.add_middleware(
    TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"]
)


@app.exception_handler(RequestValidationError)
@app.exception_handler(ValidationError)
async def invalid(_, exc):
    return JSONResponse(
        {
            "detail": "Enter a question and a readable answer within the character limits."
        },
        422,
    )


@app.exception_handler(CheckError)
async def evaluation_failed(_, exc):
    if str(exc).startswith("Expected 1"):
        return JSONResponse({"detail": str(exc)}, 422)
    return JSONResponse(
        {
            "detail": service.issue(exc)
            or "Verification stopped. Check the wording and retry with one claim per sentence."
        },
        502,
    )


@app.exception_handler(Exception)
async def failed(_, exc):
    return JSONResponse(
        {"detail": "GroundCheck could not complete the request. Please retry."}, 500
    )


@app.get("/api/health")
def health():
    return {"mode": service.mode()}


@app.get("/api/policy")
def policy():
    rules = [s for s in service.policy().splitlines() if s.strip()]
    # Key copy by source text so a changed policy never gets a stale paraphrase.
    plain = {
        "Unused lamps may be returned within 30 days of delivery.": "You can return unused lamps within 30 days of delivery.",
        "The customer pays return postage.": "You pay the return postage.",
        "Refunds take 7 business days.": "Allow 7 business days for your refund.",
        "Engraved lamps cannot be returned.": "We do not accept returns of engraved lamps.",
    }
    return {"rules": rules, "plain": [plain.get(r, r) for r in rules]}


@app.get("/api/test-cases")
def cases():
    return service.cases()


@app.post("/api/evaluate")
def evaluate(submission: Submission):
    return service.evaluate(submission)


@app.post("/api/test-cases/{name}/run")
def run_case(name: str):
    for case in service.cases():
        if case["name"] == name:
            return service.run_case(case)
    raise HTTPException(404, "Unknown test case.")


dist = Path("frontend/dist")
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True))
