/**
 * @file packet_codec.h
 * @brief Shared packed telemetry frame definition and CRC-16-CCITT helper.
 *
 * STATUS: Provisional design scaffold for future STM32/ESP32 HIL integration.
 *         Not yet hardware-verified on physical target boards.
 */

#ifndef CUBESAT_PACKET_CODEC_H
#define CUBESAT_PACKET_CODEC_H

#include <stdint.h>
#include <stddef.h>

#define CUBESAT_SOF_MARKER       0xAA55u
#define CUBESAT_EOF_MARKER       0x55u
#define CUBESAT_PROTO_VERSION    0x01u

typedef enum {
    MSG_TELEMETRY       = 0x01,
    MSG_FAULT_EVENT     = 0x02,
    MSG_RECOVERY_STATUS = 0x03,
    MSG_HEARTBEAT       = 0x04
} CubeSatMsgType;

typedef enum {
    MODE_IDLE      = 0,
    MODE_NORMAL    = 1,
    MODE_HIGH_COMM = 2,
    MODE_ECLIPSE   = 3,
    MODE_SAFE_MODE = 4
} CubeSatMode;

#pragma pack(push, 1)
typedef struct {
    uint16_t sof;
    uint8_t  version;
    uint8_t  msg_type;
    uint16_t seq_num;
    uint32_t timestamp_ms;
    uint8_t  mode;
    uint8_t  flags;
    uint16_t bus_voltage_mv;
    uint16_t bus_current_ma;
    int16_t  battery_temp_dc;
    int16_t  board_temp_dc;
    int16_t  comm_rssi_dbm;
    uint16_t packet_loss_bp;
    int16_t  sensor_reading_x10;
    uint8_t  cpu_util_pct;
    uint8_t  mem_usage_pct;
    uint16_t node_heartbeat_ms;
    uint16_t crc16;
    uint8_t  eof;
} CubeSatTelemetryFrame;
#pragma pack(pop)

/**
 * Compute CRC-16-CCITT (polynomial 0x1021, initial value 0xFFFF).
 */
static inline uint16_t cubesat_crc16_ccitt(const uint8_t *data, size_t len) {
    uint16_t crc = 0xFFFFu;
    for (size_t i = 0; i < len; ++i) {
        crc ^= ((uint16_t)data[i]) << 8;
        for (int b = 0; b < 8; ++b) {
            if (crc & 0x8000u) {
                crc = (uint16_t)((crc << 1) ^ 0x1021u);
            } else {
                crc = (uint16_t)(crc << 1);
            }
        }
    }
    return crc;
}

#endif /* CUBESAT_PACKET_CODEC_H */
