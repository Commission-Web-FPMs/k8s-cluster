"""Injecter des groupes fictifs et recueillir le SMTP sur le seul réseau Compose."""

import base64
import http.client
import json
import socketserver
import ssl
import sys
import threading
import time
from datetime import datetime, timedelta, timezone
from email import policy
from email.parser import BytesParser
from pathlib import Path

ACCESS = Path("/access")
VERIFY = Path("/verify")
TOPIC = "/comweb-alertes"
POLL = TOPIC + "/json?poll=1"
READER = (VERIFY / "reader").read_text().strip()
WRITER = (ACCESS / "ntfy-token").read_text().strip()
NAME = "IncidentFictif"
DASHBOARD = "https://grafana.test/d/comweb-alerts"


def request(service, path, token=None, body=None, status=200):
    port = {"ntfy": 8080, "alertmanager": 9093}[service]
    conn = http.client.HTTPConnection(service, port, timeout=3)
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    try:
        if body is None:
            conn.request("GET", path, headers=headers)
        else:
            headers["Content-Type"] = "application/json"
            conn.request("POST", path, json.dumps(body), headers)
        response = conn.getresponse()
        if response.status == 503 and path.endswith("/ready"):
            return False
        assert response.status == status
        return response.read()
    finally:
        conn.close()


def wait_for(predicate):
    for _ in range(35):
        try:
            if predicate():
                return
        except (ConnectionError, TimeoutError):
            pass
        time.sleep(1)
    raise TimeoutError()


def messages():
    return [json.loads(line) for line in request("ntfy", POLL, READER).splitlines() if line]


def permissions():
    config = json.loads(request("ntfy", "/v1/config"))
    assert not config["enable_login"] and not config["enable_signup"]
    assert config["enable_web_push"] and config["web_push_public_key"]
    request("ntfy", POLL, status=403)
    request("ntfy", TOPIC, body={}, status=403)
    request("ntfy", POLL, WRITER, status=403)
    request("ntfy", TOPIC, READER, body={}, status=403)
    request("ntfy", "/autre", WRITER, body={}, status=403)
    request("ntfy", "/autre/json?poll=1", READER, status=403)
    request("ntfy", "/v1/account", body={"username": "test", "password": READER}, status=400)


class Mailbox(socketserver.TCPServer):
    failed = False
    offer_tls = False

    def handle_error(self, request, client_address):
        # Ni trace SMTP ni donnée d'authentification dans les journaux CI.
        self.failed = True


class SMTP(socketserver.BaseRequestHandler):
    """Dialogue strict. Aucun AUTH avant STARTTLS, aucune remise en aval."""

    def handle(self):
        smtp_from = Path("/addresses/smtp-from").read_bytes().strip()
        smtp_to = Path("/addresses/smtp-to").read_bytes().strip()
        password = (ACCESS / "smtp-password").read_bytes().strip()
        self.request.settimeout(4)
        with self.request.makefile("rb") as stream:
            self.request.sendall(b"220 verify ESMTP\r\n")
            assert stream.readline().startswith(b"EHLO ")
            # La première tentative doit se terminer avant AUTH si le relais
            # ne propose pas STARTTLS. La seconde permet de livrer le message.
            if not self.server.offer_tls:
                self.server.offer_tls = True
                self.request.sendall(b"250 AUTH PLAIN\r\n")
                assert stream.readline() in (b"", b"QUIT\r\n")
                return
            self.request.sendall(b"250-verify\r\n250 STARTTLS\r\n")
            assert stream.readline() == b"STARTTLS\r\n"
            self.request.sendall(b"220 Ready\r\n")
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(ACCESS / "smtp.crt", VERIFY / "smtp.key")
        with ctx.wrap_socket(self.request, server_side=True) as tls, tls.makefile("rb") as stream:
            assert stream.readline().startswith(b"EHLO ")
            tls.sendall(b"250-verify\r\n250 AUTH PLAIN\r\n")
            mechanism, encoded = stream.readline().strip().rsplit(b" ", 1)
            assert mechanism == b"AUTH PLAIN"
            assert base64.b64decode(encoded, validate=True) == b"\0" + smtp_from + b"\0" + password
            tls.sendall(b"235 OK\r\n")
            for command in (b"MAIL FROM:<" + smtp_from + b">", b"RCPT TO:<" + smtp_to + b">"):
                assert stream.readline().strip() == command
                tls.sendall(b"250 OK\r\n")
            assert stream.readline() == b"DATA\r\n"
            tls.sendall(b"354 Data\r\n")
            data = bytearray()
            while (line := stream.readline()) != b".\r\n":
                assert line and len(data) < 65536
                data.extend(line)
            self.server.mail.append(BytesParser(policy=policy.default).parsebytes(bytes(data)))
            tls.sendall(b"250 Accepted\r\n")
            assert stream.readline() == b"QUIT\r\n"
            tls.sendall(b"221 Bye\r\n")


