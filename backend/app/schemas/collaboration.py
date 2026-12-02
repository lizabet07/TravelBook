from typing import Annotated, Literal, Self

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, SecretStr, model_validator

from app.schemas.common import DatabaseId
from app.schemas.trips import CollaboratorRole, TripRole


class InvitationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: CollaboratorRole = "viewer"
    recipient_user_id: DatabaseId | None = None

    @model_validator(mode="after")
    def check_target(self) -> Self:
        if self.role == "editor" and self.recipient_user_id is None:
            raise ValueError("An editor invitation requires a registered recipient")
        return self


class InvitationAccept(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: Annotated[SecretStr, Field(min_length=43, max_length=43)]


class InvitationResponse(BaseModel):
    id: str
    trip_id: str
    role: CollaboratorRole
    recipient_user_id: str | None
    created_at: AwareDatetime
    expires_at: AwareDatetime
    status: Literal["active", "accepted", "revoked", "expired"]


class InvitationCreated(InvitationResponse):
    invite_url: str


class InvitationPage(BaseModel):
    items: list[InvitationResponse]
    total: int
    limit: int
    offset: int


class MembershipAccepted(BaseModel):
    trip_id: str
    access_role: CollaboratorRole


class MemberRoleUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: CollaboratorRole


class MemberResponse(BaseModel):
    user_id: str
    name: str
    role: TripRole
    joined_at: AwareDatetime


class MemberPage(BaseModel):
    items: list[MemberResponse]
    total: int
    limit: int
    offset: int
