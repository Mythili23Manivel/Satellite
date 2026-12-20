# STM32 On-Board Computer (OBC) Firmware Scaffold

> **Status**: Provisional software scaffold for Months 3–4 hardware integration. **Not yet flashed or physically tested.**

## Files

- `fdir_policy.h` / `fdir_policy.c` — Pure ANSI C99 deterministic safety policy engine enforcing persistence, brownout guard, confidence threshold, cooldown, retry limit, and dry-run lock (`DRY_RUN_RECOVERY=1`).
- `main.c` — Superloop template demonstrating CRC-16-CCITT frame validation and policy invocation with board-specific HAL hooks clearly marked `TODO`.

## Planned CubeMX Configuration

1. Select exact STM32 board (e.g., Nucleo-F446RE or Nucleo-H743ZI).
2. Enable `USART1` (115200 bps, DMA RX) for ESP32 telemetry link.
3. Enable `USART2` (115200 bps) for ST-LINK PC logging console.
4. Enable `I2C1` (400 kHz) for local reference sensors.
5. Enable `IWDG` independent hardware watchdog.
6. Replace `hal_read_uart_frame()` stub in `main.c` with DMA ring-buffer reader.
