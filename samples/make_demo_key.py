"""一次性生成 demo 签名密钥、JWKS 与签名样例卡（仅用于本地演示，非真实密钥）。

注意：生成的私钥 samples/keys/demo_private.pem 已被 .gitignore 排除，绝不入版本库。
公开仓库只保留公钥 JWKS 与已签名样例卡，任何人可离线核验，但无法伪造签名。
"""

import json
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec

from lodestar.signing import b64u_int, sign_card

HERE = Path(__file__).resolve().parent
KEYS = HERE / "keys"
KEYS.mkdir(parents=True, exist_ok=True)

key = ec.generate_private_key(ec.SECP256R1())
pem = key.private_bytes(
    serialization.Encoding.PEM,
    serialization.PrivateFormat.PKCS8,
    serialization.NoEncryption(),
)
(KEYS / "demo_private.pem").write_bytes(pem)

pub = key.public_key().public_numbers()
jwks = {
    "keys": [{
        "kty": "EC",
        "crv": "P-256",
        "kid": "demo-key-1",
        "alg": "ES256",
        "use": "sig",
        "x": b64u_int(pub.x, 32),
        "y": b64u_int(pub.y, 32),
    }]
}
(KEYS / "jwks.json").write_text(json.dumps(jwks, indent=2) + "\n", encoding="utf-8")

card = json.loads((HERE / "agent-cards" / "finance.json").read_text(encoding="utf-8"))
signed = sign_card(
    card,
    str(KEYS / "demo_private.pem"),
    "demo-key-1",
    jku="https://example.com/.well-known/jwks.json",
)
(HERE / "agent-cards" / "finance.signed.json").write_text(
    json.dumps(signed, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print("generated:", KEYS / "demo_private.pem", KEYS / "jwks.json",
      HERE / "agent-cards" / "finance.signed.json")
