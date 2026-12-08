"""Outbound-only TLS 1.3 SPIFFE SAN mTLS client & PKI verification helpers."""

from __future__ import annotations

import ipaddress
import ssl
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID


@dataclass(frozen=True)
class SpiffeCertPair:
    ca_cert_path: Path
    server_cert_path: Path
    server_key_path: Path
    client_cert_path: Path
    client_key_path: Path
    client_spiffe_uri: str


def extract_spiffe_san_uris(cert_pem_or_der: bytes, *, is_der: bool = False) -> list[str]:
    """Parse X.509 SubjectAlternativeName URI values (spiffe://...) deterministically."""
    cert = (
        x509.load_der_x509_certificate(cert_pem_or_der)
        if is_der
        else x509.load_pem_x509_certificate(cert_pem_or_der)
    )
    try:
        san = cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
    except x509.ExtensionNotFound:
        return []
    return [str(uri) for uri in san.get_values_for_type(x509.UniformResourceIdentifier)]


def build_mtls_client_ssl_context(
    *,
    ca_cert_path: Path,
    client_cert_path: Path,
    client_key_path: Path,
) -> ssl.SSLContext:
    """Create strict TLS 1.3 outbound mTLS SSLContext verifying pinned CA & client cert."""
    ctx = ssl.create_default_context(ssl.Purpose.SERVER_AUTH, cafile=str(ca_cert_path))
    ctx.minimum_version = ssl.TLSVersion.TLSv1_3
    ctx.verify_mode = ssl.CERT_REQUIRED
    ctx.check_hostname = True
    ctx.load_cert_chain(certfile=str(client_cert_path), keyfile=str(client_key_path))
    return ctx


def build_mtls_server_ssl_context(
    *,
    ca_cert_path: Path,
    server_cert_path: Path,
    server_key_path: Path,
) -> ssl.SSLContext:
    """Create strict TLS 1.3 Control Plane ingress SSLContext requiring client certs."""
    ctx = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH, cafile=str(ca_cert_path))
    ctx.minimum_version = ssl.TLSVersion.TLSv1_3
    ctx.verify_mode = ssl.CERT_REQUIRED
    ctx.load_cert_chain(certfile=str(server_cert_path), keyfile=str(server_key_path))
    return ctx


def generate_test_spiffe_pki(
    out_dir: Path,
    *,
    org_id: str,
    site_id: str,
    gateway_id: str,
    server_hostname: str = "127.0.0.1",
) -> SpiffeCertPair:
    """Generate real ECDSA P-256 CA + Control Server cert + Edge SPIFFE SAN mTLS client cert."""
    out_dir.mkdir(parents=True, exist_ok=True)
    now = datetime.now(UTC)

    ca_key = ec.generate_private_key(ec.SECP256R1())
    ca_name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "RobotOps Test Root CA")])
    ca_ski = x509.SubjectKeyIdentifier.from_public_key(ca_key.public_key())
    ca_cert = (
        x509.CertificateBuilder()
        .subject_name(ca_name)
        .issuer_name(ca_name)
        .public_key(ca_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=5))
        .not_valid_after(now + timedelta(days=30))
        .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
        .add_extension(
            x509.KeyUsage(
                digital_signature=True,
                content_commitment=False,
                key_encipherment=False,
                data_encipherment=False,
                key_agreement=False,
                key_cert_sign=True,
                crl_sign=True,
                encipher_only=False,
                decipher_only=False,
            ),
            critical=True,
        )
        .add_extension(ca_ski, critical=False)
        .sign(ca_key, hashes.SHA256())
    )

    srv_key = ec.generate_private_key(ec.SECP256R1())
    srv_name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, server_hostname)])
    san_names: list[x509.GeneralName] = [x509.DNSName("localhost")]
    try:
        san_names.append(x509.IPAddress(ipaddress.ip_address(server_hostname)))
    except ValueError:
        san_names.append(x509.DNSName(server_hostname))
    srv_cert = (
        x509.CertificateBuilder()
        .subject_name(srv_name)
        .issuer_name(ca_name)
        .public_key(srv_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=5))
        .not_valid_after(now + timedelta(days=7))
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .add_extension(
            x509.KeyUsage(
                digital_signature=True,
                content_commitment=False,
                key_encipherment=True,
                data_encipherment=False,
                key_agreement=False,
                key_cert_sign=False,
                crl_sign=False,
                encipher_only=False,
                decipher_only=False,
            ),
            critical=True,
        )
        .add_extension(
            x509.ExtendedKeyUsage([x509.oid.ExtendedKeyUsageOID.SERVER_AUTH]),
            critical=False,
        )
        .add_extension(
            x509.AuthorityKeyIdentifier.from_issuer_subject_key_identifier(ca_ski),
            critical=False,
        )
        .add_extension(x509.SubjectAlternativeName(san_names), critical=False)
        .sign(ca_key, hashes.SHA256())
    )

    spiffe_uri = f"spiffe://robotops.sensifai/org/{org_id}/site/{site_id}/gw/{gateway_id}"
    cli_key = ec.generate_private_key(ec.SECP256R1())
    cli_name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, gateway_id)])
    cli_cert = (
        x509.CertificateBuilder()
        .subject_name(cli_name)
        .issuer_name(ca_name)
        .public_key(cli_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=5))
        .not_valid_after(now + timedelta(days=7))
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .add_extension(
            x509.KeyUsage(
                digital_signature=True,
                content_commitment=False,
                key_encipherment=False,
                data_encipherment=False,
                key_agreement=False,
                key_cert_sign=False,
                crl_sign=False,
                encipher_only=False,
                decipher_only=False,
            ),
            critical=True,
        )
        .add_extension(
            x509.ExtendedKeyUsage([x509.oid.ExtendedKeyUsageOID.CLIENT_AUTH]),
            critical=False,
        )
        .add_extension(
            x509.AuthorityKeyIdentifier.from_issuer_subject_key_identifier(ca_ski),
            critical=False,
        )
        .add_extension(
            x509.SubjectAlternativeName([x509.UniformResourceIdentifier(spiffe_uri)]),
            critical=False,
        )
        .sign(ca_key, hashes.SHA256())
    )

    ca_p = out_dir / "ca.crt"
    srv_c = out_dir / "server.crt"
    srv_k = out_dir / "server.key"
    cli_c = out_dir / "client.crt"
    cli_k = out_dir / "client.key"

    ca_p.write_bytes(ca_cert.public_bytes(serialization.Encoding.PEM))
    srv_c.write_bytes(srv_cert.public_bytes(serialization.Encoding.PEM))
    srv_k.write_bytes(
        srv_key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
    )
    cli_c.write_bytes(cli_cert.public_bytes(serialization.Encoding.PEM))
    cli_k.write_bytes(
        cli_key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
    )
    return SpiffeCertPair(
        ca_cert_path=ca_p,
        server_cert_path=srv_c,
        server_key_path=srv_k,
        client_cert_path=cli_c,
        client_key_path=cli_k,
        client_spiffe_uri=spiffe_uri,
    )
