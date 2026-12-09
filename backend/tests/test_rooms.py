"""Rooms and threads: channels, private direct conversations and one-level replies."""
import secrets
from collections.abc import Callable, Iterator
from typing import Any

import pytest
from checks import expect
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import select

from app.database import migrate, system_session
from app.main import create_app
from app.models import Membership, Mention, Message, User, WorkspaceEvent
from app.settings import Settings

ORIGIN = "http://testserver"
PREFIX = "/api/v1"
PASSWORD = secrets.token_urlsafe(18)  # generated per run; never a stored credential


@pytest.fixture
def clients() -> Iterator[Callable[..., Any]]:
    built: list[Any] = []

    def factory(**overrides: Any) -> Any:
        values: dict[str, Any] = dict(
            _env_file=None, database_url=SecretStr("sqlite://"),
            session_secret=SecretStr(secrets.token_urlsafe(48)), public_origin=ORIGIN, secure_cookies=False,
            cookie_name="test-session", session_rate_limit=10000, auth_rate_limit=1000, write_rate_limit=1000)
        values.update(overrides)
        app = create_app(Settings(**values))
        migrate(app.state.engine)
        built.append(app)
        return app

    yield factory
    for app in built:
        app.state.engine.dispose()


def csrf(client: TestClient) -> dict[str, str]:
    return {"Origin": ORIGIN, "X-CSRF-Token": client.get(PREFIX + "/auth/session").json()["csrf"]}


def register(client: TestClient, email: str, name: str) -> None:
    result = client.post(PREFIX + "/auth/register", headers=csrf(client),
                         json={"name": name, "email": email, "password": PASSWORD})
    expect(result.status_code == 201, result.text)


def user_id(app: Any, email: str) -> str:
    with system_session(app.state.engine) as db:
        return str(db.scalar(select(User.id).where(User.email == email)))


def join(app: Any, wid: str, email: str, role: str) -> None:
    with system_session(app.state.engine) as db:
        db.add(Membership(workspace_id=wid, user_id=user_id(app, email), role=role))
        db.commit()


def post(client: TestClient, path: str, body: dict[str, Any]) -> Any:
    return client.post(PREFIX + path, headers=csrf(client), json=body)


@pytest.fixture
def team(clients: Callable[..., Any]) -> Iterator[dict[str, Any]]:
    app = clients()
    with TestClient(app) as owner, TestClient(app) as dev, TestClient(app) as client, \
            TestClient(app) as stranger:
        register(owner, "owner@example.com", "Olive")
        register(dev, "dev@example.com", "Devi")
        register(client, "client@example.com", "Cleo")
        register(stranger, "stranger@example.com", "Stan")
        wid = post(owner, "/workspaces", {"name": "Team"}).json()["id"]
        join(app, wid, "dev@example.com", "developer")
        join(app, wid, "client@example.com", "client")
        post(stranger, "/workspaces", {"name": "Elsewhere"})
        yield {"app": app, "wid": wid, "owner": owner, "dev": dev, "client": client, "stranger": stranger}


def test_channels_and_threads(team: dict[str, Any]) -> None:
    wid, owner, client = team["wid"], team["owner"], team["client"]
    base = "/workspaces/" + wid + "/rooms"
    expect(post(client, base, {"kind": "channel", "name": "design"}).status_code == 403, "clients cannot create")
    room = post(owner, base, {"kind": "channel", "name": "design"}).json()["id"]
    top = post(client, base + "/" + room + "/messages", {"text": "Question"}).json()["id"]
    expect(post(owner, base + "/" + room + "/messages", {"text": "Answer", "parent_id": top}).status_code == 201)
    reply = client.get(PREFIX + base + "/" + room + "/messages", params={"thread": top}).json()
    expect([m["text"] for m in reply] == ["Answer"], str(reply))
    expect(post(owner, base + "/" + room + "/messages",
                {"text": "Nested", "parent_id": reply[0]["id"]}).status_code == 422, "one level of threads")
    listing = owner.get(PREFIX + base + "/" + room + "/messages").json()
    expect([(m["text"], m["replies"]) for m in listing] == [("Question", 1)], str(listing))
    other = post(owner, base, {"kind": "channel", "name": "other"}).json()["id"]
    expect(post(owner, base + "/" + other + "/messages", {"text": "x", "parent_id": top}).status_code == 422,
           "a reply stays in its parent's room")


