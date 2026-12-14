"""FastAPI entry point for the demo's authenticated reports."""

import os
import sqlite3
from pathlib import Path

from dotenv import dotenv_values
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from app.answers import answer_question, notice
from app.auth import COOKIE_NAME, SESSION_LIFETIME_SECONDS, Sessions
from app.planner import ModelCall, PlanningError, gemini_model_call, plan_question
from app.reports import DEMO_DATE, institute_name, payments_received, pending_fees, read_only_connection


ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / "app" / "static"


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: str = Field(min_length=1, max_length=128)
    password: str = Field(min_length=1, max_length=512)


class QuestionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    question: str = Field(min_length=1, max_length=1000)


def create_app(data_dir: Path = ROOT / "data", model_call: ModelCall | None = None) -> FastAPI:
    env = {**dotenv_values(ROOT / ".env"), **os.environ}
    sessions = Sessions(env)
    secure_setting = (env.get("SESSION_COOKIE_SECURE") or "false").lower()
    if secure_setting not in {"true", "false"}:
        raise ValueError("Set SESSION_COOKIE_SECURE to true or false.")
    secure = secure_setting == "true"
    databases = {
        "institute_a": data_dir / "institute_a.sqlite",
        "institute_b": data_dir / "institute_b.sqlite",
    }
    start = DEMO_DATE.replace(day=1)
    app = FastAPI(title="Ask Your CRM")
    app.mount("/assets", StaticFiles(directory=STATIC), name="assets")
    api_key = (env.get("GOOGLE_API_KEY") or "").strip()
    if model_call is None and api_key:
        model_call = gemini_model_call(api_key, env.get("GEMINI_MODEL") or "gemini-3.5-flash-lite")

    @app.middleware("http")
    async def prevent_caching(request: Request, call_next):
        response = await call_next(request)
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    async def require_institute(request: Request) -> str:
        institute_id = sessions.institute_for(request.cookies.get(COOKIE_NAME))
        if institute_id is None:
            raise HTTPException(status_code=401, detail="Sign in to view a report.")
        return institute_id

    @app.get("/", include_in_schema=False)
    def browser_view():
        return FileResponse(STATIC / "index.html")

    @app.get("/api/session")
    def current_session(institute_id: str = Depends(require_institute)):
        with read_only_connection(databases[institute_id]) as db:
            name = institute_name(db)
        return {
            "institute_name": name,
            "reporting_date": DEMO_DATE.isoformat(),
            "timezone": "Asia/Kolkata",
        }

    @app.post("/api/login")
    async def login(body: LoginRequest, request: Request, response: Response):
        owner = sessions.authenticate(body.username, body.password)
        if owner is None:
            raise HTTPException(status_code=401, detail="Invalid username or password.")
        sessions.revoke(request.cookies.get(COOKIE_NAME))
        token = sessions.issue(owner)
        response.set_cookie(
            COOKIE_NAME,
            token,
            max_age=SESSION_LIFETIME_SECONDS,
            path="/api",
            secure=secure,
            httponly=True,
            samesite="strict",
        )
        return {"institute_id": owner.institute_id}

    @app.post("/api/logout", status_code=204)
    async def logout(request: Request):
        sessions.revoke(request.cookies.get(COOKIE_NAME))
        response = Response(status_code=204)
        response.delete_cookie(
            COOKIE_NAME, path="/api", secure=secure, httponly=True, samesite="strict"
        )
        return response

    @app.get("/api/reports/pending-fees")
    def pending_fees_report(institute_id: str = Depends(require_institute)):
        with read_only_connection(databases[institute_id]) as db:
            return pending_fees(db, start, DEMO_DATE)

    @app.get("/api/reports/payments-received")
    def payments_received_report(institute_id: str = Depends(require_institute)):
        with read_only_connection(databases[institute_id]) as db:
            return payments_received(db, start, DEMO_DATE)

    @app.post("/api/question")
    def question(body: QuestionRequest, institute_id: str = Depends(require_institute)):
        if model_call is None:
            result = notice("error", "provider_unavailable", "english")
            return JSONResponse({**result, "provider_attempts": 0}, status_code=503)
        try:
            plan = plan_question(model_call, body.question, DEMO_DATE)
        except PlanningError as error:
            result = notice("error", error.reason, "english", error.usage)
            result["provider_attempts"] = error.provider_attempts
            return JSONResponse(result, status_code=error.status_code)
        try:
            result = answer_question(plan, databases[institute_id])
            return {**result, "provider_attempts": plan.provider_attempts}
        except sqlite3.Error:
            result = notice("error", "report_unavailable", plan.decision.language, plan.usage)
            return JSONResponse({**result, "provider_attempts": plan.provider_attempts}, status_code=503)

    return app
