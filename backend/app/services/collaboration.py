import logging
import os
import re
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from secrets import token_urlsafe
from urllib.parse import urlsplit

from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from app.errors import ApiError
from app.models import TripInvitation, TripMember, User
from app.schemas.collaboration import (
    InvitationCreate, InvitationCreated, InvitationPage, InvitationResponse,
    MemberPage, MemberResponse, MembershipAccepted,
)
from app.schemas.common import Pagination
from app.schemas.trips import CollaboratorRole, TripRole
from app.security import is_local
from app.services.trip_access import load_trip, require_trip_access


logger = logging.getLogger(__name__)
INVITATION_TTL = timedelta(hours=24)
DAILY_TRIP_LIMIT = 25
TOKEN_PATTERN = re.compile(r"[A-Za-z0-9_-]{43}")


def invitation_origin() -> str:
    origin = os.getenv("TRIP_INVITE_FRONTEND_URL", "").strip()
    if not origin and is_local():
        return "http://127.0.0.1:5173"
    parsed = urlsplit(origin)
    schemes = {"https", "http"} if is_local() else {"https"}
    if (
        parsed.scheme not in schemes or not parsed.hostname or parsed.username is not None
        or parsed.path not in ("", "/") or parsed.query or parsed.fragment
    ):
        raise ApiError(503, "invitation_unavailable", "Invitation links are not configured")
    return origin.rstrip("/")


def utc_now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def invitation_unavailable() -> ApiError:
    return ApiError(404, "invitation_unavailable", "Invitation is invalid or unavailable")


def invitation_response(invite: TripInvitation, now: datetime) -> InvitationResponse:
    if invite.revoked_at is not None:
        status = "revoked"
    elif invite.accepted_at is not None:
        status = "accepted"
    elif invite.expires_at <= now:
        status = "expired"
    else:
        status = "active"
    return InvitationResponse(
        id=str(invite.id), trip_id=str(invite.trip_id), role=invite.role,
        recipient_user_id=None if invite.recipient_user_id is None else str(invite.recipient_user_id),
        created_at=invite.created_at.replace(tzinfo=UTC),
        expires_at=invite.expires_at.replace(tzinfo=UTC),
        status=status,
    )


def create_invitation(db: Session, user_id: int, trip_id: int, data: InvitationCreate) -> InvitationCreated:
    require_trip_access(db, user_id, trip_id, "owner", for_update=True)
    origin = invitation_origin()
    now = utc_now()
    recent = db.scalar(select(func.count_big(TripInvitation.id)).where(
        TripInvitation.trip_id == trip_id, TripInvitation.created_at >= now - INVITATION_TTL,
    ))
    if recent >= DAILY_TRIP_LIMIT:
        raise ApiError(429, "rate_limited", "Too many invitations for this trip")
    recipient = int(data.recipient_user_id) if data.recipient_user_id is not None else None
    if recipient is not None and (recipient == user_id or db.get(User, recipient) is None):
        raise ApiError(422, "invalid_invitation_recipient", "Invalid invitation recipient")

    token = token_urlsafe(32)
    invite = TripInvitation(
        trip_id=trip_id, created_by=user_id, role=data.role, recipient_user_id=recipient,
        token_hash=sha256(token.encode("ascii")).digest(), created_at=now, expires_at=now + INVITATION_TTL,
    )
    db.add(invite)
    db.flush()
    result = InvitationCreated(
        **invitation_response(invite, now).model_dump(),
        invite_url=f"{origin}/invite#token={token}",
    )
    db.commit()
    logger.info("Trip invitation created trip_id=%s invitation_id=%s actor_id=%s", trip_id, result.id, user_id)
    return result


def list_invitations(db: Session, user_id: int, trip_id: int, pagination: Pagination) -> InvitationPage:
    require_trip_access(db, user_id, trip_id, "owner")
    query = select(TripInvitation).where(TripInvitation.trip_id == trip_id)
    total = db.scalar(query.with_only_columns(func.count_big(TripInvitation.id)))
    rows = []
    if pagination.offset < total:
        rows = db.scalars(query.order_by(TripInvitation.id).offset(pagination.offset).limit(pagination.limit)).all()
    now = utc_now()
    return InvitationPage(
        items=[invitation_response(row, now) for row in rows],
        total=total, limit=pagination.limit, offset=pagination.offset,
    )


def revoke_invitation(db: Session, user_id: int, trip_id: int, invitation_id: int) -> None:
    require_trip_access(db, user_id, trip_id, "owner", for_update=True)
    invite = db.scalar(select(TripInvitation).where(
        TripInvitation.trip_id == trip_id, TripInvitation.id == invitation_id,
    ))
    if invite is None:
        raise invitation_unavailable()
    if invite.accepted_at is not None:
        raise ApiError(409, "invitation_already_accepted", "Remove the participant to revoke access")
    if invite.revoked_at is None:
        invite.revoked_at = utc_now()
        db.commit()
        logger.info("Trip invitation revoked trip_id=%s invitation_id=%s actor_id=%s", trip_id, invitation_id, user_id)