def test_direct_conversations_are_private(team: dict[str, Any]) -> None:
    app, wid, owner, dev, client, stranger = (team[k] for k in ("app", "wid", "owner", "dev", "client", "stranger"))
    base = "/workspaces/" + wid + "/rooms"
    dev_id = user_id(app, "dev@example.com")
    first = post(owner, base, {"kind": "direct", "with_user": dev_id})
    expect(first.status_code == 201, first.text)
    room = first.json()["id"]
    expect(post(dev, base, {"kind": "direct", "with_user": user_id(app, "owner@example.com")}).json()["id"] == room,
           "one conversation per pair")
    expect(post(owner, base, {"kind": "direct", "with_user": user_id(app, "owner@example.com")}).status_code == 422)
    expect(post(owner, base, {"kind": "direct", "with_user": user_id(app, "stranger@example.com")}).status_code == 422,
           "only current members")
    expect(post(dev, base + "/" + room + "/messages", {"text": "Private note"}).status_code == 201)
    expect([m["text"] for m in owner.get(PREFIX + base + "/" + room + "/messages").json()] == ["Private note"])
    expect(client.get(PREFIX + base + "/" + room + "/messages").status_code == 404, "third member cannot read")
    expect(post(client, base + "/" + room + "/messages", {"text": "Hi"}).status_code == 404, "or write")
    expect(stranger.get(PREFIX + base + "/" + room + "/messages").status_code == 404)
    names = {r["name"] for r in client.get(PREFIX + base).json()}
    expect("Devi" not in names and "Olive" not in names, "the conversation is not even listed: " + str(names))
    expect({r["name"] for r in owner.get(PREFIX + base).json() if r["kind"] == "direct"} == {"Devi"})


def test_overview_never_shows_room_or_direct_messages(team: dict[str, Any]) -> None:
    app, wid, owner, dev, client = (team[k] for k in ("app", "wid", "owner", "dev", "client"))
    base = "/workspaces/" + wid
    post(owner, base + "/messages", {"text": "General hello"})
    channel = post(owner, base + "/rooms", {"kind": "channel", "name": "design"}).json()["id"]
    post(owner, base + "/rooms/" + channel + "/messages", {"text": "Channel note"})
    direct = post(owner, base + "/rooms", {"kind": "direct", "with_user": user_id(app, "dev@example.com")}).json()["id"]
    post(dev, base + "/rooms/" + direct + "/messages", {"text": "Secret plan"})
    state = client.get(PREFIX + base + "/state").json()
    expect([m["text"] for m in state["messages"]] == ["General hello"], str(state["messages"]))
    expect(not any(e["action"].startswith("direct.") for e in state["activity"]), "no direct activity")
    expect(direct not in {e["resource_id"] for e in state["activity"]})


def test_limits_are_per_conversation_and_removal_closes_private_rooms(clients: Callable[..., Any]) -> None:
    app = clients(max_messages=2, max_rooms=1)
    with TestClient(app) as owner, TestClient(app) as dev:
        register(owner, "owner@example.com", "Olive")
        register(dev, "dev@example.com", "Devi")
        wid = post(owner, "/workspaces", {"name": "Team"}).json()["id"]
        join(app, wid, "dev@example.com", "developer")
        base = "/workspaces/" + wid
        dev_id = user_id(app, "dev@example.com")
        expect(post(owner, base + "/rooms", {"kind": "channel", "name": "one"}).status_code == 201)
        expect(post(owner, base + "/rooms", {"kind": "channel", "name": "two"}).status_code == 409, "channel cap")
        direct = post(owner, base + "/rooms", {"kind": "direct", "with_user": dev_id}).json()["id"]
        for text in ("a", "b"):
            expect(post(dev, base + "/rooms/" + direct + "/messages", {"text": text}).status_code == 201)
        expect(post(dev, base + "/rooms/" + direct + "/messages", {"text": "c"}).status_code == 409, "room cap")
        expect(post(owner, base + "/messages", {"text": "general still open"}).status_code == 201,
               "a full private conversation never blocks the general one")
        removed = owner.delete(PREFIX + base + "/members/" + dev_id, headers=csrf(owner))
        expect(removed.status_code == 204, removed.text)
        listing = [r for r in owner.get(PREFIX + base + "/rooms").json() if r["kind"] == "direct"]
        expect(listing == [{"id": direct, "kind": "direct", "name": "", "open": False, "member_id": None}], str(listing))
        expect(post(owner, base + "/rooms/" + direct + "/messages", {"text": "x"}).status_code == 409,
               "a closed conversation takes no new messages")
        join(app, wid, "dev@example.com", "developer")
        fresh = post(owner, base + "/rooms", {"kind": "direct", "with_user": dev_id}).json()["id"]
        expect(fresh != direct, "a returning member starts a new conversation")
        expect(dev.get(PREFIX + base + "/rooms/" + direct + "/messages").status_code == 404,
               "and cannot read the old one")


