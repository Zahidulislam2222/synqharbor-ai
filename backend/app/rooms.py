"""Rooms and threads: channels every member can read, private direct conversations
between two members, and one level of replies.

Authorization: the database's row-level security limits every query to the caller's
workspaces. It does not separate members inside a workspace, so direct rooms are
private only because every read and write here checks participation. Any new code
that reads `Message` by workspace (exports, search, assistant context) must filter
`room_id` the same way; the workspace overview reads only the general conversation.
Direct messages never appear in its activity feed either (their audit actions use a
`direct.` prefix that the overview excludes).

Known exposure: the live update stream tells every member that *some* message or room
changed, not which, so members can see that private activity happened and when.

Limits: `max_messages` applies to each conversation separately, so a busy private
conversation can never block the general one or a channel. Channel creation and direct
conversation creation take the workspace lock, so the channel cap holds and a repeated
"open conversation" request returns the same room. There is deliberately no
workspace-wide total: removing and re-inviting a member starts a new conversation with
its own allowance; storage growth is bounded by membership changes, which only owners make.
"""
from collections.abc import Callable, Iterable, Iterator
from typing import Annotated, Any, NoReturn

from fastapi import Depends, FastAPI
from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from .coordination import lock_workspace
from .models import Membership, Mention, Message, Room, RoomMember, User
from .outbox import emit
from .schemas import MentionsRead, RoomInput, RoomMessageInput
from .settings import Settings

DIRECT_AUDIT_PREFIX = "direct."


def visible_room(db: Session, workspace_id: str, room_id: str, user: User,
                 reject: Callable[[int, str], NoReturn]) -> Room:
    room = db.get(Room, room_id)
    if room is None or room.workspace_id != workspace_id:
        reject(404, "not_found")
    if room.kind == "direct" and db.get(RoomMember, (room.id, user.id)) is None:
        reject(404, "not_found")  # indistinguishable from a missing room
    return room


def record_mentions(db: Session, workspace_id: str, message: Message, mentioned: list[str], room: Room | None,
                    author: User, reject: Callable[[int, str], NoReturn]) -> None:
    """Store mentions of members who can see `message`; anyone else is invalid input.
    In a private conversation only the other participant can be mentioned. Takes the
    workspace lock first, so the membership check cannot interleave with a removal
    (which deletes that member's mentions under the same lock)."""
    if not mentioned:
        return
    lock_workspace(db, workspace_id)
    for person in sorted(set(mentioned)):
        if person == author.id or db.get(Membership, (workspace_id, person)) is None:
            reject(422, "invalid_input")
        if room is not None and room.kind == "direct" and db.get(RoomMember, (room.id, person)) is None:
            reject(422, "invalid_input")
        db.add(Mention(message_id=message.id, user_id=person, workspace_id=workspace_id))


def close_direct_rooms(db: Session, workspace_id: str, user_id: str) -> None:
    """Called when a member is removed: their mentions here are deleted, they leave every
    private conversation, and each one is closed (no new messages; a later conversation
    with the same person starts fresh, so a returning member never sees what was said
    while they were away)."""
    db.execute(delete(Mention).where(Mention.workspace_id == workspace_id, Mention.user_id == user_id))
    for participant in list(db.scalars(select(RoomMember).where(RoomMember.workspace_id == workspace_id,
                                                                 RoomMember.user_id == user_id))):
        room = db.get(Room, participant.room_id)
        if room is not None:
            room.direct_key = None
        db.delete(participant)


