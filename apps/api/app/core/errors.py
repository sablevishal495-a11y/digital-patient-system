"""One error shape for the whole API: a code, a safe message and a request ID."""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException

# Messages are plain English for API users. The web app translates the code instead.
MESSAGES: dict[str, tuple[int, str]] = {
    "invalid_request": (422, "Some of the information sent is missing or not valid."),
    "not_found": (404, "Not found."),
    "method_not_allowed": (405, "This action is not available here."),
    "untrusted_origin": (403, "The request did not come from this website."),
    "csrf_failed": (403, "The security check failed. Reload the page and try again."),
    "not_signed_in": (401, "Please log in."),
    "session_locked": (423, "The screen is locked. Enter your password to continue."),
    "role_not_chosen": (403, "Choose a role first."),
    "not_allowed": (403, "Your role does not allow this."),
    "invalid_credentials": (401, "The username or password is not correct."),
    "invalid_code": (401, "The code is not correct or was already used."),
    "invalid_otp_or_pin": (401, "The code or PIN is not correct."),
    "login_step_expired": (401, "This login step has expired. Start again."),
    "too_many_attempts": (429, "Too many attempts. Wait a while and try again."),
    "service_unavailable": (503, "The service is not available right now. Nothing was saved."),
    "server_error": (500, "Something went wrong. Nothing was saved."),
}


class ErrorDetail(BaseModel):
    code: str
    message: str
    request_id: str
    fields: list[str] | None = None


class ErrorBody(BaseModel):
    error: ErrorDetail


class AppError(Exception):
    def __init__(self, code: str, headers: dict[str, str] | None = None) -> None:
        super().__init__(code)
        self.code = code
        self.headers = headers


def error_response(
    code: str,
    request_id: str,
    headers: dict[str, str] | None = None,
    fields: list[str] | None = None,
) -> JSONResponse:
    status, message = MESSAGES[code]
    detail = ErrorDetail(code=code, message=message, request_id=request_id, fields=fields)
    return JSONResponse(
        ErrorBody(error=detail).model_dump(exclude_none=True), status_code=status, headers=headers
    )


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(request: Request, exc: AppError) -> JSONResponse:
        return error_response(exc.code, request.state.request_id, exc.headers)

    @app.exception_handler(RequestValidationError)
    async def _validation(request: Request, exc: RequestValidationError) -> JSONResponse:
        # The default answer repeats what was typed, which could be a password. Name fields only.
        fields = sorted({str(e["loc"][-1]) for e in exc.errors() if e.get("loc")})
        return error_response("invalid_request", request.state.request_id, fields=fields)

    @app.exception_handler(HTTPException)
    async def _http(request: Request, exc: HTTPException) -> JSONResponse:
        code = {404: "not_found", 405: "method_not_allowed"}.get(exc.status_code, "invalid_request")
        return error_response(code, request.state.request_id)
