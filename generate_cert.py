
from pathlib import Path
from datetime import datetime, timedelta, timezone
import ipaddress

from cryptography import x509
from cryptography.x509.oid import NameOID, ExtendedKeyUsageOID
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa


cert_dir = Path(__file__).resolve().parent / "certificates"
cert_dir.mkdir(exist_ok=True)
now = datetime.now(timezone.utc)

# 1. Create our own local Certificate Authority (CA)
ca_key = rsa.generate_private_key(
    public_exponent=65537,
    key_size=2048
)

ca_name = x509.Name([
    x509.NameAttribute(
        NameOID.COMMON_NAME,
        "SCADA HMI Local Development CA"
    )
])

ca_cert = (
    x509.CertificateBuilder()
    .subject_name(ca_name)
    .issuer_name(ca_name)
    .public_key(ca_key.public_key())
    .serial_number(x509.random_serial_number())
    .not_valid_before(now - timedelta(minutes=5))
    .not_valid_after(now + timedelta(days=3650))
    .add_extension(
        x509.BasicConstraints(ca=True, path_length=0),
        critical=True
    )
    .add_extension(
        x509.KeyUsage(
            digital_signature=True,
            content_commitment=False,
            key_encipherment=False,
            data_encipherment=False,
            key_agreement=False,
            key_cert_sign=True,
            crl_sign=True,
            encipher_only=None,
            decipher_only=None
        ),
        critical=True
    )
    .sign(ca_key, hashes.SHA256())
)

# 2. Create the server certificate
server_key = rsa.generate_private_key(
    public_exponent=65537,
    key_size=2048
)

server_name = x509.Name([
    x509.NameAttribute(
        NameOID.COMMON_NAME,
        "scada-hmi.test"
    )
])

server_cert = (
    x509.CertificateBuilder()
    .subject_name(server_name)
    .issuer_name(ca_name)
    .public_key(server_key.public_key())
    .serial_number(x509.random_serial_number())
    .not_valid_before(now - timedelta(minutes=5))
    .not_valid_after(now + timedelta(days=365))
    .add_extension(
        x509.SubjectAlternativeName([
            x509.DNSName("scada-hmi.test"),
            x509.IPAddress(ipaddress.ip_address("127.0.0.1"))
        ]),
        critical=False
    )
    .add_extension(
        x509.BasicConstraints(ca=False, path_length=None),
        critical=True
    )
    .add_extension(
        x509.ExtendedKeyUsage([
            ExtendedKeyUsageOID.SERVER_AUTH
        ]),
        critical=False
    )
    .sign(ca_key, hashes.SHA256())
)

# 3. Save the CA certificate
(cert_dir / "ca-cert.pem").write_bytes(
    ca_cert.public_bytes(serialization.Encoding.PEM)
)

(cert_dir / "ca-cert.cer").write_bytes(
    ca_cert.public_bytes(serialization.Encoding.DER)
)

# 4. Save the CA private key
(cert_dir / "ca-key.pem").write_bytes(
    ca_key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption()
    )
)

# 5. Save the server certificate
(cert_dir / "server-cert.pem").write_bytes(
    server_cert.public_bytes(serialization.Encoding.PEM)
)

# 6. Save the server private key
(cert_dir / "server-key.pem").write_bytes(
    server_key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption()
    )
)

print("SCADA local CA and server certificate created successfully!")
