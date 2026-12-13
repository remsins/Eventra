from fastapi import FastAPI


app = FastAPI(
    title="Event Ticket Booking System API",
    version="0.1.0",
)


@app.get("/health", tags=["Health"])
def health_check() -> dict[str, str]:
    """Report whether the API process is responding."""
    return {"status": "ok"}
