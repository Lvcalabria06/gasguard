# GasGuard 2.0

Monitoramento de **vazamento de gás (GLP) e risco de incêndio** na cozinha: uma ESP32 com sensores classifica o risco, e um app web mostra tudo em tempo real no navegador e no celular.

> ⚠️ **Protótipo acadêmico** — Sistemas Embarcados, CESAR School 2026. **Não é um detector certificado** e não substitui equipamentos homologados.

## Como funciona

```
hardware/ (ESP32) ──Wi-Fi──► Mosquitto ──► coletor MQTT ──────┐
hardware/ (ESP32) ──USB───► Monitor do PlatformIO + filtro ───┼─► daily-report.csv ──► web/ (Next.js) ──► navegador / celular
mock-daily-report.js (simulador, para testes) ────────────────┘
```

- A placa (pelo **Wi-Fi + MQTT** ou pela USB) ou o simulador grava **1 linha por segundo** em `daily-report.csv`.
- O app web lê o arquivo e atualiza a tela ao vivo.
- Detalhes em [`docs/architecture.md`](docs/architecture.md).

![Dashboard do GasGuard: cartão de risco em Alerta, métricas dos sensores, gráfico dos últimos 10 min e eventos do dia](docs/img/dashboard.png)

## Estrutura

| Pasta/arquivo | O que é |
|---|---|
| [`hardware/`](hardware/) | Firmware da ESP32 (PlatformIO). Ligações e testes físicos no [README do hardware](hardware/README.md) |
| [`web/`](web/) | App Next.js, mobile-first |
| [`mock-daily-report.js`](mock-daily-report.js) | Simulador: gera leituras falsas no CSV, sem a placa |
| [`hardware/mqtt/`](hardware/mqtt/) | Coletor MQTT (Python) e configuração do Mosquitto |
| [`schematics/`](schematics/) | Diagramas do circuito |
| [`docs/`](docs/) | Decisões, contrato do CSV, roadmap e planos |

Na estrutura pedida pela disciplina, o app web (`web/`) corresponde a `/applications` e o firmware (`hardware/`) a `/esp32-esp8266`.

## Como rodar

Pré-requisitos: **Node ≥ 22.12** (recomendado: Node 24 LTS) e VS Code com a extensão **PlatformIO IDE** (só para o firmware). Para o Wi-Fi + MQTT: **Python 3.9+** e **Mosquitto** (instalação no [README do hardware](hardware/README.md#wi-fi--mqtt-sem-cabo-de-dados)).

**Sem a placa (simulador):**

```bash
node mock-daily-report.js --scenario tour
```

Cenários: `normal`, `gas_leak`, `gas_leak_flame`, `gas_leak_heat`, `smoke`, `unattended_stove`, `sensor_failure`, `tour` (passa por todos).

**App web** (em outro terminal):

```bash
cd web
npm install
cp .env.example .env    # depois preencha o .env (veja abaixo)
npm run dev
```

No `web/.env`, preencha `BETTER_AUTH_SECRET` (32+ caracteres; o comando para gerar está no próprio arquivo). No primeiro acesso, crie uma conta em `/cadastro`.

Abra `http://localhost:3000`, ou `http://<IP-do-computador>:3000` no celular, na mesma rede Wi-Fi.

**Com a placa, pelo Wi-Fi (MQTT):** configure uma vez o Mosquitto, o coletor e o `hardware/include/segredos.h` (passo a passo no [README do hardware](hardware/README.md#wi-fi--mqtt-sem-cabo-de-dados)). Depois, na raiz:

```bash
mosquitto -c hardware/mqtt/mosquitto.conf -v     # broker
python hardware/mqtt/coletor_mqtt.py             # grava o daily-report.csv
```

No Windows, o instalador não põe o Mosquitto no PATH; use o caminho completo: `"C:\Program Files\mosquitto\mosquitto.exe" -c hardware\mqtt\mosquitto.conf -v`.

A placa pode ficar em qualquer tomada; o app mostra os dados dela (sem o selo SIMULAÇÃO).

**Com a placa, pela USB:** abra `gasguard.code-workspace` no VS Code, faça o Upload do firmware e abra o Monitor Serial do PlatformIO. Com o Monitor aberto, o filtro `hardware/monitor/filter_gasguard.py` grava o `daily-report.csv`. USB e Wi-Fi podem ficar ligados juntos, sem duplicar linhas. Não rode o simulador com a placa ao mesmo tempo.

## Alertas por e-mail (opcional)

Quando o nível **entra em Crítico**, o app envia um e-mail (no máximo 1 a cada 5 minutos por destinatário). Cada pessoa configura o próprio Gmail no `web/.env`, que **nunca vai para o Git**:

1. Ative a verificação em duas etapas da conta Google e crie uma **senha de app** em myaccount.google.com → Segurança → Senhas de app.
2. No `web/.env`:
   ```bash
   GMAIL_USER=seu-email@gmail.com
   GMAIL_APP_PASSWORD="xxxx xxxx xxxx xxxx"
   ALERT_FROM_EMAIL=GasGuard <seu-email@gmail.com>
   ALERT_TO_EMAIL=seu-email@gmail.com   # opcional; vazio = todos os usuários cadastrados
   ```
3. Reinicie o `npm run dev`.

Sem essas variáveis o app funciona normalmente, só não envia e-mail. Com o simulador, o assunto vem marcado `[SIMULAÇÃO]`.

## Testes

```bash
node --test mock-daily-report.test.js                       # simulador (na raiz)
python -m unittest discover -s hardware/monitor/tests       # filtro do Monitor Serial
python -m unittest discover -s hardware/mqtt/tests          # coletor MQTT (o teste ponta a ponta precisa do mosquitto no PATH)
cd web && npm test && npm run lint && npm run build         # app web
```

## Equipe

Bernardo Heuer, Lucas Calabria, João Pedro Albuquerque, Maria Júlia Dantas e Maria Luíza Dantas — Sistemas Embarcados, CESAR School 2026.

## Documentação

Comece por [`docs/README.md`](docs/README.md). Para agentes de IA: [`AGENTS.md`](AGENTS.md).
