# Registro de decisões

Decisões tomadas em 2026-11-10 durante o refinamento da arquitetura. Para mudar uma decisão, adicione uma nova entrada que **substitui** a anterior, em vez de apagar o histórico.

## D1. O repositório tem duas aplicações: `hardware/` e `web/`

Todo o projeto PlatformIO que existia na raiz foi para `hardware/`. O Next.js fica em `web/`. Na raiz ficam só o que é compartilhado: o CSV, o mock, a documentação e o contexto dos agentes.
**Por quê:** separar a responsabilidade de cada parte sem perder o histórico do firmware (a mudança é feita com `git mv`).

## D2. O PlatformIO é aberto pelo `gasguard.code-workspace`

O PlatformIO IDE procura o `platformio.ini` na raiz da pasta aberta. Por isso, um workspace multi-root (raiz + `hardware/` + `web/`) mantém os botões de Upload e Monitor funcionando. Também dá para abrir só `hardware/`.

## D3. A placa grava o CSV por meio de um filtro do Monitor Serial do PlatformIO

O firmware imprime linhas `CSV,...` no Serial, e o filtro `hardware/monitor/filter_gasguard.py` grava essas linhas no CSV.
**Por quê:** a ESP32 não acessa o disco do computador. Com o filtro, o fluxo continua sendo "Upload e Monitor": não tem programa extra e não tem disputa pela porta COM.
**Alternativa descartada:** um coletor separado em Python ou Node, que obrigaria a fechar o Monitor e rodar outro programa.

## D4. O mock na raiz é a ferramenta de teste

`mock-daily-report.js` escreve linhas falsas e coerentes no **mesmo** CSV, no **mesmo** formato. Ele é Node puro, sem dependências, com 1 linha por segundo.
**Por quê:** permite desenvolver e demonstrar o web sem a placa. O Node já é obrigatório por causa do Next.

## D5. Arquivo único `daily-report.csv`, recriado quando o dia muda

A linha 1 tem a data, a linha 2 as colunas e o resto são os dados. Quem grava verifica a data antes de cada append.
**Por quê:** os dados não precisam ser guardados, o web sempre lê o mesmo caminho e nada se acumula no disco.
**Alternativa descartada:** um arquivo por dia (`daily-report-AAAA-MM-DD.csv`), que exigiria limpeza e cálculo do nome.

## D6. O CSV usa os nomes em português do firmware

O firmware é todo em português (`ATENCAO`, `fogaoLigado`...). O CSV segue esse padrão para facilitar o lado do hardware.
**Consequência:** no web, **só** `src/services/report/` conhece esses nomes e converte tudo para os tipos em inglês (pasta atualizada por D15).

## D7. O nível de risco é calculado pelo firmware

O CSV traz `nivel` e `cenario`, e o web só exibe. O web guarda um dicionário `cenario → título + orientação` em pt-BR.
**Por quê:** existe uma fonte da verdade só para as regras. O mock precisa gerar `nivel` e `cenario` coerentes com os valores que inventa.

## D8. O web roda local, no mesmo computador do CSV

`npm run dev` ou `npm start` dentro de `web/`, escutando em `0.0.0.0:3000`. O celular acessa por `http://<IP-do-PC>:3000`, na mesma rede Wi-Fi. **Sem deploy em nuvem.**
**Por quê:** um servidor na nuvem não enxerga o arquivo local. Colocar online faz parte da etapa futura de MQTT.

## D9. Tempo real por SSE, com tail do arquivo

`/api/stream` envia só as linhas novas (leitura por offset), e `/api/report` faz a carga inicial (**substituído por D17:** a carga inicial passou para o Server Component e `/api/report` não existe mais). Sem linha nova há mais de 5 s, o app mostra **sem dados**.
**Por quê:** o arquivo chega a cerca de 86 mil linhas por dia, então relê-lo a cada segundo seria desperdício. O `EventSource` reconecta sozinho.
**Alternativa descartada:** polling a cada 1 s.

## D10. Tela única, mobile-first e clean

A ordem é: status e risco → métricas → gráfico de 10 min → eventos. Os eventos ficam com o mais novo no topo, numa lista com rolagem própria, e têm filtro por nível (chips) e período (`Última hora` · `Últimas 6 h` · `Hoje`).

## D11. Stack do web

Next.js 16 (App Router, `src/`), TypeScript, Tailwind CSS, shadcn/ui, Recharts, lucide-react, Vitest e npm. Sem banco, sem login e sem estado global. (login/banco locais: ver D21).

## D12. O código do web e do mock é em inglês, com camadas separadas

Identificadores em inglês (`useReadings`, `Reading`, `RiskLevel`). Os textos da tela ficam em pt-BR. As camadas são leitura (`lib/report`) → transporte (`app/api`) → cliente (`hooks`) → UI (`components`). Regras puras ficam em `src/domain/` com teste. O padrão container/presentation é convenção flexível.
**Camadas e pastas substituídas por D15 e D16** (`domain/` foi removido).

