from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from attendance_backend.api.v1.router import router

app = FastAPI(title="School Attendance API")
app.include_router(router, prefix="/api/v1")


@app.exception_handler(RequestValidationError)
async def validation_error(request, exc):
    # Avoid echoing credentials from malformed requests.
    return JSONResponse(status_code=422, content={"detail": "Invalid request data"})
