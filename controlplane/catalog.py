"""Identity and canonical encoding for registered skill generations."""

import hashlib
import json


# Existing generation IDs and approvals are bound to this original release.
LEGACY_BUNDLE_SHA256 = "5134b2f5fbef06f6a514b8822203dd34294a50cbd5e4cc46ee26c7654803c884"


class CatalogError(ValueError):
    pass


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"),
                      allow_nan=False).encode()