## D13. Esta branch de refactor não altera o comportamento do firmware

`refactor/monorepo-structure` só move o firmware, documenta o contrato do CSV, cria o esqueleto do web e implementa o mock. A linha `CSV,...` no firmware, a mudança para 1 s e o filtro ficam no [roadmap](roadmap.md).
**Por quê:** refactor e mudança de comportamento em PRs separados, e o firmware precisa ser testado na placa real.

## D14. E-mail de alerta via Gmail SMTP

O envio de e-mail **gratuito** para alertas críticos usa Gmail SMTP com senha de app (`GMAIL_USER` + `GMAIL_APP_PASSWORD`, via `nodemailer`). Depende de login/cadastro para saber o e-mail do usuário. O objetivo é demonstrar na apresentação: "aconteceu um caso crítico e o usuário recebeu um e-mail". Para a demonstração, `ALERT_TO_EMAIL` (opcional, separado por vírgula) fixa os destinatários no lugar dos usuários cadastrados.
**Alternativa descartada:** Resend (API HTTP, plano grátis) — troca pedida para evitar conta/domínio de provedor externo; Gmail basta para a demo.

## D15. O web é organizado por camada, em 6 pastas

`web/src` tem `app/` (rotas), `components/` (interface), `hooks/` (estado no navegador), `services/` (lógica do servidor, com `import "server-only"`), `lib/` (funções puras com teste) e `types/` (só tipos). Cada pasta só importa as que estão abaixo dela na tabela de [architecture.md](architecture.md#camadas-do-web). O CSV em português fica em `services/report/`.
**Por quê:** é uma tela só e o projeto é pequeno; por camada, uma IA acha cada coisa pelo tipo de arquivo, e é o padrão que o Next e o shadcn já criam. `services/` dá lugar à lógica do servidor (CSV agora; e-mail e login na Etapa 5) sem misturar com o navegador.
**Alternativa descartada:** organizar por feature (`features/dashboard/...`), que só compensa com 3 ou mais áreas independentes.

## D16. `types/` só tem tipos; o executável vai para `lib/`

A pasta `domain/` foi removida. Os tipos (`Reading`, `RiskLevel`, `ReportEvent`) foram para `types/`; constantes e funções, como `RISK_LEVELS` e `isRiskLevel()`, foram para `lib/`.
**Por quê:** "tipos compartilhados" é mais direto que "domínio", e função útil dentro de uma pasta de tipos fica difícil de achar.

## D17. Carga inicial no Server Component, SSE só ao vivo

O `app/page.tsx` chama `getRecentReadings()` (leituras dos últimos 10 min + todos os eventos do dia) e a tela já abre preenchida. O `/api/stream` envia só as linhas novas. Quando a conexão cai e volta, ou o arquivo é recriado, o `useReadings()` chama `router.refresh()`, que repete a carga sem recarregar a página. Linhas com `hora` ≤ à da última recebida são descartadas. **Não existe `/api/report`.**
**Por quê:** é o fluxo mais fácil de entender (primeiro carrega, depois acompanha) e de explicar na apresentação. No pior caso perde-se uma linha entre a carga e a abertura do SSE: um ponto no gráfico, ou um evento registrado 1 s depois. Recarregar a página sempre traz tudo, porque o CSV no disco está completo.
**Alternativas descartadas:** (1) snapshot como primeira mensagem do SSE, que tem um caminho só mas a tela abre vazia; (2) `id` por linha + `Last-Event-ID`, sem nenhuma perda mas com mais peças para manter.

## D18. No máximo 1 linha por segundo no CSV

Quem grava (placa ou mock) escreve no máximo 1 linha por segundo. O `--interval` do mock passou a aceitar de **1000** a 60000 ms (antes, a partir de 100).
**Por quê:** assim a `hora` (`HH:MM:SS`) identifica cada linha do dia, e o web descarta duplicatas só comparando o horário (D17).

## D19. Hardware e web são desacoplados; a única interseção é o `daily-report.csv` da raiz

O `hardware/` e o `web/` são projetos independentes. Nenhum importa, lê ou executa nada do outro: o web só lê `./daily-report.csv` (caminho em `DAILY_REPORT_PATH`), e o lado do hardware só escreve nesse arquivo.
**Consequências:**
- O web funciona **sem a placa**: com o mock gravando o CSV, ou mostrando "sem dados" quando ninguém grava.
- A placa funciona **sem o web**: Upload e Monitor Serial continuam iguais a antes desta reorganização. O que o hardware ganhar para gravar o CSV (Etapa 2) é um acréscimo e não pode mudar o comportamento atual do firmware.
- Qualquer mudança no formato do CSV segue o [contrato](csv-contract.md) e é feita em todos os produtores ao mesmo tempo.

**Por quê:** cada lado pode ser desenvolvido, testado e apresentado sozinho, e o dashboard pode trocar a fonte de dados (por exemplo, MQTT no futuro) sem tocar no firmware.

## D20. Testes do web ficam em `src/test/`

Os `*.test.ts` do Vitest ficam em `web/src/test/`, espelhando o caminho do arquivo sob teste (`lib/risk-level.ts` → `test/lib/risk-level.test.ts`). Imports do código sob teste usam o alias `@/`.
**Por quê:** separa produção de teste sem mudar as camadas; a árvore de `app/`, `components/`, `hooks/`, `services/` e `lib/` fica só com o que roda.
**Alternativa descartada:** manter o teste ao lado do arquivo (`x.ts` → `x.test.ts`), que misturava as pastas de produção.

## D21. Auth com Better Auth + SQLite local; app protegido

Login/cadastro usam Better Auth com `better-sqlite3` em `web/.data/auth.sqlite`. Não há Postgres nem Docker no protótipo. O dashboard e o SSE exigem sessão; `/login`, `/cadastro` e `/api/auth/*` são públicos. O cadastro pede nome; a navbar mostra nome e e-mail. Alertas leem e-mails do SQLite.
**Substitui** o trecho de D11 (“Sem banco, sem login…”) e a auth caseira JSON+HMAC da Etapa 5.
**Por quê:** menos código nosso, DX igual a um arquivo local, foco na lógica de produto.
**Alternativa descartada:** Postgres no Docker (processo extra); JSON caseiro (sessão/hash manuais); Better Auth sem proteger o app.

## D22. Wi-Fi + MQTT fica para depois do check point

Em 2026-11-16, os professores confirmaram que a comunicação por **Wi-Fi + MQTT** pode ficar para uma etapa posterior. Até lá, a placa envia as leituras pela **USB (Serial)** e o filtro do Monitor Serial grava o `daily-report.csv` ([D3](#d3-a-placa-grava-o-csv-por-meio-de-um-filtro-do-monitor-serial-do-platformio)).
**Por quê:** o fluxo atual já atende ao check point de ponta a ponta; o MQTT só troca a **entrada** dos dados (um coletor grava o mesmo CSV), sem mudar o back-end nem o dashboard.

## D23. Wi-Fi + MQTT: a placa publica, um coletor grava o mesmo CSV

**Substitui** o adiamento de [D22](#d22-wi-fi--mqtt-fica-para-depois-do-check-point). Só a **entrada** dos dados muda; o `web/` e o [contrato do CSV](csv-contract.md) não mudam.

```
ESP32 ──Wi-Fi──► Mosquitto (no PC) ──► hardware/mqtt/coletor_mqtt.py ──► ./daily-report.csv ──► web/
```

- **Firmware:** a rede roda numa **task FreeRTOS própria** (`src/rede_mqtt.cpp`, core 0). O `loop()` só entrega a linha a uma fila de 1 posição (`xQueueOverwrite`, nunca bloqueia). Wi-Fi ou broker fora do ar **não atrasam** o alarme local; a task reconecta sozinha. A lógica de risco e os pinos não mudam.
- **Payload:** a **mesma** linha `CSV,<15 campos>` que vai para a USB, no tópico `gasguard/<local>/leituras` (QoS 0, 1 por segundo). Status em `gasguard/<local>/status`: `online` ao conectar e `offline` pelo LWT, os dois retidos.
- **Coletor:** Python + `paho-mqtt`. Reaproveita a validação e a gravação do filtro do Monitor Serial (uma regra só): hora do PC, origem `placa`, rotação diária, no máximo 1 linha/s.
- **USB continua** como reserva ([D3](#d3-a-placa-grava-o-csv-por-meio-de-um-filtro-do-monitor-serial-do-platformio)). Com o Monitor aberto **e** o coletor rodando, quem gravar primeiro fica com o segundo; o outro vê a `hora` na última linha do arquivo e descarta.
- **Credenciais** em `hardware/include/segredos.h`, fora do Git (o repositório é público). **Sem esse arquivo, o firmware compila sem Wi-Fi/MQTT** e funciona como antes, só pela USB.
- **Broker:** Mosquitto no mesmo PC do web (`hardware/mqtt/mosquitto.conf`, porta 1883, sem senha, só na rede local), como sugere o enunciado. Tudo continua local ([D8](#d8-o-web-roda-local-no-mesmo-computador-do-csv)).

**Por quê:** cumpre o requisito "Wi-Fi + MQTT" da disciplina sem tocar no web (D19) nem nas regras de risco, e mantém o plano B pela USB para a apresentação. A task + fila também é o primeiro passo do firmware em tarefas FreeRTOS.
**Alternativas descartadas:** (1) o web assinar o MQTT direto, que mexeria em `services/report`, no SSE e nos testes; (2) rede dentro do `loop()`, que arriscaria travar o alarme numa reconexão; (3) broker na nuvem, que exigiria colocar o web online também.
