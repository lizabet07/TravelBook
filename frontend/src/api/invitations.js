
import { request } from './client'

async function getAllPages(path, token) {
    const items = []
    const limit = 100
    let offset = 0

    while (true) {
        const page = await request(
            `${path}?limit=${limit}&offset=${offset}`,
            { token }
        )

        items.push(...page.items)
        offset += page.items.length

        if (
            page.items.length === 0 ||
            offset >= page.total
        ) {
            break
        }
    }

    return items
}

export function getTripMembers(token, tripId) {
    return getAllPages(
        `/trips/${tripId}/members`,
        token
    )
}

export function getTripInvitations(token, tripId) {
    return getAllPages(
        `/trips/${tripId}/invitations`,
        token
    )
}

export function createTripInvitation(
    token,
    tripId,
    data
) {
    return request(`/trips/${tripId}/invitations`, {
        method: 'POST',
        token,
        data
    })
}

export function revokeTripInvitation(
    token,
    tripId,
    invitationId
) {
    return request(
        `/trips/${tripId}/invitations/${invitationId}`,
        {
            method: 'DELETE',
            token
        }
    )
}

export function acceptTripInvitation(token, inviteToken) {
    return request('/trip-invitations/accept', {
        method: 'POST',
        token,
        data: {
            token: inviteToken
        }
    })
}

export function updateTripMember(
    token,
    tripId,
    userId,
    role
) {
    return request(
        `/trips/${tripId}/members/${userId}`,
        {
            method: 'PATCH',
            token,
            data: { role }
        }
    )
}

export function removeTripMember(token, tripId, userId) {
    return request(
        `/trips/${tripId}/members/${userId}`,
        {
            method: 'DELETE',
            token
        }
    )
}

export function leaveTrip(token, tripId) {
    return request(`/trips/${tripId}/members/me`, {
        method: 'DELETE',
        token
    })
}
