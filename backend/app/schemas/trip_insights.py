from datetime import date

from pydantic import BaseModel


class VisitStats(BaseModel):
    country_count: int
    city_count: int


class CountdownResponse(BaseModel):
    start_date: date
    days_left: int
    timezone: str