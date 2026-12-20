# ESP32 Subsystem Emulator Firmware Scaffold

> **Status**: Provisional Arduino/ESP32 sketch scaffold for Months 3–4 laboratory integration. **Not yet flashed or physically tested.**

## Purpose

Generates 1 Hz CubeSat subsystem telemetry packets over `UART2` (to STM32 OBC) and JSONL debug frames over USB `UART0`. Allows controlled bench fault injection via serial commands `f0`–`f8` without risking real satellite power hardware.

## Important Safety Note

Verify ESP32 DevKit GPIO pinout (`GPIO16`/`GPIO17` for `Serial2`) and 3.3 V logic levels before connecting to the STM32 OBC board.
