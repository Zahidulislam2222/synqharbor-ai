# Compatibility policy (COMPAT-01)

The public API is versioned in its path (`/api/v1`). Within a version the contract only
grows, so an older browser tab or script keeps working while a release rolls out.

| Change | Allowed in v1? |
|---|---|
| New path, method, optional request field, response field or enum value | Yes |
| Removing a path, method or request field | No — needs `/api/v2` |
| Making a request field required, or accepting fewer enum values | No — needs `/api/v2` |
| Changing a field's meaning or type | No — needs `/api/v2` |

`backend/tests/test_contract.py` enforces the first four rows. It compares the
running API with the accepted snapshot `backend/tests/contract/openapi-v1.json`
and fails on any breaking difference. After an additive change, the snapshot is
refreshed on purpose in the same commit. Meaning and type changes still need review.

**Clients.** The browser application is served together with the API it was built
for. A tab left open across a release keeps calling v1, which still accepts its
requests. Clients ignore response fields they do not know.

**Events.** The live update stream sends only a cursor and a resource kind. New kinds
may appear; clients treat an unknown kind as "something changed" and refresh.

**Database.** Migrations are additive (expand first). A column or table is removed only
after no deployed release reads it, in a later release with its own backup.

**A new version.** Breaking changes ship under `/api/v2` next to v1, with migration
notes in the changelog. v1 keeps working until its retirement date, which is announced
in the changelog.

Maintained by [Zahidul Islam](https://github.com/Zahidulislam2222). See the
[API contract](api.md) and the [documentation index](README.md).
