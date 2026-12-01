#pragma once

// =====================================================================
//  GASGUARD - Wi-Fi + MQTT (docs/decisions.md D23)
//  A placa publica a mesma linha "CSV,..." que imprime na USB no tópico
//  gasguard/<local>/leituras. Um coletor no PC (hardware/mqtt/) grava o
//  daily-report.csv. A rede roda numa task FreeRTOS própria, no core 0:
//  Wi-Fi ou broker fora do ar NUNCA atrasam o loop(), o LED nem o buzzer.
//
//  Sem hardware/include/segredos.h, estas funções não fazem nada e a placa
//  funciona exatamente como antes, só pela USB.
// =====================================================================

// Chame uma vez no setup(), logo depois do Serial.begin().
void iniciaRedeMqtt();

// Entrega a linha mais recente para a task de rede. Nunca bloqueia: se a
// rede estiver lenta, a leitura anterior que ainda não saiu é substituída.
void publicaLinhaMqtt(const char* linha);
