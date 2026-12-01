"""Coletor MQTT do GasGuard: assina a telemetria da placa e grava o daily-report.csv.

A placa publica, a cada 1 s, a mesma linha "CSV,<15 campos>" que imprime na USB no tópico
gasguard/<local>/leituras. Este coletor recebe essas linhas e grava o CSV da raiz do
repositório com as MESMAS regras do filtro do Monitor Serial (validação, hora do PC, origem
"placa", rotação diária, no máximo 1 linha por segundo). O web não muda (docs/decisions.md D23).

Uso, na raiz do repositório (com o Mosquitto rodando no mesmo computador):
    python hardware/mqtt/coletor_mqtt.py
    python hardware/mqtt/coletor_mqtt.py --host 192.168.0.15 --local cozinha

Dependência única: paho-mqtt  (python -m pip install -r hardware/mqtt/requirements.txt)
"""

import argparse
import os
import sys
from pathlib import Path

# Reaproveita o filtro do Monitor Serial: uma regra só para a linha da placa e para o CSV.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "monitor"))

from filter_gasguard import CSV_PATH, GasGuardCsv, parse_board_line  # noqa: E402

PREFIX = "[coletor]"


def topics(local):
    """Tópicos de um local: (leituras, status)."""
    return f"gasguard/{local}/leituras", f"gasguard/{local}/status"


class Collector:
    """Trata as mensagens MQTT. Sem rede nem broker: testável."""

    def __init__(self, csv, log=print):
        self.csv = csv
        self.log = log
        self.discarded = 0

    def on_reading(self, payload):
        """Grava uma leitura válida. Devolve True se a linha foi aceita."""
        try:
            text = payload.decode("ascii").strip()
        except UnicodeDecodeError:
            text = None
        fields = parse_board_line(text) if text else None
        if fields is None:
            self.discarded += 1
            # Avisa nas primeiras e depois de tempos em tempos, sem inundar o terminal.
            if self.discarded <= 3 or self.discarded % 100 == 0:
                self.log(f"{PREFIX} mensagem fora do formato descartada ({self.discarded} no total): {payload[:80]!r}")
            return False
        self.csv.write(fields)
        return True

    def on_status(self, payload):
        state = payload.decode("utf-8", errors="replace").strip() or "?"
        self.log(f"{PREFIX} placa {state}")


def parse_args(argv):
    parser = argparse.ArgumentParser(
        description="Assina a telemetria MQTT do GasGuard e grava o daily-report.csv.")
    parser.add_argument("--host", default="localhost", help="endereço do broker (padrão: localhost)")
    parser.add_argument("--porta", type=int, default=1883, help="porta do broker (padrão: 1883)")
    parser.add_argument("--local", default="cozinha",
                        help="o mesmo MQTT_LOCAL do segredos.h da placa (padrão: cozinha)")
    parser.add_argument("--usuario", help="usuário do broker, se ele exigir")
    parser.add_argument("--senha", help="senha do broker, se ele exigir")
    parser.add_argument("--arquivo", type=Path, default=CSV_PATH,
                        help="CSV de saída (padrão: daily-report.csv na raiz do repositório)")
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(sys.argv[1:] if argv is None else argv)
    try:
        import paho.mqtt.client as mqtt
        callback_api = mqtt.CallbackAPIVersion.VERSION2
    except (ImportError, AttributeError):
        print(f"{PREFIX} falta o paho-mqtt 2.x. Instale com:\n"
              "  python -m pip install -r hardware/mqtt/requirements.txt")
        return 1

    readings_topic, status_topic = topics(args.local)
    collector = Collector(GasGuardCsv(args.arquivo))

    client = mqtt.Client(callback_api, client_id=f"gasguard-coletor-{os.getpid()}")
    if args.usuario:
        client.username_pw_set(args.usuario, args.senha)
    client.reconnect_delay_set(min_delay=1, max_delay=10)

    def on_connect(client, _userdata, _flags, reason_code, _properties):
        if reason_code.is_failure:
            print(f"{PREFIX} o broker recusou a conexão: {reason_code}")
            return
        client.subscribe([(readings_topic, 0), (status_topic, 1)])
        print(f"{PREFIX} conectado em {args.host}:{args.porta}, ouvindo {readings_topic}")

    def on_disconnect(_client, _userdata, _flags, reason_code, _properties):
        print(f"{PREFIX} conexão com o broker caiu ({reason_code}); tentando reconectar...")

    def on_message(_client, _userdata, message):
        try:
            if message.topic == readings_topic:
                collector.on_reading(message.payload)
            elif message.topic == status_topic:
                collector.on_status(message.payload)
        except Exception as error:  # o coletor nunca cai por causa de uma mensagem
            print(f"{PREFIX} erro ao tratar mensagem: {error}")

    client.on_connect = on_connect
    client.on_disconnect = on_disconnect
    client.on_message = on_message

    print(f"{PREFIX} gravando as leituras em {collector.csv.path}")
    print(f"{PREFIX} conectando ao broker {args.host}:{args.porta}... (Ctrl+C para sair)")
    try:
        client.connect_async(args.host, args.porta, keepalive=30)
        client.loop_forever(retry_first_connection=True)
    except KeyboardInterrupt:
        print(f"\n{PREFIX} encerrado.")
    finally:
        client.disconnect()
    return 0


if __name__ == "__main__":
    sys.exit(main())
