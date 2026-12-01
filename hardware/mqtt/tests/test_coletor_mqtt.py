"""Testes do coletor MQTT (sem placa).

Rodar na raiz do repositório:  python -m unittest discover -s hardware/mqtt/tests -v

O teste de ponta a ponta sobe um Mosquitto de verdade numa porta livre e só roda se o
`mosquitto` estiver no PATH e o paho-mqtt instalado; senão é pulado.
"""

import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[1]))
sys.path.insert(0, str(HERE.parents[2] / "monitor"))

import coletor_mqtt as cm  # noqa: E402
import filter_gasguard as fg  # noqa: E402

BOARD_LINE = "CSV,CRITICO,1,1120,290,2,1350,900,1,1,29.1,28.4,1,0,1,42"
CSV_ROW = "14:32:08,placa,CRITICO,1,1120,290,2,1350,900,1,1,29.1,28.4,1,0,1,42"
PREAMBLE = f"data,2026-11-10\n{fg.HEADER}\n"

try:
    import paho.mqtt.client as paho  # noqa: F401
    HAS_PAHO = hasattr(paho, "CallbackAPIVersion")
except ImportError:
    HAS_PAHO = False


class CollectorTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = Path(self.dir.name) / "daily-report.csv"
        self.logs = []
        csv = fg.GasGuardCsv(self.path, now=lambda: datetime(2026, 11, 10, 14, 32, 8))
        self.collector = cm.Collector(csv, log=self.logs.append)

    def tearDown(self):
        self.dir.cleanup()

    def content(self):
        return self.path.read_bytes().decode("utf-8")

    def test_writes_a_board_line_exactly_like_the_serial_filter(self):
        self.assertTrue(self.collector.on_reading(BOARD_LINE.encode()))
        self.assertEqual(self.content(), PREAMBLE + CSV_ROW + "\n")

    def test_tolerates_a_trailing_line_break_in_the_payload(self):
        self.assertTrue(self.collector.on_reading((BOARD_LINE + "\r\n").encode()))
        self.assertEqual(self.content(), PREAMBLE + CSV_ROW + "\n")

    def test_discards_invalid_payloads_without_creating_the_file(self):
        for payload in [b"", b"\xff\xfe\x00", b"ola", b"CSV,ALERTA,7,1131", (BOARD_LINE + ",9").encode()]:
            self.assertFalse(self.collector.on_reading(payload))
        self.assertFalse(self.path.exists())
        self.assertEqual(self.collector.discarded, 5)
        self.assertEqual(len(self.logs), 3)  # só as 3 primeiras avisam

    def test_logs_the_board_status(self):
        self.collector.on_status(b"offline")
        self.assertEqual(self.logs, ["[coletor] placa offline"])

    def test_topics_follow_the_firmware(self):
        self.assertEqual(cm.topics("cozinha"), ("gasguard/cozinha/leituras", "gasguard/cozinha/status"))

    def test_defaults_point_to_the_local_broker_and_the_repository_csv(self):
        args = cm.parse_args([])
        self.assertEqual((args.host, args.porta, args.local), ("localhost", 1883, "cozinha"))
        self.assertEqual(args.arquivo, fg.CSV_PATH)


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@unittest.skipUnless(shutil.which("mosquitto") and HAS_PAHO, "precisa do mosquitto no PATH e do paho-mqtt 2.x")
class EndToEndTest(unittest.TestCase):
    """Placa falsa (paho) -> Mosquitto -> coletor -> daily-report.csv."""

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        folder = Path(self.dir.name)
        self.port = free_port()
        conf = folder / "mosquitto.conf"
        conf.write_text(f"listener {self.port} 127.0.0.1\nallow_anonymous true\npersistence false\n")
        self.broker = subprocess.Popen(["mosquitto", "-c", str(conf)],
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.csv = folder / "daily-report.csv"
        self.processes = [self.broker]
        self.wait_for(lambda: self.port_open(), "o Mosquitto não subiu")

    def tearDown(self):
        for process in reversed(self.processes):
            process.terminate()
            process.wait(timeout=5)
        self.dir.cleanup()

    def port_open(self):
        with socket.socket() as s:
            return s.connect_ex(("127.0.0.1", self.port)) == 0

    def wait_for(self, condition, message, timeout=10):
        deadline = time.time() + timeout
        while time.time() < deadline:
            if condition():
                return
            time.sleep(0.1)
        self.fail(message)

    def start_collector(self):
        collector = subprocess.Popen(
            [sys.executable, "-u", str(HERE.parents[1] / "coletor_mqtt.py"), "--host", "127.0.0.1",
             "--porta", str(self.port), "--local", "teste", "--arquivo", str(self.csv)],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        self.processes.append(collector)
        return collector

    def publish(self, topic, payload, retain=False):
        board = paho.Client(paho.CallbackAPIVersion.VERSION2, client_id="placa-falsa")
        board.connect("127.0.0.1", self.port)
        board.loop_start()
        board.publish(topic, payload, qos=1, retain=retain).wait_for_publish(5)
        board.loop_stop()
        board.disconnect()

    def test_a_board_reading_reaches_the_csv(self):
        self.publish("gasguard/teste/status", "online", retain=True)
        collector = self.start_collector()
        time.sleep(1.5)  # tempo para o coletor conectar e assinar
        self.publish("gasguard/teste/leituras", BOARD_LINE)
        self.publish("gasguard/teste/leituras", "lixo na rede")
        self.wait_for(lambda: self.csv.exists() and self.csv.read_text().count("\n") >= 3,
                      "a leitura não chegou ao CSV")

        lines = self.csv.read_text(encoding="utf-8").split("\n")
        self.assertTrue(lines[0].startswith("data,"))
        self.assertEqual(lines[1], fg.HEADER)
        self.assertRegex(lines[2], r"^\d\d:\d\d:\d\d,placa," + BOARD_LINE[4:].replace(".", r"\.") + "$")
        self.assertEqual(lines[3], "")

        collector.terminate()
        output = collector.communicate(timeout=5)[0]
        self.assertIn("placa online", output)
        self.assertIn("descartada", output)


if __name__ == "__main__":
    unittest.main()
