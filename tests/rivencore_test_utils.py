import contextlib
import datetime
import tempfile
import time
import unittest
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from aioquic import tls
from aioquic.buffer import UINT_VAR_MAX, Buffer, encode_uint_var  # noqa: F401
from aioquic.quic.configuration import (
    SMALLEST_MAX_DATAGRAM_SIZE,
    QuicConfiguration,
)
from aioquic.quic.connection import QuicConnection
from aioquic.quic.events import (  # noqa: F401
    DatagramFrameReceived,
    QuicEvent,
    StopSendingReceived,
    StreamDataReceived,
    StreamReset,
)
from aioquic.quic.logger import QuicLogger
from aioquic.quic.recovery import QuicPacketPacer
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa

SERVER_ADDR = ("2.3.4.5", 4433)
CLIENT_ADDR = ("1.2.3.4", 1234)


class TestCase(unittest.TestCase):
    @contextlib.contextmanager
    def assertRaisesMessage(
        self, expected_exception: type[Exception], expected_message: str
    ) -> Iterator[None]:
        with self.assertRaises(expected_exception) as context:
            yield
        self.assertEqual(str(context.exception), expected_message)


def _make_server_certificate() -> tuple[str, str]:
    directory = tempfile.TemporaryDirectory()
    directory_path = Path(directory.name)
    certfile = directory_path / "server.pem"
    keyfile = directory_path / "server-key.pem"

    key = rsa.generate_private_key(public_exponent=65537, key_size=3072)
    name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "localhost")])
    now = datetime.datetime.now(datetime.UTC)
    certificate = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(1)
        .not_valid_before(now - datetime.timedelta(days=1))
        .not_valid_after(now + datetime.timedelta(days=10))
        .add_extension(
            x509.SubjectAlternativeName([x509.DNSName("localhost")]), critical=False
        )
        .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
        .sign(key, hashes.SHA256())
    )
    certfile.write_bytes(certificate.public_bytes(serialization.Encoding.PEM))
    keyfile.write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
    )
    # Keep the temporary directory alive for the test process.
    _CERTIFICATE_DIRECTORIES.append(directory)
    return str(certfile), str(keyfile)


_CERTIFICATE_DIRECTORIES: list[tempfile.TemporaryDirectory[str]] = []
SERVER_CERTFILE, SERVER_KEYFILE = _make_server_certificate()


def _disable_packet_pacing(connection: QuicConnection) -> None:
    class DummyPacketPacer(QuicPacketPacer):
        def __init__(self) -> None:
            super().__init__(max_datagram_size=SMALLEST_MAX_DATAGRAM_SIZE)

        def next_send_time(self, now: float) -> float | None:
            return None

    connection._loss._pacer = DummyPacketPacer()


def _disable_hybrid_key_share(connection: QuicConnection) -> None:
    real_initialize = connection._initialize

    def patched_initialize(peer_cid: bytes) -> None:
        real_initialize(peer_cid)
        connection.tls._supported_groups = [
            group
            for group in connection.tls._supported_groups
            if group != tls.Group.X25519MLKEM768
        ]

    connection._initialize = patched_initialize  # type: ignore[method-assign]


@contextlib.contextmanager
def client_and_server(
    client_options: dict[str, Any] | None = None,
    server_options: dict[str, Any] | None = None,
) -> Iterator[tuple[QuicConnection, QuicConnection]]:
    client_configuration = QuicConfiguration(
        is_client=True, quic_logger=QuicLogger(), **(client_options or {})
    )
    client_configuration.load_verify_locations(cafile=SERVER_CERTFILE)
    client = QuicConnection(configuration=client_configuration)
    client._ack_delay = 0
    _disable_packet_pacing(client)
    _disable_hybrid_key_share(client)

    server_configuration = QuicConfiguration(
        is_client=False, quic_logger=QuicLogger(), **(server_options or {})
    )
    server_configuration.load_cert_chain(SERVER_CERTFILE, SERVER_KEYFILE)
    server = QuicConnection(
        configuration=server_configuration,
        original_destination_connection_id=client.original_destination_connection_id,
    )
    server._ack_delay = 0
    _disable_packet_pacing(server)

    try:
        client.connect(SERVER_ADDR, now=time.time())
        for _ in range(3):
            transfer(client, server)
            transfer(server, client)
        yield client, server
    finally:
        client.close()
        server.close()


def transfer(sender: QuicConnection, receiver: QuicConnection) -> int:
    datagrams = 0
    from_addr = CLIENT_ADDR if sender._is_client else SERVER_ADDR
    for data, _ in sender.datagrams_to_send(now=time.time()):
        datagrams += 1
        receiver.receive_datagram(data, from_addr, now=time.time())
    return datagrams
