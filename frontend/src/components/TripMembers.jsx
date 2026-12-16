import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import {
    Users,
    UserPlus,
    Copy,
    Check,
    Crown,
    Pencil,
    Eye,
    X,
    Trash2,
    LogOut
} from 'lucide-react'

import {
    getTripMembers,
    getTripInvitations,
    createTripInvitation,
    revokeTripInvitation,
    updateTripMember,
    removeTripMember,
    leaveTrip
} from '../api/invitations'

import './TripMembers.css'

const roles = {
    owner: 'Владелец',
    editor: 'Редактор',
    viewer: 'Наблюдатель'
}

const invitationStatuses = {
    active: 'Активно',
    expired: 'Истекло',
    accepted: 'Принято',
    revoked: 'Отозвано'
}

function RoleIcon({ role }) {
    if (role === 'owner') {
        return <Crown size={16} />
    }

    if (role === 'editor') {
        return <Pencil size={16} />
    }

    return <Eye size={16} />
}

function TripMembers({ token, tripId, accessRole }) {
    const isOwner = accessRole === 'owner'
    const navigate = useNavigate()

    const [members, setMembers] = useState([])
    const [invitations, setInvitations] = useState([])

    const [loading, setLoading] = useState(true)
    const [busy, setBusy] = useState(false)
    const [error, setError] = useState('')
    const [reload, setReload] = useState(0)

    const [showForm, setShowForm] = useState(false)
    const [role, setRole] = useState('viewer')
    const [recipientId, setRecipientId] = useState('')

    const [inviteUrl, setInviteUrl] = useState('')
    const [copied, setCopied] = useState(false)

    // Загрузка участников и приглашений

    useEffect(() => {
        if (!token || !tripId) return

        let active = true

        async function loadMembers() {
            setLoading(true)
            setError('')

            try {
                const [memberData, invitationData] =
                    await Promise.all([
                        getTripMembers(token, tripId),

                        isOwner
                            ? getTripInvitations(token, tripId)
                            : Promise.resolve([])
                    ])

                if (!active) return

                setMembers(memberData)
                setInvitations(invitationData)

            } catch (err) {
                if (active) {
                    setError(
                        err.message ||
                        'Не удалось загрузить участников.'
                    )
                }
            } finally {
                if (active) {
                    setLoading(false)
                }
            }
        }

        // Выход из совместного путешествия

        async function handleLeaveTrip() {
            if (busy || isOwner) return

            const confirmed = window.confirm(
                'Ты действительно хочешь покинуть это путешествие?'
            )

            if (!confirmed) return

            setBusy(true)
            setError('')

            try {
                await leaveTrip(token, tripId)

                navigate('/trips', {
                    replace: true
                })

            } catch (err) {
                setError(
                    err.message ||
                    'Не удалось покинуть путешествие.'
                )
            } finally {
                setBusy(false)
            }
        }

        loadMembers()

        return () => {
            active = false
        }
    }, [token, tripId, isOwner, reload])

    // Создание приглашения

    async function handleCreateInvitation(event) {
        event.preventDefault()

        if (busy || !isOwner) return

        if (
            role === 'editor' &&
            !/^[1-9]\d*$/.test(recipientId.trim())
        ) {
            setError('Укажи корректный ID пользователя.')
            return
        }

        setBusy(true)
        setError('')
        setInviteUrl('')
        setCopied(false)

        try {
            const data = { role }

            if (role === 'editor') {
                data.recipient_user_id = recipientId.trim()
            }

            const result = await createTripInvitation(
                token,
                tripId,
                data
            )

            setInviteUrl(result.invite_url)
            setRecipientId('')
            setShowForm(false)
            setReload(prev => prev + 1)

        } catch (err) {
            setError(
                err.message ||
                'Не удалось создать приглашение.'
            )
        } finally {
            setBusy(false)
        }
    }

    // Копирование приглашения

    async function handleCopy() {
        try {
            await navigator.clipboard.writeText(inviteUrl)
            setCopied(true)
        } catch {
            setError('Выдели ссылку и скопируй её вручную.')
        }
    }

    // Отзыв приглашения

    async function handleRevoke(invitationId) {
        if (busy || !isOwner) return

        const confirmed = window.confirm(
            'Отозвать это приглашение?'
        )

        if (!confirmed) return

        setBusy(true)
        setError('')

        try {
            await revokeTripInvitation(
                token,
                tripId,
                invitationId
            )

            setInviteUrl('')
            setCopied(false)
            setReload(prev => prev + 1)

        } catch (err) {
            setError(
                err.message ||
                'Не удалось отозвать приглашение.'
            )
        } finally {
            setBusy(false)
        }
    }

    // Изменение роли участника

    async function handleChangeRole(userId, newRole) {
        if (busy || !isOwner) return

        if (!['editor', 'viewer'].includes(newRole)) {
            return
        }

        setBusy(true)
        setError('')

        try {
            await updateTripMember(
                token,
                tripId,
                userId,
                newRole
            )

            setReload(prev => prev + 1)

        } catch (err) {
            setError(
                err.message ||
                'Не удалось изменить роль участника.'
            )
        } finally {
            setBusy(false)
        }
    }

    // Удаление участника

    async function handleRemoveMember(member) {
        if (busy || !isOwner) return

        if (member.role === 'owner') return

        const confirmed = window.confirm(
            `Удалить ${member.name || 'этого участника'} из путешествия?`
        )

        if (!confirmed) return

        setBusy(true)
        setError('')

        try {
            await removeTripMember(
                token,
                tripId,
                member.user_id
            )

            setReload(prev => prev + 1)

        } catch (err) {
            setError(
                err.message ||
                'Не удалось удалить участника.'
            )
        } finally {
            setBusy(false)
        }
    }

    // Выход из совместного путешествия

    async function handleLeaveTrip() {
        if (busy || isOwner) return

        const confirmed = window.confirm(
            'Ты действительно хочешь покинуть это путешествие?'
        )

        if (!confirmed) return

        setBusy(true)
        setError('')

        try {
            await leaveTrip(token, tripId)

            navigate('/trips', {
                replace: true
            })

        } catch (err) {
            setError(
                err.message ||
                'Не удалось покинуть путешествие.'
            )
        } finally {
            setBusy(false)
        }
    }

    return (
        <section className="tm-panel">

            {/* Заголовок */}

            <div className="tm-header">

                <div className="tm-heading">
                    <div className="tm-heading-icon">
                        <Users size={25} />
                    </div>

                    <div>
                        <h2>Участники путешествия</h2>
                        <p>Планируйте приключения вместе</p>
                    </div>
                </div>

                {isOwner && (
                    <button
                        type="button"
                        className="tm-primary"
                        disabled={busy}
                        onClick={() => {
                            setShowForm(prev => !prev)
                            setError('')
                        }}
                    >
                        <UserPlus size={18} />
                        Пригласить друга
                    </button>
                )}

            </div>

            {/* Ошибки */}

            {error && (
                <p className="tm-error" role="alert">
                    {error}
                </p>
            )}

            {/* Форма приглашения */}

            {isOwner && showForm && (
                <form
                    className="tm-form"
                    onSubmit={handleCreateInvitation}
                >
                    <h3>Новое приглашение</h3>

                    <label>
                        Роль участника

                        <select
                            value={role}
                            onChange={event => {
                                setRole(event.target.value)
                                setError('')
                            }}
                        >
                            <option value="viewer">
                                Наблюдатель
                            </option>

                            <option value="editor">
                                Редактор
                            </option>
                        </select>
                    </label>

                    <p className="tm-hint">
                        {role === 'viewer'
                            ? 'Друг сможет просматривать путешествие.'
                            : 'Друг сможет просматривать и редактировать путешествие.'}
                    </p>

                    {role === 'editor' && (
                        <label>
                            ID пользователя

                            <input
                                type="text"
                                inputMode="numeric"
                                placeholder="Введите ID друга"
                                value={recipientId}
                                required
                                onChange={event =>
                                    setRecipientId(event.target.value)
                                }
                            />
                        </label>
                    )}

                    <button
                        className="tm-primary"
                        type="submit"
                        disabled={busy}
                    >
                        {busy
                            ? 'Создаём приглашение...'
                            : 'Создать приглашение'}
                    </button>
                </form>
            )}

            {/* Созданная ссылка */}

            {isOwner && inviteUrl && (
                <div className="tm-invite-success">

                    <h3>
                        <Check size={19} />
                        Приглашение создано
                    </h3>

                    <p>
                        Скопируй ссылку и отправь другу.
                        Она действует 24 часа и используется один раз.
                    </p>

                    <div className="tm-link-row">

                        <input
                            value={inviteUrl}
                            readOnly
                            onFocus={event => event.target.select()}
                        />

                        <button
                            type="button"
                            className="tm-primary"
                            onClick={handleCopy}
                        >
                            {copied
                                ? <Check size={18} />
                                : <Copy size={18} />}

                            {copied
                                ? 'Скопировано'
                                : 'Копировать'}
                        </button>

                    </div>

                </div>
            )}

            {/* Список участников */}

            <div className="tm-members">

                {loading && (
                    <p className="tm-hint">
                        Загружаем участников...
                    </p>
                )}

                {!loading && members.length === 0 && (
                    <p className="tm-hint">
                        Участников пока нет.
                    </p>
                )}

                {!loading && members.map(member => (
                    <article
                        className="tm-member"
                        key={member.user_id}
                    >

                        <div className="tm-avatar">
                            {(member.name || '?')
                                .charAt(0)
                                .toUpperCase()}
                        </div>

                        <div className="tm-member-info">
                            <strong>{member.name}</strong>

                            <span>
                                ID: {member.user_id}
                            </span>
                        </div>

                        {isOwner && member.role !== 'owner' ? (
                            <div className="tm-member-actions">

                                <select
                                    className="tm-role-select"
                                    value={member.role}
                                    disabled={busy}
                                    onChange={event =>
                                        handleChangeRole(
                                            member.user_id,
                                            event.target.value
                                        )
                                    }
                                    aria-label={`Изменить роль ${member.name}`}
                                >
                                    <option value="editor">
                                        Редактор
                                    </option>

                                    <option value="viewer">
                                        Наблюдатель
                                    </option>
                                </select>

                                <button
                                    type="button"
                                    className="tm-remove-member"
                                    disabled={busy}
                                    onClick={() =>
                                        handleRemoveMember(member)
                                    }
                                    title="Удалить участника"
                                    aria-label="Удалить участника"
                                >
                                    <Trash2 size={18} />
                                </button>

                            </div>
                        ) : (
                            <span className={`tm-role ${member.role}`}>
                                <RoleIcon role={member.role} />
                                {roles[member.role] || member.role}
                            </span>
                        )}

                    </article>
                ))}

            </div>

            {/* Выход из путешествия */}

            {!isOwner && (
                <div className="tm-leave-section">

                    <button
                        type="button"
                        className="tm-leave-button"
                        disabled={busy}
                        onClick={handleLeaveTrip}
                    >
                        <LogOut size={18} />
                        Покинуть путешествие
                    </button>

                </div>
            )}

            {/* Список приглашений */}

            {isOwner && invitations.length > 0 && (
                <div className="tm-invitations">

                    <h3>Мои приглашения</h3>

                    {invitations.map(invitation => (
                        <article
                            className="tm-invitation"
                            key={invitation.id}
                        >

                            <div>
                                <strong>
                                    {roles[invitation.role]}
                                </strong>

                                <p>
                                    Действует до:{' '}
                                    {new Date(
                                        invitation.expires_at
                                    ).toLocaleString('ru-RU')}
                                </p>

                                {invitation.recipient_user_id && (
                                    <p>
                                        Получатель: {invitation.recipient_user_id}
                                    </p>
                                )}
                            </div>

                            <span
                                className={`tm-invite-status ${invitation.status}`}
                            >
                                {invitationStatuses[invitation.status]}
                            </span>

                            {invitation.status === 'active' && (
                                <button
                                    type="button"
                                    className="tm-revoke"
                                    disabled={busy}
                                    onClick={() =>
                                        handleRevoke(invitation.id)
                                    }
                                    title="Отозвать приглашение"
                                    aria-label="Отозвать приглашение"
                                >
                                    <X size={18} />
                                </button>
                            )}

                        </article>
                    ))}

                </div>
            )}

        </section>
    )
}

export default TripMembers
