"""
Génération de certificat auto-signé pour le MITM TLS.
Le certificat est créé pour le hostname du serveur Ankama (SNI).
"""

from pathlib import Path
from typing import Tuple

_CERT_DIR = Path(__file__).parent
_CERT_FILE = _CERT_DIR / "mitm_cert.pem"
_KEY_FILE = _CERT_DIR / "mitm_key.pem"


def _generate_cert(hostname: str) -> Tuple[Path, Path]:
    """Génère un certificat auto-signé pour le hostname donné."""
    from cryptography import x509
    from cryptography.x509.oid import NameOID
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.hazmat.backends import default_backend
    import datetime

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048, backend=default_backend())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, hostname)])
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(datetime.datetime.utcnow())
        .not_valid_after(datetime.datetime.utcnow() + datetime.timedelta(days=365))
        .add_extension(x509.SubjectAlternativeName([x509.DNSName(hostname)]), critical=False)
        .sign(key, hashes.SHA256(), default_backend())
    )
    _CERT_DIR.mkdir(parents=True, exist_ok=True)
    _CERT_FILE.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    _KEY_FILE.write_bytes(key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.TraditionalOpenSSL,
        serialization.NoEncryption(),
    ))
    return _CERT_FILE, _KEY_FILE


def get_mitm_cert_paths(hostname: str = "dofusretro-co-production.ankama-games.com") -> Tuple[Path, Path]:
    """
    Retourne les chemins du certificat et clé pour le MITM.
    Génère le certificat si nécessaire.
    """
    if not _CERT_FILE.exists() or not _KEY_FILE.exists():
        _generate_cert(hostname)
    return _CERT_FILE, _KEY_FILE
