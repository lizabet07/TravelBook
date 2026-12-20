from fastapi import FastAPI, Response, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException

from app import security
from app.db import get_engine
from app.errors import (
    handle_database_error,
    handle_http_error,
    handle_validation_error,
)
from app.routers.attractions import router as attractions_router
from app.routers.auth import router as auth_router
from app.routers.catalog import router as catalog_router
from app.routers.collaboration import router as collaboration_router
from app.routers.expenses import router as expenses_router
from app.routers.favorites import router as favorites_router
from app.routers.maps import router as maps_router
from app.routers.packing_items import router as packing_items_router
from app.routers.photos import router as photos_router
from app.routers.plan_items import router as plan_items_router
from app.routers.reviews import router as reviews_router
from app.routers.trip_insights import router as trip_insights_router
from app.routers.trips import router as trips_router
from app.services.photos import photo_cleanup_lifespan
from app.routers.expenses import categories_router

app = FastAPI(title="TravelBook", lifespan=photo_cleanup_lifespan)

app.state.auth_allowed_origins = security.allowed_origins()
app.state.login_limiter = security.LoginLimiter()
app.state.invitation_limiter = security.InvitationLimiter()


app.add_middleware(
    CORSMiddleware,
    allow_origins=app.state.auth_allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type", "If-Match", "X-CSRF-Protection"],
    expose_headers=["Content-Disposition", "ETag", "Retry-After"],
)


app.add_exception_handler(HTTPException, handle_http_error)
app.add_exception_handler(RequestValidationError, handle_validation_error)
app.add_exception_handler(SQLAlchemyError, handle_database_error)


app.include_router(auth_router)
app.include_router(trips_router)
app.include_router(plan_items_router)
app.include_router(packing_items_router)
app.include_router(expenses_router)
app.include_router(categories_router)
app.include_router(trip_insights_router)
app.include_router(attractions_router)
app.include_router(photos_router)
app.include_router(maps_router)
app.include_router(catalog_router)
app.include_router(collaboration_router)
app.include_router(favorites_router)
app.include_router(reviews_router)


@app.get("/")
def root() -> dict[str, str]:
    return {"message": "TravelBook API"}


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get(
    "/health/db",
    responses={503: {"description": "Database unavailable"}},
)
def database_health(response: Response) -> dict[str, str]:
    try:
        with get_engine().connect() as connection:
            connection.execute(text("SELECT 1")).scalar_one()
    except SQLAlchemyError:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {"status": "unavailable"}

    return {"status": "ok"}