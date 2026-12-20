# Inter-Subsystem Communication Protocol Specification

## 1. Design Goals

- Lightweight, deterministic framing suitable for STM32 and ESP32 microcontrollers.
- Built-in CRC-16-CCITT error detection to reject corrupted serial/RF frames before AI scoring.
- Human-readable JSON-lines (JSONL) option for rapid laboratory debugging alongside compact binary framing for future flight-like OBDH testing.

## 2. Binary Telemetry Frame Format (28 Bytes Payload + 8 Bytes Overhead = 36 Bytes)

| Offset | Size (B) | Field | Type | Description |
| --- | --- | --- | --- | --- |
| 0 | 2 | `SOF` | `uint16` | Start-of-frame marker `0xAA55` |
| 2 | 1 | `version` | `uint8` | Protocol version (`0x01`) |
| 3 | 1 | `msg_type` | `uint8` | `0x01` = Telemetry, `0x02` = Fault Event, `0x03` = Recovery Advisory (Dry-Run), `0x04` = Heartbeat |
| 4 | 2 | `seq_num` | `uint16` | Monotonic frame sequence counter (little-endian) |
| 6 | 4 | `timestamp_ms` | `uint32` | Emulator/OBC uptime in milliseconds |
| 10 | 1 | `mode` | `uint8` | `0`=idle, `1`=normal, `2`=high_comm, `3`=eclipse, `4`=safe_mode |
| 11 | 1 | `flags` | `uint8` | Bit 0: fault active, Bit 1: safe mode, Bit 2: dry-run recovery |
| 12 | 2 | `bus_voltage_mv` | `uint16` | Millivolts (e.g., `8050` = 8.050 V) |
| 14 | 2 | `bus_current_ma` | `uint16` | Milliamps (e.g., `620` = 0.620 A) |
| 16 | 2 | `battery_temp_dc` | `int16` | Deci-Celsius (e.g., `225` = 22.5 °C) |
| 18 | 2 | `board_temp_dc` | `int16` | Deci-Celsius |
| 20 | 2 | `comm_rssi_dbm` | `int16` | dBm (e.g., `-70`) |
| 22 | 2 | `packet_loss_bp` | `uint16` | Basis points (0.01% units; `120` = 1.20%) |
| 24 | 2 | `sensor_reading_x10` | `int16` | Scaled payload reading ×10 |
| 26 | 1 | `cpu_util_pct` | `uint8` | 0–100 % |
| 27 | 1 | `mem_usage_pct` | `uint8` | 0–100 % |
| 28 | 2 | `node_heartbeat_ms` | `uint16` | Polling latency in ms |
| 30 | 2 | `crc16` | `uint16` | CRC-16-CCITT (`poly=0x1021, init=0xFFFF`) over bytes `2..29` |
| 32 | 1 | `EOF` | `uint8` | End-of-frame marker `0x55` |

## 3. Laboratory JSONL Framing (Phase 1 Bench Bring-Up)

```json
{"seq":42,"ts_ms":42000,"mode":"normal","v":8.04,"i":0.63,"bat_t":22.1,"brd_t":31.4,"rssi":-70.2,"loss":1.1,"sens":47.6,"cpu":36.0,"mem":41.8,"hb_ms":101,"crc":"A4F2"}
```

CRC-16-CCITT is appended as a 4-hex-digit field computed over the canonical payload substring. Frames failing CRC validation are discarded and increment `crc_error_count`.
