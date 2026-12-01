#pragma once

// =====================================================================
//  Modelo das credenciais de Wi-Fi e MQTT.
//  1. Copie este arquivo para hardware/include/segredos.h
//  2. Preencha os valores abaixo
//  O segredos.h está no .gitignore: NUNCA faça commit dele (o repositório é público).
//  Sem o segredos.h, o firmware compila sem Wi-Fi/MQTT e funciona só pela USB.
// =====================================================================

// Rede Wi-Fi de 2,4 GHz (a ESP32 não conecta em 5 GHz)
#define WIFI_SSID   "nome-da-rede"
#define WIFI_SENHA  "senha-da-rede"

// Broker MQTT: IP do computador que roda o Mosquitto, na mesma rede Wi-Fi.
// No Windows, descubra com `ipconfig` (Endereço IPv4). Ex.: "192.168.0.15"
#define MQTT_HOST   "192.168.0.15"
#define MQTT_PORTA  1883

// Nome do local: os tópicos ficam gasguard/<local>/leituras e gasguard/<local>/status
#define MQTT_LOCAL  "cozinha"

// Opcional: só se o broker exigir usuário e senha
// #define MQTT_USUARIO "gasguard"
// #define MQTT_SENHA   "senha-do-broker"