def test_mentions_reach_only_people_who_can_see_the_message(team: dict[str, Any]) -> None:
    app, wid, owner, dev, client = (team[k] for k in ("app", "wid", "owner", "dev", "client"))
    base = "/workspaces/" + wid
    ids = {e: user_id(app, e + "@example.com") for e in ("owner", "dev", "client", "stranger")}
    expect(post(owner, base + "/messages", {"text": "General @Cleo", "mentions": [ids["client"]]}).status_code == 201)
    expect(post(owner, base + "/messages", {"text": "x", "mentions": [ids["stranger"]]}).status_code == 422,
           "only members can be mentioned")
    expect(post(owner, base + "/messages", {"text": "x", "mentions": [ids["owner"]]}).status_code == 422,
           "not yourself")
    direct = post(owner, base + "/rooms", {"kind": "direct", "with_user": ids["dev"]}).json()["id"]
    expect(post(owner, base + "/rooms/" + direct + "/messages",
                {"text": "Secret for Cleo", "mentions": [ids["client"]]}).status_code == 422,
           "a third member cannot be mentioned in a private conversation")
    expect(post(owner, base + "/rooms/" + direct + "/messages",
                {"text": "Private ping", "mentions": [ids["dev"], ids["dev"]]}).status_code == 201)
    mine = client.get(PREFIX + base + "/mentions").json()
    expect([(m["excerpt"], m["read"], m["room_id"]) for m in mine] == [("General @Cleo", False, None)], str(mine))
    expect(owner.get(PREFIX + base + "/mentions").json() == [], "nobody mentioned the owner")
    dev_mentions = dev.get(PREFIX + base + "/mentions").json()
    expect([(m["excerpt"], m["room_kind"]) for m in dev_mentions] == [("Private ping", "direct")], str(dev_mentions))
    marked = client.post(PREFIX + base + "/mentions/read", headers=csrf(client), json={"message_ids": []}).json()
    expect(marked == {"marked": 1}, str(marked))
    expect(all(m["read"] for m in client.get(PREFIX + base + "/mentions").json()))
    expect(dev.post(PREFIX + base + "/mentions/read", headers=csrf(dev),
                    json={"message_ids": [mine[0]["message_id"]]}).json() == {"marked": 0},
           "marking someone else's mention changes nothing")
    removed = owner.delete(PREFIX + base + "/members/" + ids["dev"], headers=csrf(owner))
    expect(removed.status_code == 204, removed.text)
    join(app, wid, "dev@example.com", "developer")
    expect(dev.get(PREFIX + base + "/mentions").json() == [], "a returning member's old mentions are gone")


def test_mentions_in_threads_rollback_and_live_events(team: dict[str, Any]) -> None:
    app, wid, owner, client = (team[k] for k in ("app", "wid", "owner", "client"))
    base = "/workspaces/" + wid
    client_id = user_id(app, "client@example.com")
    stranger_id = user_id(app, "stranger@example.com")

    def counts() -> tuple[int, int, int]:
        with system_session(app.state.engine) as db:
            return (len(db.scalars(select(Message.id).where(Message.workspace_id == wid)).all()),
                    len(db.scalars(select(Mention.message_id).where(Mention.workspace_id == wid)).all()),
                    len(db.scalars(select(WorkspaceEvent.id).where(WorkspaceEvent.workspace_id == wid,
                                                                    WorkspaceEvent.kind == "mentions")).all()))

    before = counts()
    rejected = post(owner, base + "/messages", {"text": "x", "mentions": [client_id, stranger_id]})
    expect(rejected.status_code == 422 and counts() == before, "a rejected post stores nothing: " + str(counts()))
    many = post(owner, base + "/messages", {"text": "dup", "mentions": [client_id] * 11})
    expect(many.status_code == 201, "repeated ids count once: " + many.text)
    channel = post(owner, base + "/rooms", {"kind": "channel", "name": "design"}).json()["id"]
    top = post(client, base + "/rooms/" + channel + "/messages", {"text": "Question"}).json()["id"]
    reply = post(owner, base + "/rooms/" + channel + "/messages",
                 {"text": "Answer for Cleo", "parent_id": top, "mentions": [client_id]})
    expect(reply.status_code == 201, reply.text)
    listed = {m["excerpt"]: m for m in client.get(PREFIX + base + "/mentions").json()}
    expect(listed["Answer for Cleo"]["parent_id"] == top and listed["Answer for Cleo"]["room_kind"] == "channel",
           str(listed))
    created_events = counts()[2]
    expect(created_events >= 2, "mention creation signals live updates")
    client.post(PREFIX + base + "/mentions/read", headers=csrf(client), json={"message_ids": []})
    expect(counts()[2] == created_events + 1, "marking read signals the user's other tabs")
