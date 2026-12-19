"""Short-lived, operation-bound assertions for the pilot's private IPC API."""
from dataclasses import replace
from secrets import token_urlsafe
from time import time

import jwt
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from chakra import Denied


ISSUER = "urn:chakravyuha:lab"
TOKEN_TYPE = "chakra-grant+jwt"
FIELDS = frozenset(("iss", "aud", "sub", "iat", "exp", "jti", "worker",
                    "actor_epoch", "worker_epoch", "order", "actions"))


class Verifier:
    """The verifier gets a public key and a unique audience for each service boot."""

    def __init__(self, key, audience):
        self.key = Ed25519PublicKey.from_public_bytes(key)
        self.audience = audience
        self.used = {}

    def exchange(self, cell, assertion):
        if type(assertion) is not str or not 1 <= len(assertion) <= 2048:
            raise Denied()
        try:
            decoded = jwt.decode_complete(
                assertion, self.key, algorithms=["EdDSA"], issuer=ISSUER,
                audience=self.audience, options={"require": list(FIELDS), "strict_aud": True},
            )
        except (jwt.InvalidTokenError, ValueError, TypeError, OverflowError):
            raise Denied() from None
        claims = decoded["payload"]
        if (decoded["header"] != {"alg": "EdDSA", "typ": TOKEN_TYPE}
                or set(claims) != FIELDS):
            raise Denied()
        now = time()
        actor, worker = claims["sub"], claims["worker"]
        actions, nonce = claims["actions"], claims["jti"]
        if (any(type(claims[k]) is not int for k in
                ("iat", "exp", "actor_epoch", "worker_epoch", "order"))
                or not claims["iat"] <= now < claims["exp"] <= claims["iat"] + 60
                or not 0 < claims["order"] < 2**63
                or type(actor) is not str or actor not in cell.users
                or type(worker) is not str or worker not in cell.workers
                or type(nonce) is not str or not 20 <= len(nonce) <= 80
                or type(actions) is not list or not 1 <= len(actions) <= 2
                or any(action not in ("STATUS", "NOTIFY") for action in actions)):
            raise Denied()
        user, service = cell.issue(actor), cell.issue(worker)
        if (user.epoch, service.epoch) != (claims["actor_epoch"], claims["worker_epoch"]):
            raise Denied()
        used = {k: exp for k, exp in self.used.get(actor, {}).items() if exp > now}
        if nonce in used or len(used) >= 256:
            raise Denied()
        used[nonce] = claims["exp"]
        self.used[actor] = used
        return (replace(user, expires=claims["exp"]), replace(service, expires=claims["exp"]),
                claims["order"], frozenset(actions))


class LabIssuer:
    """Fixture signer used only by the trusted supervisor. No network issuance route."""

    def __init__(self, private, audience, admin, api):
        self.private, self.audience = private, audience
        self.admin, self.api = admin, api

    def assertion(self, actor, worker, *, order=42, actions=("STATUS",)):
        now = int(time())
        claims = {
            "iss": ISSUER, "aud": self.audience, "sub": actor, "worker": worker,
            "iat": now, "exp": now + 60, "jti": token_urlsafe(24),
            "actor_epoch": self.admin("state", actor)[1],
            "worker_epoch": self.admin("state", worker)[1],
            "order": order, "actions": list(actions),
        }
        return jwt.encode(claims, self.private, algorithm="EdDSA", headers={"typ": TOKEN_TYPE})

    def login(self, actor, worker, *, order=42, actions=("STATUS",)):
        return self.api("exchange", self.assertion(actor, worker, order=order, actions=actions))
