
from datetime import datetime

from pydantic import BaseModel

from app.schemas.attractions import AttractionResponse


class FavoriteResponse(BaseModel):
    attraction: AttractionResponse
    created_at: datetime


class FavoritePage(BaseModel):
    items: list[FavoriteResponse]
    total: int
    limit: int
    offset: int
