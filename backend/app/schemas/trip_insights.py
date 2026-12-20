from datetime import date

from pydantic import BaseModel


class VisitStats(BaseModel):
    country_count: int
    city_count: int


class CountdownResponse(BaseModel):
    start_date: date | None
    days_left: int | None
    timezone: str