def accept_invitation(db: Session, user_id: int, token: str) -> MembershipAccepted:
    if not TOKEN_PATTERN.fullmatch(token):
        raise invitation_unavailable()
    digest = sha256(token.encode("ascii")).digest()
    trip_id = db.scalar(select(TripInvitation.trip_id).where(TripInvitation.token_hash == digest))
    if trip_id is None:
        raise invitation_unavailable()
    trip = load_trip(db, trip_id, for_update=True)
    if trip is None:
        raise invitation_unavailable()
    # Reload invitation and membership after taking the trip lock.
    invite = db.scalar(select(TripInvitation).where(TripInvitation.token_hash == digest))
    now = utc_now()
    if invite is None or invite.revoked_at is not None or invite.expires_at <= now or (
        invite.recipient_user_id is not None and invite.recipient_user_id != user_id
    ):
        raise invitation_unavailable()
    member = db.get(TripMember, (trip_id, user_id))
    if invite.accepted_at is not None:
        if invite.accepted_by != user_id or member is None:
            raise invitation_unavailable()
        return MembershipAccepted(trip_id=str(trip_id), access_role=member.role)
    if trip.user_id == user_id:
        raise ApiError(409, "already_trip_owner", "The trip owner does not need an invitation")
    if member is None:
        member = TripMember(trip_id=trip_id, user_id=user_id, role=invite.role)
        db.add(member)
    invite.accepted_at = now
    invite.accepted_by = user_id
    result = MembershipAccepted(trip_id=str(trip_id), access_role=member.role)
    invitation_id = invite.id
    db.commit()
    logger.info("Trip invitation accepted trip_id=%s invitation_id=%s actor_id=%s", trip_id, invitation_id, user_id)
    return result


def member_response(user: User, role: TripRole, joined_at: datetime) -> MemberResponse:
    return MemberResponse(
        user_id=str(user.id), name=user.display_name, role=role, joined_at=joined_at.replace(tzinfo=UTC),
    )


def list_members(db: Session, user_id: int, trip_id: int, pagination: Pagination) -> MemberPage:
    trip, _ = require_trip_access(db, user_id, trip_id, "read")
    query = select(TripMember, User).join(User, TripMember.user_id == User.id).where(TripMember.trip_id == trip_id)
    total = 1 + db.scalar(query.with_only_columns(func.count_big(TripMember.user_id)))
    items = []
    if pagination.offset == 0:
        items.append(member_response(db.get(User, trip.user_id), "owner", trip.created_at))
    remaining = pagination.limit - len(items)
    if remaining and pagination.offset < total:
        rows = db.execute(
            query.order_by(TripMember.user_id).offset(max(0, pagination.offset - 1)).limit(remaining)
        )
        items.extend(member_response(user, member.role, member.joined_at) for member, user in rows)
    return MemberPage(items=items, total=total, limit=pagination.limit, offset=pagination.offset)


def find_member(db: Session, trip_id: int, member_id: int, owner_id: int) -> TripMember:
    if member_id == owner_id:
        raise ApiError(409, "trip_owner_required", "The owner must remain in the trip")
    member = db.get(TripMember, (trip_id, member_id))
    if member is None:
        raise ApiError(404, "trip_member_not_found", "Trip member not found")
    return member


def update_member(
    db: Session, user_id: int, trip_id: int, member_id: int, role: CollaboratorRole,
) -> MemberResponse:
    trip, _ = require_trip_access(db, user_id, trip_id, "owner", for_update=True)
    member = find_member(db, trip_id, member_id, trip.user_id)
    member.role = role
    result = member_response(db.get(User, member_id), role, member.joined_at)
    db.commit()
    logger.info("Trip member role changed trip_id=%s member_id=%s actor_id=%s", trip_id, member_id, user_id)
    return result


def remove_member(db: Session, user_id: int, trip_id: int, member_id: int) -> None:
    trip, _ = require_trip_access(db, user_id, trip_id, "owner", for_update=True)
    db.delete(find_member(db, trip_id, member_id, trip.user_id))
    now = utc_now()
    db.execute(update(TripInvitation).where(
        TripInvitation.trip_id == trip_id,
        TripInvitation.accepted_at.is_(None),
        TripInvitation.revoked_at.is_(None),
        TripInvitation.expires_at > now,
        or_(TripInvitation.recipient_user_id == member_id, TripInvitation.recipient_user_id.is_(None)),
    ).values(revoked_at=now))
    db.commit()
    logger.info("Trip member removed trip_id=%s member_id=%s actor_id=%s", trip_id, member_id, user_id)


def leave_trip(db: Session, user_id: int, trip_id: int) -> None:
    trip, _ = require_trip_access(db, user_id, trip_id, "read", for_update=True)
    db.delete(find_member(db, trip_id, user_id, trip.user_id))
    db.commit()
    logger.info("Trip member left trip_id=%s member_id=%s", trip_id, user_id)
