"""COMPAT-01: the v1 wire contract only grows.

`tests/contract/openapi-v1.json` is the accepted v1 contract. A change may add paths,
methods, optional request fields, response fields and enum values. It may not remove a
path or method, remove a request property, make a request field newly required, or
narrow an enum: an older client would break. Such a change needs `/api/v2` and
migration notes (docs/compatibility.md).

After an additive change, refresh the baseline deliberately:
    python -m tests.test_contract --write
"""
import json
import os
import secrets
import sys
from pathlib import Path
from typing import Any

from checks import expect
from pydantic import SecretStr

from app.main import create_app
from app.settings import Settings

BASELINE = Path(__file__).parent / "contract" / "openapi-v1.json"
METHODS = {"get", "put", "post", "delete", "patch"}


def current() -> dict[str, Any]:
    # Built from defaults only, so a developer's SH_* environment cannot change the contract.
    saved = {k: os.environ.pop(k) for k in list(os.environ) if k.startswith("SH_")}
    try:
        app = create_app(Settings(_env_file=None, database_url=SecretStr("sqlite://"),
                                  session_secret=SecretStr(secrets.token_urlsafe(48)),
                                  public_origin="http://testserver", secure_cookies=False,
                                  cookie_name="test-session"))
    finally:
        os.environ.update(saved)
    try:
        return app.openapi()
    finally:
        app.state.engine.dispose()


def resolve(spec: dict[str, Any], schema: dict[str, Any]) -> dict[str, Any]:
    while "$ref" in schema:
        schema = spec["components"]["schemas"][schema["$ref"].rsplit("/", 1)[-1]]
    return schema


def body(spec: dict[str, Any], operation: dict[str, Any]) -> dict[str, Any] | None:
    content = operation.get("requestBody", {}).get("content", {}).get("application/json")
    return resolve(spec, content["schema"]) if content else None


def enums(spec: dict[str, Any], schema: dict[str, Any], prefix: str = "") -> dict[str, set[str]]:
    found: dict[str, set[str]] = {}
    for name, prop in schema.get("properties", {}).items():
        prop = resolve(spec, prop)
        options = prop.get("enum") or [v for v in (resolve(spec, a).get("const") for a in prop.get("anyOf", []))
                                        if v is not None]
        if options:
            found[prefix + name] = {str(o) for o in options}
    return found


def breaking(old: dict[str, Any], new: dict[str, Any]) -> list[str]:
    problems: list[str] = []
    for path, methods in old["paths"].items():
        if path not in new["paths"]:
            problems.append("removed path " + path)
            continue
        for method, operation in methods.items():
            if method not in METHODS:
                continue
            where = method.upper() + " " + path
            if method not in new["paths"][path]:
                problems.append("removed " + where)
                continue
            before, after = body(old, operation), body(new, new["paths"][path][method])
            if before is None:
                if after is not None and new["paths"][path][method]["requestBody"].get("required"):
                    problems.append(where + " now requires a body")
                continue
            if after is None:
                problems.append(where + " no longer accepts a body")
                continue
            for name in set(before.get("properties", {})) - set(after.get("properties", {})):
                problems.append(where + " removed request field " + name)
            for name in set(after.get("required", [])) - set(before.get("required", [])):
                problems.append(where + " newly requires " + name)
            wider = enums(new, after)
            for name, values in enums(old, before).items():
                if name in wider and not values <= wider[name]:
                    problems.append(where + " narrowed " + name + ": dropped " + ",".join(sorted(values - wider[name])))
    return problems


def test_v1_contract_only_grows() -> None:
    expect(BASELINE.exists(), "the accepted v1 contract snapshot is committed")
    problems = breaking(json.loads(BASELINE.read_text(encoding="utf-8")), current())
    expect(not problems, "breaking v1 changes (use /api/v2): " + "; ".join(problems))


def test_the_check_detects_breaking_changes() -> None:
    old = json.loads(BASELINE.read_text(encoding="utf-8"))
    new = json.loads(json.dumps(old))
    path = next(p for p, m in new["paths"].items() if "post" in m and body(new, m["post"]))
    del new["paths"][next(iter(new["paths"]))]
    schema = body(new, new["paths"][path]["post"]) or {}
    schema.setdefault("required", []).append("brand_new_field")
    found = breaking(old, new)
    expect(any(p.startswith("removed path") for p in found), str(found))
    expect(any("newly requires brand_new_field" in p for p in found), str(found))


if __name__ == "__main__" and "--write" in sys.argv:
    BASELINE.parent.mkdir(exist_ok=True)
    BASELINE.write_bytes((json.dumps(current(), indent=1, sort_keys=True) + "\n").encode())
    print("wrote", BASELINE.name)