def check_notifications(resolved):
    received = messages()
    assert len(received) == (4 if resolved else 2)
    assert all(m["click"] == DASHBOARD and "prive" not in json.dumps(m) for m in received)
    expected = {
        ("FPMs · Critique", 5, f"{NAME} · 2 signalements. Ouvrir Grafana pour les détails."),
        ("FPMs · Avertissement", 2, f"{NAME} · 1 signalement. Ouvrir Grafana pour les détails."),
    }
    if resolved:
        for count in ("1 signalement", "2 signalements"):
            expected.add(("FPMs · Résolu", 2, f"{NAME} · {count}. Retour à la normale."))
    assert {(m["title"], m["priority"], m["message"]) for m in received} == expected


def delivery():
    wait_for(lambda: request("alertmanager", "/-/ready"))
    now = datetime.now(timezone.utc)
    alerts = [
        {
            "labels": {"alertname": NAME, "severity": severity, "instance": f"prive-{i}"},
            "annotations": {"summary": f"resume-prive-{i}"},
            "startsAt": (now - timedelta(minutes=1)).isoformat(),
        }
        for i, severity in enumerate(("critique", "critique", "avertissement"))
    ]
    with Mailbox(("", 2525), SMTP) as server:
        server.mail = []
        threading.Thread(target=server.serve_forever, daemon=True).start()
        for phase, label in enumerate(("Critique", "Résolu"), 1):
            print(f"Livraison · {label}, priorité, regroupement et courriel critique uniquement")
            delta = timedelta(hours=1) if phase == 1 else timedelta(seconds=-1)
            for alert in alerts:
                alert["endsAt"] = (now + delta).isoformat()
            request("alertmanager", "/api/v2/alerts", body=alerts)
            wait_for(lambda: server.failed or (len(messages()) >= phase * 2 and len(server.mail) >= phase))
            assert not server.failed and len(server.mail) == phase
            check_notifications(resolved=phase == 2)
            mail = server.mail[-1]
            assert mail["Subject"] == f"[FPMs] {label} · {NAME}"
            assert mail["X-FPMs-Rule"] == NAME
            assert mail["X-FPMs-Status"] == ("firing" if phase == 1 else "resolved")
            text = mail.get_body(preferencelist=("plain",)).get_content()
            assert "resume-prive-0" in text and "resume-prive-1" in text
            assert "resume-prive-2" not in text and DASHBOARD in text
        server.shutdown()
        assert not server.failed and len(server.mail) == 2
        counters = request("alertmanager", "/metrics").splitlines()
        assert b'alertmanager_notifications_total{integration="email",receiver_name="ntfy-et-mail"} 2' in counters
        assert b'alertmanager_notifications_total{integration="webhook",receiver_name="ntfy-et-mail"} 2' in counters
        assert b'alertmanager_notifications_total{integration="webhook",receiver_name="ntfy"} 2' in counters
        failed = b'alertmanager_notification_requests_failed_total{integration="email",receiver_name="ntfy-et-mail"} 1'
        assert failed in counters
        print("Livraison · Refus du SMTP sans STARTTLS, nouvelle tentative chiffrée réussie")


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Exécuter sans optimisation Python")
    try:
        wait_for(lambda: request("ntfy", "/v1/ready"))
        permissions()
        if sys.argv[1:] == ["--persistence"]:
            check_notifications(resolved=True)
            print("Livraison · Historique et droits conservés après redémarrage")
        else:
            assert not messages()
            delivery()
    except Exception as error:
        sys.exit(f"Échec du test de livraison ({type(error).__name__})")
