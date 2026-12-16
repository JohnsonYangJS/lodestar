"""Agent Card 签名：JCS(RFC 8785) 规范化 + JWS(RFC 7515) 签发/核验。

范围说明（MVP）：
- 规范化实现覆盖常见 JSON 类型（对象键按 UTF-16 排序、紧凑分隔、字符串/数字按 JSON
  规则）。完整 RFC 8785 的极端数字序列化不在本 MVP 内；签名与验签共用同一函数，
  因而自洽。
- 字段剔除只做"移除 signatures 与值为 None 的字段"。A2A 规范要求的 proto
  field-presence（默认值剔除）需按 a2a.proto 实现，此处留作后续增强。
- 验签只证明完整性与持钥，不证明密钥归属组织，也不证明 Agent 输出可靠。
"""

from __future__ import annotations

import base64
import json
import urllib.request
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, ed25519, padding, rsa, utils


# ---------------------------------------------------------------------------
# base64url 工具
# ---------------------------------------------------------------------------

def b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def b64url_decode(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def b64u_int(n: int, size: int) -> str:
    return b64url(n.to_bytes(size, "big"))


# ---------------------------------------------------------------------------
# JCS 风格规范化
# ---------------------------------------------------------------------------

def _canonical(value: Any) -> str:
    if value is None or isinstance(value, bool) or isinstance(value, (int, float, str)):
        return json.dumps(value, ensure_ascii=False, separators=(",", ":"),
                          allow_nan=False)
    if isinstance(value, list):
        return "[" + ",".join(_canonical(v) for v in value) + "]"
    if isinstance(value, dict):
        keys = sorted(value.keys(), key=lambda k: str(k).encode("utf-16-be"))
        return "{" + ",".join(
            json.dumps(str(k), ensure_ascii=False) + ":" + _canonical(value[k])
            for k in keys
        ) + "}"
    raise TypeError(f"无法规范化的类型: {type(value).__name__}")


def canonical_payload(card: dict[str, Any]) -> bytes:
    """移除 signatures 与 None 值字段后做确定性规范化，返回 UTF-8 字节。"""
    clean = {k: v for k, v in card.items()
             if k != "signatures" and v is not None}
    return _canonical(clean).encode("utf-8")


# ---------------------------------------------------------------------------
# JWK <-> cryptography 公钥
# ---------------------------------------------------------------------------

def public_key_from_jwk(jwk: dict[str, Any]):
    kty = jwk.get("kty")
    if kty == "EC" and jwk.get("crv") == "P-256":
        x = int.from_bytes(b64url_decode(jwk["x"]), "big")
        y = int.from_bytes(b64url_decode(jwk["y"]), "big")
        return ec.EllipticCurvePublicNumbers(x, y, ec.SECP256R1()).public_key()
    if kty == "RSA":
        n = int.from_bytes(b64url_decode(jwk["n"]), "big")
        e = int.from_bytes(b64url_decode(jwk["e"]), "big")
        return rsa.RSAPublicNumbers(e, n).public_key()
    if kty == "OKP" and jwk.get("crv") == "Ed25519":
        return ed25519.Ed25519PublicKey.from_public_bytes(b64url_decode(jwk["x"]))
    raise ValueError(f"不支持的 JWK: kty={kty}, crv={jwk.get('crv')}")


def load_jwks(path_or_dict: str | dict | None) -> dict[str, dict[str, Any]]:
    """返回 {kid: jwk}。支持本地 JSON 文件、JWKS dict 或 None。"""
    if not path_or_dict:
        return {}
    if isinstance(path_or_dict, dict):
        doc = path_or_dict
    else:
        with open(path_or_dict, "r", encoding="utf-8") as f:
            doc = json.load(f)
    keys = doc.get("keys", []) if isinstance(doc, dict) else []
    return {k["kid"]: k for k in keys if isinstance(k, dict) and "kid" in k}


# ---------------------------------------------------------------------------
# 签发
# ---------------------------------------------------------------------------

def sign_card(
    card: dict[str, Any],
    private_key_pem_path: str,
    kid: str,
    jku: str | None = None,
) -> dict[str, Any]:
    """用 P-256 私钥以 ES256 签发卡片，返回带 signatures 的新卡片（不改原对象）。"""
    with open(private_key_pem_path, "rb") as f:
        key = serialization.load_pem_private_key(f.read(), password=None)
    if not isinstance(key, ec.EllipticCurvePrivateKey) or not isinstance(
        key.curve, ec.SECP256R1
    ):
        raise ValueError("当前 sign_card 仅支持 P-256 私钥 (ES256)")

    header: dict[str, Any] = {"alg": "ES256", "typ": "JOSE", "kid": kid}
    if jku:
        header["jku"] = jku
    protected_b64 = b64url(json.dumps(header, ensure_ascii=False,
                                       separators=(",", ":")).encode("utf-8"))
    payload_b64 = b64url(canonical_payload(card))
    signing_input = f"{protected_b64}.{payload_b64}".encode("ascii")
    der_sig = key.sign(signing_input, ec.ECDSA(hashes.SHA256()))
    r, s = utils.decode_dss_signature(der_sig)
    raw_sig = r.to_bytes(32, "big") + s.to_bytes(32, "big")

    out = dict(card)
    out["signatures"] = list(card.get("signatures", [])) + [{
        "protected": protected_b64,
        "signature": b64url(raw_sig),
    }]
    return out


# ---------------------------------------------------------------------------
# 核验
# ---------------------------------------------------------------------------

def _verify_one(sig: dict[str, Any], payload: bytes,
                trusted: dict[str, dict[str, Any]],
                allow_remote_jwks: bool = False) -> tuple[bool, str]:
    try:
        protected = json.loads(b64url_decode(sig["protected"]))
    except Exception as exc:  # noqa: BLE001
        return False, f"protected 解码失败: {exc}"

    alg = protected.get("alg")
    kid = protected.get("kid")
    if alg in (None, "none") or str(alg).startswith("HS"):
        return False, f"不安全或缺失的 alg: {alg}"
    if not kid:
        return False, "protected 缺少 kid"

    jwk = trusted.get(kid)
    if jwk is None:
        # 退路 1：签名内嵌 jwk
        embedded = sig.get("header", {}).get("jwk") if isinstance(sig.get("header"), dict) else None
        if embedded:
            jwk = embedded
        # 退路 2：jku 指向的远端 JWKS（默认关闭，避免 SSRF）
        elif allow_remote_jwks and protected.get("jku"):
            try:
                with urllib.request.urlopen(protected["jku"], timeout=5) as resp:
                    jwk = load_jwks(json.loads(resp.read().decode("utf-8"))).get(kid)
            except Exception as exc:  # noqa: BLE001
                return False, f"jku 拉取失败: {exc}"
    if jwk is None:
        return False, f"找不到 kid={kid} 的公钥（可提供 --jwks）"

    try:
        key = public_key_from_jwk(jwk)
    except Exception as exc:  # noqa: BLE001
        return False, f"公钥解析失败: {exc}"

    signing_input = f"{sig['protected']}.{b64url(payload)}".encode("ascii")
    raw_sig = b64url_decode(sig["signature"])
    try:
        if alg == "ES256":
            if len(raw_sig) != 64:
                return False, "ES256 签名长度应为 64 字节"
            r = int.from_bytes(raw_sig[:32], "big")
            s = int.from_bytes(raw_sig[32:], "big")
            key.verify(utils.encode_dss_signature(r, s), signing_input,
                       ec.ECDSA(hashes.SHA256()))
        elif alg == "RS256":
            key.verify(raw_sig, signing_input, padding.PKCS1v15(), hashes.SHA256())
        elif alg == "EdDSA":
            key.verify(raw_sig, signing_input)
        else:
            return False, f"不支持的 alg: {alg}"
        return True, f"验签通过 (alg={alg}, kid={kid})"
    except (InvalidSignature, ValueError, TypeError) as exc:
        return False, f"验签失败 (alg={alg}, kid={kid}): {exc}"


def verify_card(
    card: dict[str, Any],
    jwks: str | dict | None = None,
    allow_remote_jwks: bool = False,
) -> dict[str, Any]:
    """返回 {status, verified_count, details}。"""
    sigs = card.get("signatures") or []
    if not sigs:
        return {"status": "unsigned", "verified_count": 0,
                "details": ["卡片未携带 signatures"]}

    trusted = load_jwks(jwks)
    payload = canonical_payload(card)
    details: list[str] = []
    ok = 0
    for i, sig in enumerate(sigs):
        good, msg = _verify_one(sig, payload, trusted, allow_remote_jwks)
        details.append(f"#{i + 1}: {msg}")
        if good:
            ok += 1
    if ok:
        status = "verified"
    elif any("找不到 kid" in d for d in details):
        status = "no_key"
    else:
        status = "failed"
    return {"status": status, "verified_count": ok, "details": details}
