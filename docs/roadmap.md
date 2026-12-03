# Roadmap

Cada etapa vira **um plano do Superpowers** em `docs/superpowers/plans/` e **uma branch/PR**.

## Feito

- [x] Firmware com sensores, cenários e níveis de risco (`hardware/src/main.cpp`).

## Etapa 1: Fundação do monorepo (branch `refactor/monorepo-structure`)

Plano: [`2026-11-10-monorepo-foundation.md`](superpowers/plans/2026-11-10-monorepo-foundation.md)

- [x] Mover o projeto PlatformIO para `hardware/`, sem mudar o código.
- [x] Documentação (`docs/`), `AGENTS.md`, `CLAUDE.md`, README da raiz e workspace do VS Code.
- [x] `mock-daily-report.js` completo, com testes.
- [x] Esqueleto do `web/`: Next.js, Tailwind, shadcn/ui, Recharts, Vitest, tipos de domínio e pastas das camadas.

## Etapa 2: Hardware grava o CSV (time de hardware)

Contrato: [csv-contract.md → Lado do hardware](csv-contract.md#lado-do-hardware)

- [x] Ciclo de leitura de gases e temperatura de 2 s para **1 s** (a base adaptativa e a linha de status legível continuam a cada 2 s).
- [x] Imprimir a linha `CSV,...` (16 campos) a cada ciclo.
- [x] `hardware/monitor/filter_gasguard.py` com buffer de linhas, validação, rotação diária e append (testes em `hardware/monitor/tests/`).
- [x] `monitor_filters = default, gasguard` no `platformio.ini`.
- [x] Compilar o firmware com a linha `CSV,...` (feito na [Etapa 6](#etapa-6-wi-fi--mqtt-branch-featmqtt), no núcleo arduino-esp32 2.0.17). Antes disso, o filtro foi testado com uma "placa falsa" que imita a Serial.
- [ ] Testar na placa: o CSV ganha 1 linha por segundo pela USB, e o ruído na USB não quebra o arquivo.

## Etapa 3: Web, pipeline em tempo real

- [x] `src/services/report/`: parser do CSV (pt → `Reading`), validação e tail por offset, com detecção de recriação; `getRecentReadings()` e `watchReadings()`.
- [x] `app/page.tsx` dinâmico fazendo a carga inicial, e `GET /api/stream` (SSE com `ping` a cada 15 s).
- [x] `useReadings()`: EventSource, buffer sem duplicatas por `hora`, `router.refresh()` na reconexão, status da conexão e "sem dados" após 5 s.
- [x] `src/lib/`: dicionário de cenários, `detectEvents()` (mudança de nível) e filtros, com testes.

## Etapa 4: Web, interface

- [x] Tela única mobile-first: topo, cartão de risco, métricas, gráfico e eventos com filtros.
- [x] Modo claro e escuro e animação de pulso.
- [x] Destaque rápido quando o estado de uma métrica muda (nível do gás, chama, fogão, movimento).
- [x] Teste no celular pela rede Wi-Fi.

## Etapa 5: Alertas por e-mail

- [x] Login/cadastro com Better Auth + SQLite local (`web/.data/auth.sqlite`); app protegido; navbar com nome e e-mail.
- [x] Envio gratuito (Gmail SMTP com senha de app) ao entrar em CRITICO, com intervalo anti-repetição.
- [x] Selo `[SIMULAÇÃO]` no assunto quando a origem for o mock.

## Etapa 6: Wi-Fi + MQTT (branch `feat/mqtt`)

Plano: [`2026-12-01-mqtt.md`](superpowers/plans/2026-12-01-mqtt.md) · Decisão: [D23](decisions.md#d23-wi-fi--mqtt-a-placa-publica-um-coletor-grava-o-mesmo-csv)

- [x] Firmware: Wi-Fi + MQTT numa task FreeRTOS própria (`src/rede_mqtt.cpp`), com fila e LWT; sem `segredos.h` funciona só pela USB, como antes.
- [x] Coletor `hardware/mqtt/coletor_mqtt.py` grava o mesmo CSV (reaproveita o filtro); `mosquitto.conf` para a rede local.
- [x] USB + MQTT ao mesmo tempo não duplicam linhas (descarte pela `hora` da última linha).
- [x] Testes do coletor, inclusive ponta a ponta com Mosquitto de verdade; firmware compilado e linkado (com e sem `segredos.h`) no núcleo arduino-esp32 2.0.17.
- [ ] Testar na placa real: Wi-Fi, leituras no dashboard sem cabo de dados, queda e volta do Wi-Fi e do broker sem afetar o alarme.

## Futuro (requisitos da disciplina)

- [ ] Firmware reorganizado em tarefas FreeRTOS (a rede já roda numa task própria desde a Etapa 6).
