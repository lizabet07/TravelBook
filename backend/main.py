from fastapi import FastAPI

app = FastAPI(title="TravelBook")


@app.get("/")
def root() -> dict[str, str]:
    return {"message": "TravelBook API"}


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
