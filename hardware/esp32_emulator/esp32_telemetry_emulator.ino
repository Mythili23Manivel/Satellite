/**
 * @file esp32_telemetry_emulator.ino
 * @brief Planned ESP32 subsystem telemetry & bench fault-injection emulator.
 *
 * STATUS: Provisional Arduino/ESP32 sketch scaffold. NOT YET FLASHED OR TESTED
 * on physical ESP32 hardware.
 *
 * Serial Bench Commands (USB UART0 @ 115200 bps):
 *   f0 = Clear faults (nominal)
 *   f1 = Voltage drop
 *   f2 = Excessive current
 *   f3 = Temperature excursion
 *   f4 = Sensor drift
 *   f5 = Comm interruption
 *   f6 = Processor hang
 *   f7 = Memory anomaly
 *   f8 = Unresponsive node
 */

#include <Arduino.h>
#include "../communication_protocol/packet_codec.h"

/* Provisional UART2 pins for ESP32 DevKit V1 — verify schematic before wiring */
static const int UART2_RX_PIN = 16;
static const int UART2_TX_PIN = 17;

static uint16_t seq_num = 0;
static uint8_t active_fault = 0;
static unsigned long last_tx_ms = 0;

void handleBenchCommand() {
    if (!Serial.available()) return;
    String cmd = Serial.readStringUntil('\n');
    cmd.trim();
    if (cmd.length() == 2 && cmd.charAt(0) == 'f') {
        int id = cmd.charAt(1) - '0';
        if (id >= 0 && id <= 8) {
            active_fault = (uint8_t)id;
            Serial.printf("[BENCH] Active simulated fault set to f%d\n", active_fault);
        }
    }
}

void buildFrame(CubeSatTelemetryFrame &f) {
    memset(&f, 0, sizeof(f));
    f.sof = CUBESAT_SOF_MARKER;
    f.version = CUBESAT_PROTO_VERSION;
    f.msg_type = (active_fault == 0) ? MSG_TELEMETRY : MSG_FAULT_EVENT;
    f.seq_num = seq_num++;
    f.timestamp_ms = millis();
    f.mode = MODE_NORMAL;
    f.flags = (active_fault > 0) ? 0x01 : 0x00;

    /* Nominal baselines (replace with real INA219/TMP117/IMU reads in Phase 2) */
    f.bus_voltage_mv    = 8050;
    f.bus_current_ma    = 620;
    f.battery_temp_dc   = 220;
    f.board_temp_dc     = 310;
    f.comm_rssi_dbm     = -70;
    f.packet_loss_bp    = 120;
    f.sensor_reading_x10 = 475;
    f.cpu_util_pct      = 36;
    f.mem_usage_pct     = 42;
    f.node_heartbeat_ms = 102;

    switch (active_fault) {
        case 1: f.bus_voltage_mv = 6450; break;                         /* Voltage drop */
        case 2: f.bus_current_ma = 2150; f.bus_voltage_mv = 7550; break;/* Excessive current */
        case 3: f.battery_temp_dc = 435; f.board_temp_dc = 530; break;  /* Temp excursion */
        case 4: f.sensor_reading_x10 = 635; break;                      /* Sensor drift */
        case 5: f.comm_rssi_dbm = -99; f.packet_loss_bp = 6200; break;  /* Comm interruption */
        case 6: f.cpu_util_pct = 96; f.node_heartbeat_ms = 195; break;  /* Processor hang */
        case 7: f.mem_usage_pct = 86; f.cpu_util_pct = 55; break;       /* Memory anomaly */
        case 8: f.node_heartbeat_ms = 560; f.packet_loss_bp = 2600; break; /* Unresponsive node */
        default: break;
    }

    f.crc16 = cubesat_crc16_ccitt(
        ((const uint8_t *)&f) + 2,
        sizeof(CubeSatTelemetryFrame) - 5
    );
    f.eof = CUBESAT_EOF_MARKER;
}

void setup() {
    Serial.begin(115200);
    Serial2.begin(115200, SERIAL_8N1, UART2_RX_PIN, UART2_TX_PIN);
    Serial.println("CubeSat-AI-FDIR ESP32 Emulator Ready (Provisional Scaffold - Untested)");
}

void loop() {
    handleBenchCommand();
    unsigned long now = millis();
    if (now - last_tx_ms >= 1000) {
        last_tx_ms = now;
        CubeSatTelemetryFrame frame;
        buildFrame(frame);

        /* Binary frame toward STM32 OBC */
        Serial2.write((const uint8_t *)&frame, sizeof(frame));

        /* Human-readable JSONL mirror over USB for bench debugging */
        Serial.printf(
            "{\"seq\":%u,\"ts_ms\":%lu,\"v\":%.2f,\"i\":%.2f,\"bat_t\":%.1f,"
            "\"brd_t\":%.1f,\"rssi\":%d,\"loss\":%.2f,\"sens\":%.1f,\"cpu\":%u,"
            "\"mem\":%u,\"hb_ms\":%u,\"fault\":%u,\"crc\":\"%04X\"}\n",
            frame.seq_num,
            (unsigned long)frame.timestamp_ms,
            frame.bus_voltage_mv / 1000.0f,
            frame.bus_current_ma / 1000.0f,
            frame.battery_temp_dc / 10.0f,
            frame.board_temp_dc / 10.0f,
            frame.comm_rssi_dbm,
            frame.packet_loss_bp / 100.0f,
            frame.sensor_reading_x10 / 10.0f,
            frame.cpu_util_pct,
            frame.mem_usage_pct,
            frame.node_heartbeat_ms,
            active_fault,
            frame.crc16
        );
    }
}
