# AGENTS.md — GasGuard 2.0

Contexto para agentes de IA (Claude Code, Codex etc.) e para quem chega agora no projeto.

## O que é

Protótipo acadêmico (Sistemas Embarcados, CESAR School 2026). Uma ESP32 com sensores (MQ-6, MQ-2, chama, DHT11, PIR e botão do fogão) classifica o risco de vazamento de gás e de incêndio. Um app web mostra as leituras em tempo real, no navegador e no celular.

> **Não é um detector certificado.** Nenhum texto, código ou commit pode prometer proteção real.

## Leia antes de mexer

1. [`docs/architecture.md`](docs/architecture.md): fluxo dos dados, camadas do web e mapa de pastas.
2. [`docs/csv-contract.md`](docs/csv-contract.md): o formato do `daily-report.csv` (contrato entre hardware, mock e web).
3. [`docs/decisions.md`](docs/decisions.md): o que foi decidido e por quê. Não reabra uma decisão sem motivo novo.
4. [`docs/roadmap.md`](docs/roadmap.md): em que etapa estamos.
5. [`docs/scenarios.md`](docs/scenarios.md): os 18 cenários de risco do firmware.

## Mapa rápido

```
hardware/              projeto PlatformIO (firmware C++ da ESP32), em português
hardware/mqtt/         coletor MQTT → daily-report.csv (Python + paho-mqtt) e mosquitto.conf
web/                   Next.js 16 + TypeScript + Tailwind + shadcn/ui, código em inglês
mock-daily-report.js   simulador: grava o CSV a cada 1 s (Node puro)
daily-report.csv       gerado em execução, nunca versionado
docs/                  decisões, contrato, roadmap, specs e planos do Superpowers
```

## Regras

- **Idioma:**
  - documentação e textos da interface em **pt-BR**;
  - código do `web/` e do mock em **inglês**;
  - o firmware continua em **português**.
- **MQTT** ([D23](docs/decisions.md#d23-wi-fi--mqtt-a-placa-publica-um-coletor-grava-o-mesmo-csv)): a placa publica a mesma linha `CSV,...` da USB em `gasguard/<local>/leituras`; o coletor reaproveita o filtro e grava o mesmo CSV. O web não sabe de MQTT. Credenciais em `hardware/include/segredos.h`, **nunca versionado** (só o `segredos.exemplo.h`).
- **Hardware e web são desacoplados:** a única interseção é o `daily-report.csv` da raiz. O `web/` nunca importa, lê ou executa nada de `hardware/`, e vice-versa. O web tem que funcionar sem a placa (mock ou "sem dados"), e a placa sem o web.
- **CSV em português:** no web, **somente** `web/src/services/report/` conhece as colunas em português (`nivel`, `fogao`...). O resto usa os tipos de `web/src/types/`.
- **O nível de risco vem do firmware.** O web não recalcula regras de risco.
- **Sem dados há mais de 5 s:** mostre "sem dados", nunca "normal".
- **Camadas do web** (tabela completa em [`docs/architecture.md`](docs/architecture.md#camadas-do-web)). Não crie pastas de primeiro nível novas em `web/src` (exceto `test/`):
  - `app/`: rotas finas. `page.tsx` (Server Component) faz a carga inicial; `api/stream` é o SSE; `api/auth` é o Better Auth. Não existe `/api/report`. Dashboard e SSE exigem sessão ([D21](docs/decisions.md#d21-auth-com-better-auth--sqlite-local-app-protegido)).
  - `components/`: interface (`ui/` é do shadcn, `dashboard/` é a tela, `auth/` é login/menu).
  - `hooks/`: estado no navegador. Na reconexão do SSE, `router.refresh()`.
  - `services/`: lógica do servidor; todo arquivo começa com `import "server-only";`. Auth em `services/auth/` (Better Auth + SQLite em `.data/auth.sqlite`).
  - `lib/`: funções puras. **Regra de negócio fica aqui**, nunca em componente ou hook. `proxy.ts` na raiz de `src/` usa `lib/auth-proxy`.
  - `types/`: **só tipos**, nada executável.
  - `test/`: testes Vitest (`*.test.ts`), espelhando o caminho do arquivo sob teste (`lib/x.ts` → `test/lib/x.test.ts`).
  - Importe só "para baixo": `app` → `components` → `hooks` → `services` → `lib` → `types` (`components` e `hooks` nunca importam `services`).
  - Arquivos em `kebab-case`, imports por `@/`.
- **Firmware:**
  - não altere a lógica de risco nem os pinos sem pedido explícito;
  - não use a pasta `hardware/data/`, que o PlatformIO reserva para o sistema de arquivos da placa;
  - a rede (Wi-Fi + MQTT) fica em `src/rede_mqtt.cpp`, numa task FreeRTOS: nunca chame rede de dentro do `loop()` nem faça o alarme depender dela;
  - sem `segredos.h` o firmware tem que continuar compilando e funcionando só pela USB;
  - não fixe `upload_port` nem `monitor_port`.
- **Workflow:** os planos ficam em `docs/superpowers/plans/` e as specs em `docs/superpowers/specs/` (plugin Superpowers). Uma etapa do roadmap corresponde a um plano e a uma branch.
- **Testes antes de declarar pronto:**
  - mock: `node --test mock-daily-report.test.js` na raiz;
  - filtro do Monitor Serial: `python -m unittest discover -s hardware/monitor/tests` na raiz;
  - coletor MQTT: `python -m unittest discover -s hardware/mqtt/tests` na raiz (ponta a ponta só com `mosquitto` no PATH);
  - web: `npm test`, `npm run lint` e `npm run build` em `web/`.

## Comandos

```bash
# Simulador (na raiz). Cenários: normal, gas_leak, gas_leak_flame, gas_leak_heat, smoke, unattended_stove, sensor_failure, tour
node mock-daily-report.js --scenario tour

# Testes do simulador (na raiz)
node --test mock-daily-report.test.js

# Web (em web/)
npm install
# Copie .env.example → .env e preencha BETTER_AUTH_SECRET (≥ 32 chars) e BETTER_AUTH_URL
npm run dev        # http://localhost:3000 e http://<IP-do-PC>:3000
                   # (migrate do SQLite de auth roda no startup via instrumentation)
npm test
npm run lint
npm run build

# Firmware: abra gasguard.code-workspace no VS Code e use Upload / Monitor do PlatformIO

# Wi-Fi + MQTT (na raiz; passo a passo em hardware/README.md)
python -m pip install -r hardware/mqtt/requirements.txt
mosquitto -c hardware/mqtt/mosquitto.conf -v
python hardware/mqtt/coletor_mqtt.py            # --host, --porta, --local (padrão: cozinha)
python -m unittest discover -s hardware/mqtt/tests
```