def install_room_routes(app: FastAPI, config: Settings, database: Callable[[], Iterator[Session]],
                        actor: Callable[..., User], member: Callable[..., Membership],
                        audit: Callable[[Session, str, User, str, str], None],
                        reject: Callable[[int, str], NoReturn]) -> None:
    prefix = config.api_prefix + "/workspaces/{workspace_id}/rooms"

    def names(db: Session, ids: Iterable[str]) -> dict[str, str]:
        wanted = sorted(set(ids))
        if not wanted:
            return {}
        # An empty name means a former member; the interface supplies the wording.
        return {str(i): str(n) for i, n in db.execute(select(User.id, User.name).where(User.id.in_(wanted)))}

    @app.get(prefix)
    def list_rooms(workspace_id: str, user: Annotated[User, Depends(actor)],
                   db: Annotated[Session, Depends(database, scope="function")]) -> list[dict[str, Any]]:
        member(db, workspace_id, user)
        channels = db.scalars(select(Room).where(Room.workspace_id == workspace_id, Room.kind == "channel")
                              .order_by(Room.created_at).limit(config.list_limit)).all()
        direct = db.scalars(select(Room).join(RoomMember, RoomMember.room_id == Room.id)
                            .where(Room.workspace_id == workspace_id, Room.kind == "direct",
                                   RoomMember.user_id == user.id)
                            .order_by(Room.created_at).limit(config.list_limit)).all()
        others: dict[str, str] = {}
        if direct:
            others = {str(r): str(u) for r, u in db.execute(select(RoomMember.room_id, RoomMember.user_id).where(
                RoomMember.room_id.in_([r.id for r in direct]), RoomMember.user_id != user.id))}
        people = names(db, others.values())
        result: list[dict[str, Any]] = [{"id": r.id, "kind": "channel", "name": r.name, "open": True}
                                        for r in channels]
        for room in direct:
            other = others.get(room.id, "")
            result.append({"id": room.id, "kind": "direct", "name": people.get(other, ""), "open": bool(other),
                           "member_id": other or None})
        return result

    @app.post(prefix, status_code=201)
    def create_room(workspace_id: str, payload: RoomInput, user: Annotated[User, Depends(actor)],
                    db: Annotated[Session, Depends(database, scope="function")]) -> dict[str, str]:
        lock_workspace(db, workspace_id)
        if payload.kind == "channel":
            member(db, workspace_id, user, {"owner", "developer"})
            if not payload.name or payload.with_user:
                reject(422, "invalid_input")
            count = db.scalar(select(func.count()).select_from(Room).where(Room.workspace_id == workspace_id,
                                                                          Room.kind == "channel"))
            if count and count >= config.max_rooms:
                reject(409, "collection_limit")
            room = Room(workspace_id=workspace_id, kind="channel", name=payload.name, created_by=user.id)
            db.add(room)
            db.flush()
            audit(db, workspace_id, user, "room.created", room.id)
            return {"id": room.id}
        member(db, workspace_id, user)
        other = payload.with_user
        if not other or payload.name or other == user.id or db.get(Membership, (workspace_id, other)) is None:
            reject(422, "invalid_input")
        key = ":".join(sorted([user.id, other]))
        existing = db.scalar(select(Room.id).where(Room.workspace_id == workspace_id, Room.direct_key == key))
        if existing:
            return {"id": existing}
        room = Room(workspace_id=workspace_id, kind="direct", direct_key=key, created_by=user.id)
        db.add(room)
        db.flush()
        for participant in (user.id, other):
            db.add(RoomMember(room_id=room.id, user_id=participant, workspace_id=workspace_id))
        audit(db, workspace_id, user, DIRECT_AUDIT_PREFIX + "room.created", room.id)
        return {"id": room.id}

    @app.get(prefix + "/{room_id}/messages")
    def room_messages(workspace_id: str, room_id: str, user: Annotated[User, Depends(actor)],
                      db: Annotated[Session, Depends(database, scope="function")],
                      thread: str | None = None) -> list[dict[str, Any]]:
        member(db, workspace_id, user)
        room = visible_room(db, workspace_id, room_id, user, reject)
        query = select(Message).where(Message.room_id == room.id,
                                      Message.parent_id == thread if thread else Message.parent_id.is_(None))
        rows = list(db.scalars(query.order_by(Message.created_at.desc(), Message.id.desc())
                               .limit(config.list_limit)))
        people = names(db, [m.user_id for m in rows])
        replies: dict[str, int] = {}
        if not thread and rows:
            counted = db.execute(select(Message.parent_id, func.count()).where(
                Message.parent_id.in_([m.id for m in rows])).group_by(Message.parent_id)).all()
            replies = {str(parent): int(total) for parent, total in counted}
        return [{"id": m.id, "text": m.text, "name": people.get(m.user_id, ""),
                 "created_at": m.created_at, "replies": replies.get(m.id, 0)} for m in reversed(rows)]

    @app.post(prefix + "/{room_id}/messages", status_code=201)
    def post_room_message(workspace_id: str, room_id: str, payload: RoomMessageInput,
                          user: Annotated[User, Depends(actor)],
                          db: Annotated[Session, Depends(database, scope="function")]) -> dict[str, str]:
        member(db, workspace_id, user, {"owner", "developer", "client"})
        room = visible_room(db, workspace_id, room_id, user, reject)
        if room.kind == "direct":
            # Serializes with member removal, which closes the conversation under the same lock.
            lock_workspace(db, workspace_id)
        if room.kind == "direct" and db.scalar(select(func.count()).select_from(RoomMember)
                                               .where(RoomMember.room_id == room.id)) != 2:
            reject(409, "conversation_closed")
        if payload.parent_id:
            parent = db.get(Message, payload.parent_id)
            if parent is None or parent.room_id != room.id or parent.parent_id is not None:
                reject(422, "invalid_input")
        count = db.scalar(select(func.count()).select_from(Message).where(Message.room_id == room.id))
        if count and count >= config.max_messages:
            reject(409, "collection_limit")
        message = Message(workspace_id=workspace_id, user_id=user.id, text=payload.text, room_id=room.id,
                          parent_id=payload.parent_id)
        db.add(message)
        db.flush()
        record_mentions(db, workspace_id, message, payload.mentions, room, user, reject)
        action = (DIRECT_AUDIT_PREFIX if room.kind == "direct" else "") + "message.created"
        audit(db, workspace_id, user, action, message.id)
        return {"id": message.id}

    mentions_path = config.api_prefix + "/workspaces/{workspace_id}/mentions"

    @app.get(mentions_path)
    def list_mentions(workspace_id: str, user: Annotated[User, Depends(actor)],
                      db: Annotated[Session, Depends(database, scope="function")]) -> list[dict[str, Any]]:
        member(db, workspace_id, user)
        rows = db.execute(select(Mention, Message).join(Message, Message.id == Mention.message_id)
                          .where(Mention.workspace_id == workspace_id, Mention.user_id == user.id)
                          .order_by(Mention.read, Mention.created_at.desc())
                          .limit(config.list_limit)).all()
        rooms = {r.id: r for r in db.scalars(select(Room).where(
            Room.id.in_({m.room_id for _, m in rows if m.room_id})))} if rows else {}
        people = names(db, [m.user_id for _, m in rows])
        result: list[dict[str, Any]] = []
        for mention, message in rows:
            room = rooms.get(message.room_id or "")
            if room is not None and room.kind == "direct" and db.get(RoomMember, (room.id, user.id)) is None:
                continue  # the conversation closed; its messages are no longer the reader's to see
            result.append({"message_id": message.id, "room_id": message.room_id, "parent_id": message.parent_id,
                           "room_kind": room.kind if room else None, "room_name": room.name if room else None,
                           "author": people.get(message.user_id, ""), "created_at": message.created_at,
                           "excerpt": message.text[:config.mention_excerpt_chars], "read": mention.read})
        return result

    @app.post(mentions_path + "/read")
    def read_mentions(workspace_id: str, payload: MentionsRead, user: Annotated[User, Depends(actor)],
                      db: Annotated[Session, Depends(database, scope="function")]) -> dict[str, int]:
        member(db, workspace_id, user)
        query = update(Mention).where(Mention.workspace_id == workspace_id, Mention.user_id == user.id,
                                      Mention.read.is_(False))
        if payload.message_ids:
            query = query.where(Mention.message_id.in_(payload.message_ids))
        changed = db.execute(query.values(read=True).execution_options(synchronize_session=False))
        marked = int(getattr(changed, "rowcount", 0) or 0)
        if marked:
            emit(db, workspace_id, Mention.__tablename__)  # other tabs refresh their unread count
        return {"marked": marked}

