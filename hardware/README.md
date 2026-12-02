# GasGuard 2.0

Sistema embarcado com **ESP32** que monitora a cozinha e classifica o **risco de vazamento de gás e de incêndio**, cruzando informações de vários sensores e avisando o usuário com **luz e som**.

> ⚠️ **Protótipo acadêmico** desenvolvido para a disciplina de **Sistemas Embarcados — CESAR School (2026)**.
> **Não é um detector certificado** de GLP, fumaça ou incêndio e não substitui equipamentos de segurança homologados.

---

## Sumário

- [O problema](#o-problema)
- [A ideia](#a-ideia)
- [Hardware](#hardware)
- [Ligações](#ligações)
- [Como o firmware funciona](#como-o-firmware-funciona)
- [Níveis de risco](#níveis-de-risco)
- [Como rodar o projeto](#como-rodar-o-projeto)
- [Wi-Fi + MQTT (sem cabo de dados)](#wi-fi--mqtt-sem-cabo-de-dados)
- [Como testar](#como-testar)
- [Ajustes no código](#ajustes-no-código)
- [Problemas comuns](#problemas-comuns)
- [Limitações conhecidas](#limitações-conhecidas)
- [Próximas etapas](#próximas-etapas)
- [Estrutura do repositório](#estrutura-do-repositório)

---

## O problema

Vazamentos de gás de cozinha (GLP) e fogões ligados sem ninguém por perto podem passar despercebidos dentro de casa. O perigo aumenta muito quando o gás vazando se encontra com uma **chama** ou uma **fonte de calor**.

## A ideia

Um sensor sozinho dá apenas um **indício**. Vários sensores juntos indicam um **risco maior**.

O GasGuard não apenas avisa "tem gás": ele combina as leituras e classifica a situação. Por exemplo:

| O que os sensores detectam | O que o sistema conclui |
|---|---|
| Só gás GLP | Vazamento de gás |
| Gás GLP **+** chama | **ALTO RISCO DE INCÊNDIO PELA CHAMA E PELO VAZAMENTO DE GÁS** |
| Gás GLP **+** temperatura subindo | Alto risco: vazamento com aumento de temperatura |
| Fogão ligado **+** nenhuma chama | Possível boca apagada com gás saindo |
| Fogão ligado **+** ninguém por perto há muito tempo | Fogão sem supervisão |

Papéis dos sensores:
- **MQ-6** é o sensor **principal**, específico para GLP (propano e butano).
- **MQ-2**, **chama**, **temperatura**, **fogão** e **movimento** funcionam como **agravantes**: aumentam o nível de risco quando aparecem junto com outra condição.
- O sensor de movimento **nunca cancela** um alerta de gás. Ele só indica se há alguém supervisionando o fogão.

---

## Hardware

| Componente | Função |
|---|---|
| ESP32 NodeMCU (DevKit) | Microcontrolador com Wi-Fi; roda o firmware |
| MQ-6 (módulo) | Sensor de GLP — sensor principal de vazamento |
| MQ-2 (módulo) | Sensor de gases em geral e fumaça |
| Sensor IR de chama (módulo) | Detecta chama na região do fogão |
| DHT11 (módulo) | Temperatura ambiente |
| Sensor PIR (HC-SR501 ou similar) | Detecta movimento (supervisão do fogão) |
| Botão | Simula o fogão ligado/desligado |
| LED RGB (cátodo comum) | Indica o nível de risco |
| LED comum | Acende quando há chama |
| Buzzer | Alarme sonoro |
| Resistores 220 Ω (×4) | LED RGB e LED de chama |
| Resistores 10 kΩ (×6) | Divisores de tensão dos sensores MQ |
| Protoboard, jumpers e cabo USB | Montagem |

---

## Ligações

| Componente | Pino do componente | ESP32 |
|---|---|---|
| MQ-2 | AO (pelo divisor de tensão) | **D34** |
| MQ-6 | AO (pelo divisor de tensão) | **D13** |
| Sensor de chama | DO | **D15** |
| PIR | OUT | **D14** |
| Botão do fogão | um lado / outro lado | **D32** / GND |
| DHT11 | OUT | **D4** |
| LED de chama | + (com 220 Ω) | **D5** |
| LED RGB | R / G / B (cada um com 220 Ω) | **D33 / D25 / D26** |
| LED RGB | comum (perna mais longa) | GND |
| Buzzer | + | **D19** |

**Alimentação:**

| Trilha | Origem | Alimenta |
|---|---|---|
| 5 V | pino **VIN** da ESP32 (ou fonte 5 V externa) | MQ-2, MQ-6, PIR |
| 3,3 V | pino **3V3** da ESP32 | Sensor de chama, DHT11 |
| GND | qualquer **GND** da ESP32 | **Todos** os componentes |

> Todos os GNDs precisam estar ligados entre si.

### Divisor de tensão dos sensores MQ (obrigatório)

Os sensores MQ são alimentados com 5 V, e a saída AO pode chegar a 5 V. Os pinos da ESP32 aceitam no máximo **3,3 V**. Por isso cada MQ passa por um divisor com três resistores de 10 kΩ:

```
AO do MQ ── 10k ──┬── 10k ── 10k ── GND
                  │
            D34 (MQ-2) ou D13 (MQ-6)
```

Os dois resistores de baixo, em série, somam 20 kΩ. A tensão que chega à ESP32 fica em, no máximo, 5 V × 20/30 ≈ **3,3 V**.

**Nunca ligue o AO direto na ESP32**, e **não ligue o pino DO** dos módulos MQ (ele também sai em 5 V).

### Por que esses pinos

- O **D34** (MQ-2) é do **ADC1**, que continua funcionando com o Wi-Fi ligado.
- O **D13** (MQ-6) é do **ADC2**, que **para de ler quando o Wi-Fi está ligado**. Pela USB (Serial) funciona. Na etapa de Wi-Fi + MQTT, o MQ-6 precisa voltar para o **D35** (ADC1, livre).
- O **D15** (chama) é um pino de inicialização: se estiver em LOW no boot, a placa só deixa de imprimir as mensagens de boot, sem outro efeito.
- Foram evitados **RX0/TX0** (usados pela comunicação USB) e **GPIO 0, 2 e 12** (usados na inicialização da placa).

---

## Como o firmware funciona

O código fica em [`src/main.cpp`](src/main.cpp).

### 1. Inicialização (de 70 a 90 segundos)

1. **Aquecimento (60 s)** — LED RGB **piscando azul devagar**. Os sensores MQ têm um aquecedor interno e precisam esquentar para dar leituras estáveis. O PIR estabiliza ao mesmo tempo.
2. **Calibração (10 a 30 s)** — LED **piscando vermelho**. O sistema mede o **ar limpo** (base de cada MQ) e a **temperatura ambiente**.
3. **Sistema ativo.**

Os alarmes funcionam **por comparação com a base**, e não com um número fixo. Isso torna o sistema independente do ambiente e da calibração de fábrica de cada sensor.

### 2. Monitoramento contínuo

| O que | Com que frequência | Como |
|---|---|---|
| Chama | o tempo todo | Considera "chama presente" por 1,5 s após a última detecção, porque a chama tremula |
| Botão do fogão | o tempo todo | Cada aperto liga/desliga, com proteção contra trepidação |
| Movimento (PIR) | o tempo todo | Conta há quanto tempo não há movimento com o fogão ligado |
| MQ-2 e MQ-6 | a cada 1 s | Média de 20 leituras; compara com a base (a base se ajusta a cada 2 s) |
| Temperatura | a cada 1 s | Descarta leituras impossíveis (< 5 °C ou > 60 °C) |

### 3. Decisões que deixam o sistema mais confiável

- **Histerese:** um alerta só é desligado quando o valor cai um pouco abaixo do limite, para não ficar ligando e desligando.
- **Base adaptativa dos MQ:** sensores MQ "derivam" lentamente, principalmente quando novos. Com o gás normal, a base acompanha essa deriva; durante um alerta, ela fica parada para não "engolir" um vazamento.
- **Falha de sensor:** se o sensor de temperatura parar de responder, o sistema entra em **FALHA** em vez de fingir que está tudo normal.

### 4. Avaliação de risco

A cada ciclo, a função `avaliaCenario()` testa as regras **da mais grave para a menos grave**. A primeira que bater define o cenário atual, que controla o LED, o buzzer e as mensagens no terminal.

---

## Níveis de risco

| Nível | Situações | LED RGB | Buzzer |
|---|---|---|---|
| **CRÍTICO** | Gás GLP (MQ-6) **+** chama | Vermelho e azul alternando | Sirene |
| **ALTO RISCO** | MQ-2 + chama · GLP + temperatura alta · GLP confirmado pelos dois MQ · GLP com fogão ligado sem supervisão · chama + temperatura alta com fogão desligado | Roxo piscando rápido | Bip agudo rápido |
| **ALERTA** | Vazamento de GLP · gases/fumaça altos (MQ-2) · fogão ligado sem movimento há 60 s | Azul (gás) ou amarelo (fogão) piscando rápido | Bip-bip |
| **ATENÇÃO** | Gás um pouco acima do normal · fogão ligado sem chama por 10 s · fogão sem movimento há 30 s · chama com fogão desligado · temperatura 2 °C acima do ambiente | Azul, amarelo ou verde piscando devagar | Bip curto a cada 3 s |
| **FALHA** | Sensor de temperatura sem resposta | Apagado | Silêncio |
| **NORMAL** | Nada detectado · fogão em uso com supervisão | Vermelho fixo | Silêncio |

O **LED de chama** (D26) é independente: acende sempre que o sensor vê chama.

### Mensagens no terminal

Quando o cenário muda, o Monitor Serial mostra um bloco em destaque:

```
!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!
 [CRITICO] ALTO RISCO DE INCENDIO PELA CHAMA E PELO VAZAMENTO DE GAS
 Leituras: MQ-6 VAZAMENTO (+850) | MQ-2 atencao (+320) | Chama: SIM | Temp: 26.8 C (limite 28.4) | Fogao: desligado | Movimento: SIM
 Orientacao (simulada): Nao acionar interruptores, fechar o registro de gas se for seguro, ventilar e sair do local.
!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!
```

Ao voltar ao normal, ele informa quanto tempo durou a situação. A cada 2 segundos também aparece uma linha da tabela de leituras (`MOSTRAR_TABELA`), e eventos isolados aparecem com o prefixo `[evento]`. A linha `CSV,...` de cada segundo (`MOSTRAR_CSV`) precisa ficar em `true`: é dela que o app web depende.

### Gravação do `daily-report.csv`

A cada 1 s o firmware também imprime uma linha `CSV,...` (formato em [`docs/csv-contract.md`](../docs/csv-contract.md)). Com o Monitor Serial do PlatformIO aberto, o filtro [`monitor/filter_gasguard.py`](monitor/filter_gasguard.py) (ativado no `platformio.ini`) grava essas linhas no `daily-report.csv` da raiz, e o app web mostra tudo ao vivo. Nada muda no uso: é só abrir o Monitor. Não rode o simulador ao mesmo tempo.

Com o Wi-Fi configurado, a mesma linha também é publicada por **MQTT** e um coletor grava o mesmo CSV, sem cabo de dados. Veja [Wi-Fi + MQTT](#wi-fi--mqtt-sem-cabo-de-dados). Os dois caminhos podem ficar ligados juntos: cada segundo é gravado uma vez só.

---

## Como rodar o projeto

### Pré-requisitos (instalar uma vez)

1. [VS Code](https://code.visualstudio.com/) com a extensão **PlatformIO IDE**.
2. [Git](https://git-scm.com/).
3. Driver USB da ESP32, se o computador não reconhecer a placa: **CP2102** ou **CH340**, conforme o chip ao lado do conector USB.

### Passo a passo

```bash
git clone https://github.com/Lvcalabria06/gasguard.git
```

1. No VS Code, abra o arquivo **`gasguard.code-workspace`** da raiz do repositório (ou abra só a pasta **`hardware/`**). O PlatformIO precisa enxergar o `platformio.ini`.
2. Espere o PlatformIO terminar de configurar. Na primeira vez ele baixa a plataforma ESP32 e as bibliotecas (pode levar alguns minutos).
3. Conecte a ESP32 pelo USB.
4. Na barra azul inferior, clique em **→ (Upload)** e espere aparecer **SUCCESS**.
5. Clique em **🔌 (Serial Monitor)**.

As bibliotecas são instaladas automaticamente a partir do `platformio.ini`:

```ini
[env:esp32dev]
platform = espressif32
board = esp32dev
framework = arduino
monitor_speed = 115200

lib_deps =
    adafruit/DHT sensor library
    adafruit/Adafruit Unified Sensor
    knolleary/PubSubClient@^2.8
```

> Não fixe `upload_port` ou `monitor_port` no `platformio.ini`: a porta COM muda de computador para computador. Sem essas linhas, o PlatformIO detecta a porta sozinho.

---

## Wi-Fi + MQTT (sem cabo de dados)

Com o Wi-Fi configurado, a placa publica a cada 1 s a mesma linha `CSV,...` da USB no tópico `gasguard/cozinha/leituras`. Um **broker** no PC (Mosquitto) recebe a linha, e o **coletor** [`mqtt/coletor_mqtt.py`](mqtt/coletor_mqtt.py) grava o `daily-report.csv`. O app web não muda nada. Decisão e detalhes: [D23](../docs/decisions.md#d23-wi-fi--mqtt-a-placa-publica-um-coletor-grava-o-mesmo-csv).

```
ESP32 ──Wi-Fi──► Mosquitto (no PC) ──► coletor_mqtt.py ──► daily-report.csv ──► app web
```

- A rede roda numa **tarefa FreeRTOS separada** ([`src/rede_mqtt.cpp`](src/rede_mqtt.cpp)). Se o Wi-Fi ou o broker caírem, **o LED, o buzzer e as regras de risco continuam iguais**; a placa só tenta reconectar em segundo plano.
- A USB continua funcionando como antes: é o plano B se o Wi-Fi falhar.
- **Sem o arquivo `include/segredos.h`, o firmware compila sem Wi-Fi/MQTT** e funciona só pela USB (o build mostra um aviso).

### Configurar (uma vez)

> **Antes de tudo, mova o MQ-6 para o D35.** Na montagem atual o MQ-6 está no **D13**, que é do **ADC2** e **para de ler quando o Wi-Fi liga**: com o `segredos.h` criado, o MQ-6 ficaria cego sem dar erro. Passe o fio do ponto do meio do divisor do MQ-6 para o **D35** e troque `pinoMQ6` para `35` em `src/main.cpp`. Só pela USB (sem `segredos.h`), o D13 funciona.

1. **Instale o Mosquitto** no computador que roda o app web: [mosquitto.org/download](https://mosquitto.org/download/) (no Windows, o instalador `x64`).
   - No Windows, o instalador cria um **serviço** que ocupa a porta 1883 e só aceita conexões do próprio PC. Pare-o uma vez em um terminal **como administrador**: `net stop mosquitto` (ou em *Serviços → Mosquitto Broker → Parar*, e mude a inicialização para *Manual*).
   - Prefira o Mosquitto do Windows ao do WSL: por padrão, a ESP32 não alcança o WSL pela rede.
2. **Instale o coletor** (Python 3.9+), na raiz do repositório: `python -m pip install -r hardware/mqtt/requirements.txt`
3. **Credenciais:** copie `include/segredos.exemplo.h` para `include/segredos.h` e preencha:
   - `WIFI_SSID` e `WIFI_SENHA`: rede de **2,4 GHz** (a ESP32 não conecta em 5 GHz);
   - `MQTT_HOST`: o IP do computador na rede (no Windows: `ipconfig` → *Endereço IPv4*, ex.: `192.168.0.15`).
   - O `segredos.h` está no `.gitignore`. **Nunca faça commit dele.**
4. **Upload** do firmware, como sempre.

### Rodar (a cada uso)

Três terminais, na raiz do repositório:

```bash
# 1. broker (no Windows: "C:\Program Files\mosquitto\mosquitto.exe" -c hardware\mqtt\mosquitto.conf -v)
mosquitto -c hardware/mqtt/mosquitto.conf -v

# 2. coletor: grava o daily-report.csv
python hardware/mqtt/coletor_mqtt.py

# 3. app web
cd web && npm run dev
```

Ligue a placa em qualquer tomada ou carregador USB. Depois do aquecimento, o coletor mostra `[coletor] placa online` e o dashboard começa a receber as leituras. Na primeira vez, o Windows pergunta se libera o Mosquitto no firewall: **permita em redes privadas**. Se ele não perguntar, libere a porta 1883 (como administrador):

```bash
netsh advfirewall firewall add rule name="Mosquitto 1883" dir=in action=allow protocol=TCP localport=1883
```

Com o Monitor Serial aberto, aparecem mensagens `[rede] ...`: `Wi-Fi conectado, IP da placa: ...` e `MQTT conectado em ...`.

**Testar sem a placa:** com o broker e o coletor rodando, publique uma linha à mão. Ela aparece no `daily-report.csv` e no dashboard:

```bash
mosquitto_pub -h localhost -t gasguard/cozinha/leituras -m "CSV,NORMAL,0,300,290,0,910,900,0,0,26.1,28.1,0,1,0,0"
```

No Windows, o `mosquitto_pub` fica em `C:\Program Files\mosquitto\mosquitto_pub.exe`.

Testes automáticos do coletor: `python -m unittest discover -s hardware/mqtt/tests` na raiz. O de ponta a ponta usa o Mosquitto se ele estiver no PATH; senão é pulado.

---

## Como testar

Espere a inicialização terminar (LED vermelho fixo) antes de qualquer teste. Na primeira vez que usar sensores MQ novos, deixe-os ligados por pelo menos 30 minutos.

> **Segurança:** teste em lugar ventilado. Nunca junte gás e fogo de verdade. Para testar a combinação "gás + chama", use o **controle remoto da TV**, cujo infravermelho é lido pelo sensor de chama.

| Teste | Como fazer | Resultado esperado |
|---|---|---|
| Ar limpo | Não fazer nada | NORMAL, vermelho fixo, silêncio |
| Vapor no MQ-2 | Algodão com álcool a 3–5 cm do MQ-2 (nunca pingar no sensor) | MQ-2 sobe bastante; o MQ-6 sobe pouco. Atenção ou alerta |
| Gás no MQ-6 | Isqueiro **apagado**, só a válvula, por 1–2 s perto do MQ-6 | Atenção e depois alerta (azul piscando + bip-bip) |
| Chama | Controle remoto apontado para o sensor de chama | LED de chama acende; `[evento] Chama detectada` |
| **Crítico** | Gás no MQ-6 + controle remoto no sensor de chama | Vermelho/azul alternando + sirene |
| Gás + temperatura | Gás no MQ-6 + "haaa" de boca aberta no DHT11 | Alto risco (roxo) |
| Fogão sem chama | Apertar o botão e esperar 10 s | Atenção (amarelo) |
| Fogão sem supervisão | Botão ligado + controle remoto no sensor de chama + ninguém na frente do PIR | 30 s: atenção · 60 s: alerta |
| Recuperação | Afastar tudo | Volta ao NORMAL e mostra a duração do incidente |

---

## Ajustes no código

Todos ficam no bloco `// ===== Ajustes =====` no topo do `main.cpp`:

| Constante | Padrão | Para que serve |
|---|---|---|
| `MQ6_ATENCAO` / `MQ6_VAZAMENTO` | 300 / 800 | Quanto acima da base o MQ-6 precisa subir |
| `MQ2_ATENCAO` / `MQ2_VAZAMENTO` | 300 / 800 | Idem para o MQ-2 |
| `AUMENTO_ALERTA` | 2.0 | °C acima do ambiente para "temperatura alta" |
| `AQUECIMENTO_GAS` | 60000 | Tempo de aquecimento em ms |
| `TEMPO_FOGAO_SEM_CHAMA` | 10000 | ms com fogão ligado e sem chama até o aviso |
| `TEMPO_AUSENCIA_AVISO` / `TEMPO_AUSENCIA_ALERTA` | 30000 / 60000 | ms sem movimento com fogão ligado (curtos para demonstração) |
| `TEMPO_SEGURA_CHAMA` | 1500 | ms que a chama continua "presente" após a última detecção |
| `ANODO_COMUM` | false | `true` se o LED RGB for de ânodo comum |
| `CHAMA_ATIVA_EM_LOW` | true | `false` se o módulo de chama mandar HIGH ao detectar |
| `BOTAO_ALTERNA` | true | `false` se usar uma chave que fica travada |

Os limites dos MQ são **experimentais**, calibrados na maquete. Eles não correspondem a concentrações reais de gás (ppm).

---

## Problemas comuns

| Sintoma | Causa provável |
|---|---|
| `could not open port 'COM..'` | Placa desconectada, porta errada ou Monitor aberto em outro programa |
| Upload trava em `Connecting...` | Segure o botão **BOOT** da ESP32 durante a conexão |
| `falha na temperatura` o tempo todo | Fio do DHT11 fora do D4, ou alimentação fraca |
| Chama detectada sem chama | O módulo vê infravermelho do ambiente (sol, lâmpada, lanterna do celular). Se o LED do módulo acende, gire o potenciômetro no sentido anti-horário até ele apagar e afaste o sensor da luz. Se o LED do módulo fica apagado, confira o fio do DO no D15. A calibração mostra `Sensor de chama na calibracao: ativo em X%` e avisa quando ele dispara sem chama |
| Leitura de um MQ perto de 0 | AO, divisor ou VCC fora do lugar (VCC deve ir no **VIN**) |
| Leitura de um MQ travada perto de 4095 | AO ligado direto na ESP32, sem divisor. **Desligue e corrija** |
| PIR detecta movimento sozinho | Sensibilidade alta, sensor vendo a sala, ou calor dos MQ. Ajuste os potenciômetros para o mínimo e afaste-o dos MQ |
| Caracteres estranhos (`����`) no Monitor | Ruído no cabo USB ou queda de tensão. Troque o cabo ou use fonte 5 V externa |
| Cores do LED invertidas | LED de ânodo comum: mude `ANODO_COMUM` para `true` |
| `[rede] ainda sem Wi-Fi` repetindo | SSID ou senha errados no `segredos.h`, ou rede de 5 GHz |
| `[rede] broker ... nao respondeu` | Mosquitto parado, `MQTT_HOST` errado (o IP do PC mudou?) ou porta 1883 bloqueada no firewall |
| Coletor diz `placa online`, mas o CSV não cresce | `--local` do coletor diferente do `MQTT_LOCAL` do `segredos.h` |
| `Address already in use` ao iniciar o Mosquitto | O serviço do Mosquitto do Windows já está rodando: `net stop mosquitto` como administrador |

---

## Limitações conhecidas

- Os sensores MQ **não são seletivos**: álcool, perfume e acetona também elevam a leitura (principalmente no MQ-2), o que pode gerar falsos positivos.
- Sensores MQ novos precisam de horas ligados para estabilizar.
- O PIR detecta **movimento**, não presença: uma pessoa parada pode não ser detectada.
- O sensor de chama pode ser enganado por luz solar direta.
- O DHT11 tem precisão de ±2 °C e resposta lenta.
- Os dois MQ consomem bastante corrente; pela porta USB, a alimentação pode ficar no limite. Para uso prolongado, recomenda-se fonte de 5 V / 1 A ou mais.
- O botão **simula** o fogão: não há leitura real do estado do fogão.

---

## Próximas etapas

- [x] **Registro em CSV** das leituras em tempo real (linha `CSV,...` no firmware + filtro do Monitor Serial).
- [x] **App web** mobile-first com as métricas em tempo real, login e **e-mail** nos casos críticos (em [`web/`](../web/)).
- [x] **Simulador** de cenários para demonstração sem gás nem fogo ([`mock-daily-report.js`](../mock-daily-report.js)).
- [x] Envio de telemetria por **Wi-Fi + MQTT** (a rede já roda numa tarefa FreeRTOS própria).
- [ ] Restante do firmware organizado em tarefas **FreeRTOS**.

O formato do CSV e o que falta no firmware estão em [`docs/csv-contract.md`](../docs/csv-contract.md). As próximas etapas estão em [`docs/roadmap.md`](../docs/roadmap.md).

---

## Estrutura do repositório

```
hardware/
├── platformio.ini      # Configuração da placa e das bibliotecas
├── src/
│   ├── main.cpp        # Firmware do GasGuard
│   └── rede_mqtt.cpp   # Wi-Fi + MQTT numa tarefa FreeRTOS
├── include/
│   ├── rede_mqtt.h
│   └── segredos.exemplo.h  # modelo do segredos.h (Wi-Fi e broker; fora do Git)
├── monitor/            # filtro do Monitor Serial (USB → CSV) e testes
├── mqtt/               # coletor MQTT → CSV, mosquitto.conf e testes
├── lib/ test/          # Pastas padrão do PlatformIO
└── README.md           # Este arquivo
```

O repositório completo (app web, simulador e documentação) está descrito no [README da raiz](../README.md).

---

## Equipe

- Bernardo Heuer
- Lucas Calabria
- Joao Pedro
- Maria Julia Dantas
- Maria Luiza Dantas

---

**Protótipo acadêmico — Sistemas Embarcados, CESAR School 2026. Não é um detector certificado.**
