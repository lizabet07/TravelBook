from pydantic import AwareDatetime, BaseModel


class PhotoResponse(BaseModel):
    id: str
    caption: str | None
    created_at: AwareDatetime
    content_url: str


class PhotoPage(BaseModel):
    items: list[PhotoResponse]
    total: int
    limit: int
    offset: int
