# Hardware Integration Architecture (Planned — Not Yet Assembled)

> **Status Notice**: This directory specifies the **planned laboratory hardware-in-the-loop (HIL) integration architecture** for Months 3–6 of the TNSCST Student Satellite Design Grant at Kongu Engineering College. Physical STM32/ESP32 wiring, firmware flashing, and bench testing have **NOT** yet been completed in this preliminary repository.

## 1. System Partitioning

The proposed laboratory testbed mirrors onboard CubeSat data handling while preserving safe isolation:

| Zone | Hardware Target | Role | Current Status |
| --- | --- | --- | --- |
| Primary OBC | **STM32** (e.g., Nucleo-F446RE or Nucleo-H743ZI — TBD upon procurement/selection) | Deterministic telemetry framing, CRC validation, watchdog, rule-based FDIR safety manager, safe-mode state machine | C firmware scaffolding provided (`stm32_obc/`) |
| Subsystem Emulator | **ESP32** DevKit (Dual-core Xtensa) | Emulates EPS, Thermal, Communication, and Sensor/Payload telemetry; supports software fault injection over USB-UART bench console | C++/Arduino sketch scaffolding provided (`esp32_emulator/`) |
| Auxiliary Sensors | INA219 (I²C), TMP117/DS18B20 (I²C/1-Wire), MPU6050 or HMC5883L (I²C) | Physical voltage/current, temperature, and reference sensor readings for hybrid bench tests | Interface spec defined below |
| Ground / AI Evaluation | Host PC (Python 3.10+) | Runs trained Isolation Forest + Random Forest models, logs telemetry, renders Streamlit dashboard | **Implemented & working in SIL mode** |

## 2. Bus & Interface Allocation

| Bus | Connection | Purpose | Data Rate / Settings |
| --- | --- | --- | --- |
| **UART1** | ESP32 TX/RX ↔ STM32 USART2 | Framed telemetry packets (ESP32 → STM32) & **dry-run** advisory status (STM32 → ESP32) | 115200 bps, 8N1, CRC-16-CCITT |
| **UART0 (USB)** | STM32 ST-LINK VCP ↔ Host PC | Ground station telemetry mirror & experiment logging | 115200 bps, 8N1 |
| **I²C1** | STM32 ↔ INA219 / TMP117 / IMU | Local EPS power monitor, PCB temperature, payload reference sensor | 400 kHz Fast Mode (3.3 V logic) |
| **SPI1** | STM32 ↔ SD Card / RF Transceiver (optional) | Flight-log storage & optional LoRa/nRF24L01 RF link test | 4–8 MHz, Mode 0 |
| **GPIO** | STM32 Status LEDs / Safe-Mode Flag / Heartbeat | Visual indicators (`NORMAL`=Green, `WARN`=Yellow, `SAFE_MODE`=Red) & watchdog heartbeat | 3.3 V push-pull |

## 3. Provisional Pin Assignment Templates

> **PROVISIONAL — Verify against the exact STM32 Nucleo / ESP32 DevKit schematic and board revision before powering or soldering.**

### 3.1 STM32 OBC (Provisional Nucleo-F4xx-class Mapping)

| Function | Signal | Provisional Pin | Notes |
| --- | --- | --- | --- |
| Telemetry from ESP32 | `USART1_TX` / `USART1_RX` | `PA9` / `PA10` | Cross-connect with ESP32 RX/TX (3.3 V ONLY) |
| Host PC Console | `USART2_TX` / `USART2_RX` | `PA2` / `PA3` | Typically routed via ST-LINK VCP |
| I²C Sensor Bus | `I2C1_SCL` / `I2C1_SDA` | `PB8` / `PB9` | External 4.7 kΩ pull-ups to 3.3 V |
| SPI Log/Radio Bus | `SPI1_SCK` / `MISO` / `MOSI` / `CS` | `PA5` / `PA6` / `PA7` / `PB6` | Provisional chip select |
| Status LEDs | `LED_NORMAL` / `LED_WARN` / `LED_SAFE` | `PC0` / `PC1` / `PC2` | Current-limiting resistors (330 Ω) |
| Subsystem Heartbeat In | `HB_IN` | `PB0` | Optional interrupt-driven timeout check |

### 3.2 ESP32 Subsystem Emulator (Provisional DevKit V1 Mapping)

| Function | Signal | Provisional GPIO | Notes |
| --- | --- | --- | --- |
| Telemetry Link to STM32 | `UART2_TX` / `UART2_RX` | `GPIO17` / `GPIO16` | 3.3 V TTL — connect common GND |
| Bench Fault Console | `UART0` (USB) | On-board CP2102/CH340 | Operator types simulated fault commands |
| Simulated Bus Status LED | `LED_STATUS` | `GPIO2` | Built-in LED on most DevKit boards |
| Optional Analog Pot (Fault Sim) | `ADC1_CH6` | `GPIO34` | Manual voltage-drop / drift knob |

## 4. Safety & Electrical Precautions for Bench Bring-Up

1. Verify **3.3 V logic compatibility** on every UART/I²C/SPI connection (do **not** feed 5 V into STM32 non-5V-tolerant or ESP32 pins).
2. Always keep a **hardware-only watchdog (`IWDG`)** enabled on the STM32 OBC independent of any AI advisory link.
3. During initial HIL integration, keep all recovery commands in **logged dry-run mode** (`DRY_RUN_RECOVERY = 1`) before connecting any real load-switching MOSFET or relay.
4. Use current-limited bench power supply (e.g., 3.3 V / 5 V, 500 mA limit) for first power-on smoke test.
5. Never claim flight qualification from benchtop STM32/ESP32 tests (thermal-vacuum, radiation, vibration, and EMC testing are outside grant scope).

## 5. Planned HIL Integration Steps (Months 3–5)

1. Flash `esp32_emulator` and confirm structured framed packets over USB serial.
2. Flash `stm32_obc` with `DRY_RUN_RECOVERY=1`, verify CRC-16 parsing and deterministic policy responses.
3. Connect ESP32 `UART2` ↔ STM32 `USART1` (with common ground) and stream packets to the Python host dashboard.
4. Measure packet latency, CRC error rate, STM32 SRAM/Flash usage, and recovery decision timing.
5. Run comparative bench fault-injection tests mirroring all 8 SIL fault scenarios.
