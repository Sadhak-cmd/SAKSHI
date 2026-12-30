import json
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

KEY_FILE = Path("keys/server.key")  # keys/ is ignored by git


def _key():
    if not KEY_FILE.exists():
        KEY_FILE.parent.mkdir(exist_ok=True)
        KEY_FILE.write_bytes(Ed25519PrivateKey.generate().private_bytes_raw())
    return Ed25519PrivateKey.from_private_bytes(KEY_FILE.read_bytes())


def sign(fields):
    return _key().sign(json.dumps(fields).encode()).hex()


def is_intact(fields, signature):
    try:
        _key().public_key().verify(bytes.fromhex(signature), json.dumps(fields).encode())
        return True
    except InvalidSignature:
        return False
