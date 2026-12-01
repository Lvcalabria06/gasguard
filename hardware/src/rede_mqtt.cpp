#include <Arduino.h>
#include "rede_mqtt.h"

// Todos os logs desta task usam UM Serial.printf terminado em "\n": cada um vira uma única
// escrita na UART, então nunca corta uma linha "CSV,..." que o loop() esteja imprimindo.

#if __has_include("segredos.h")

#include <WiFi.h>
#include <PubSubClient.h>
#include "segredos.h"

#ifndef MQTT_PORTA
#define MQTT_PORTA 1883
#endif
#ifndef MQTT_LOCAL
#define MQTT_LOCAL "cozinha"
#endif
#ifndef MQTT_USUARIO
#define MQTT_USUARIO nullptr
#endif
#ifndef MQTT_SENHA
#define MQTT_SENHA nullptr
#endif

namespace {

const size_t   TAMANHO_LINHA      = 128;    // a linha CSV tem ~70 caracteres
const uint32_t ESPERA_WIFI_MS     = 15000;  // sem Wi-Fi por esse tempo: recomeça a tentativa
const uint32_t ESPERA_MQTT_MS     = 3000;   // intervalo entre tentativas de conectar no broker
const uint32_t PILHA_TAREFA       = 6144;   // bytes
const BaseType_t CORE_REDE        = 0;      // o loop() do Arduino roda no core 1

struct Linha {
  char texto[TAMANHO_LINHA];
};

// Fila de 1 posição usada como "caixa postal": xQueueOverwrite deixa sempre a leitura
// mais recente. Leitura velha não interessa ao dashboard (ele mostra o agora).
QueueHandle_t caixaLinha = nullptr;

WiFiClient clienteTcp;
PubSubClient mqtt(clienteTcp);

char idCliente[32];
char topicoLeituras[80];
char topicoStatus[80];

bool conectaBroker() {
  // LWT: se a placa sumir (energia, Wi-Fi), o broker publica "offline" no status, retido.
  bool ok = mqtt.connect(idCliente, MQTT_USUARIO, MQTT_SENHA, topicoStatus, 1, true, "offline");
  if (ok) mqtt.publish(topicoStatus, "online", true);
  return ok;
}

void tarefaRede(void*) {
  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(true);
  WiFi.begin(WIFI_SSID, WIFI_SENHA);
  Serial.printf("[rede] conectando ao Wi-Fi \"%s\"...\n", WIFI_SSID);

  mqtt.setServer(MQTT_HOST, MQTT_PORTA);
  mqtt.setBufferSize(256);
  mqtt.setKeepAlive(15);
  mqtt.setSocketTimeout(3);

  bool wifiOk = false;
  bool mqttOk = false;
  bool avisouFalhaMqtt = false;
  uint32_t inicioTentativaWifi = millis();
  uint32_t ultimaTentativaMqtt = 0;
  bool tentarMqttJa = true;
  Linha linha;

  for (;;) {
    // ---- Wi-Fi ----
    if (WiFi.status() != WL_CONNECTED) {
      if (wifiOk) {
        wifiOk = false;
        mqttOk = false;
        Serial.printf("[rede] Wi-Fi caiu; tentando reconectar (alarme local segue normal)\n");
        inicioTentativaWifi = millis();
      }
      if (millis() - inicioTentativaWifi >= ESPERA_WIFI_MS) {
        Serial.printf("[rede] ainda sem Wi-Fi \"%s\"; tentando de novo\n", WIFI_SSID);
        WiFi.disconnect();
        WiFi.begin(WIFI_SSID, WIFI_SENHA);
        inicioTentativaWifi = millis();
      }
      xQueueReceive(caixaLinha, &linha, pdMS_TO_TICKS(500));  // descarta: não há para onde enviar
      continue;
    }
    if (!wifiOk) {
      wifiOk = true;
      tentarMqttJa = true;
      Serial.printf("[rede] Wi-Fi conectado, IP da placa: %s\n", WiFi.localIP().toString().c_str());
    }

    // ---- Broker MQTT ----
    if (!mqtt.connected()) {
      if (mqttOk) {
        mqttOk = false;
        Serial.printf("[rede] conexao com o broker caiu; tentando reconectar\n");
      }
      if (tentarMqttJa || millis() - ultimaTentativaMqtt >= ESPERA_MQTT_MS) {
        tentarMqttJa = false;
        ultimaTentativaMqtt = millis();
        if (conectaBroker()) {
          mqttOk = true;
          avisouFalhaMqtt = false;
          Serial.printf("[rede] MQTT conectado em %s:%d, publicando em %s\n",
                        MQTT_HOST, MQTT_PORTA, topicoLeituras);
        } else if (!avisouFalhaMqtt) {
          avisouFalhaMqtt = true;
          Serial.printf("[rede] broker %s:%d nao respondeu (estado %d); tentando a cada %lu s\n",
                        MQTT_HOST, MQTT_PORTA, mqtt.state(), (unsigned long)(ESPERA_MQTT_MS / 1000));
        }
      }
    }
    mqtt.loop();

    // ---- Publica a leitura mais recente ----
    if (xQueueReceive(caixaLinha, &linha, pdMS_TO_TICKS(50)) == pdTRUE && mqtt.connected()) {
      mqtt.publish(topicoLeituras, linha.texto);  // QoS 0: 1 leitura/s, a próxima já vem
    }
  }
}

}  // namespace

void iniciaRedeMqtt() {
  caixaLinha = xQueueCreate(1, sizeof(Linha));
  if (caixaLinha == nullptr) {
    Serial.printf("[rede] sem memoria para a fila; Wi-Fi/MQTT desligados (USB continua)\n");
    return;
  }
  uint64_t mac = ESP.getEfuseMac();
  snprintf(idCliente, sizeof(idCliente), "gasguard-%06lx", (unsigned long)(mac >> 24) & 0xFFFFFFUL);
  snprintf(topicoLeituras, sizeof(topicoLeituras), "gasguard/%s/leituras", MQTT_LOCAL);
  snprintf(topicoStatus, sizeof(topicoStatus), "gasguard/%s/status", MQTT_LOCAL);

  BaseType_t criada = xTaskCreatePinnedToCore(tarefaRede, "rede_mqtt", PILHA_TAREFA, nullptr, 1,
                                              nullptr, CORE_REDE);
  if (criada != pdPASS) {
    Serial.printf("[rede] nao foi possivel criar a task de rede; Wi-Fi/MQTT desligados (USB continua)\n");
    vQueueDelete(caixaLinha);
    caixaLinha = nullptr;
  }
}

void publicaLinhaMqtt(const char* linha) {
  if (caixaLinha == nullptr) return;
  Linha l;
  strncpy(l.texto, linha, TAMANHO_LINHA - 1);
  l.texto[TAMANHO_LINHA - 1] = '\0';
  xQueueOverwrite(caixaLinha, &l);
}

#else  // sem segredos.h: só USB, exatamente como antes do MQTT

#warning "GasGuard: hardware/include/segredos.h nao existe; compilando SEM Wi-Fi/MQTT (so USB). Veja segredos.exemplo.h"

void iniciaRedeMqtt() {
  Serial.printf("[rede] Wi-Fi/MQTT desligados: falta hardware/include/segredos.h (leituras so pela USB)\n");
}

void publicaLinhaMqtt(const char*) {}

#endif
