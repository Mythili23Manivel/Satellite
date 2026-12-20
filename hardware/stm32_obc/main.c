/**
 * @file main.c
 * @brief Planned STM32 On-Board Computer (OBC) FDIR superloop scaffold.
 *
 * NOTE: Hardware peripheral initialization (HAL UART, I2C, IWDG, GPIO) must be
 * configured using STM32CubeMX for the exact selected MCU board revision.
 * This file has NOT been flashed or tested on physical STM32 hardware yet.
 */

#include <stdio.h>
#include <string.h>
#include "../communication_protocol/packet_codec.h"
#include "fdir_policy.h"

/* Board-specific HAL hooks (stubs until STM32 board revision is locked) */
static int hal_read_uart_frame(CubeSatTelemetryFrame *out_frame) {
    (void)out_frame;
    /* TODO (Month 3): Read 33-byte frame from USART1 DMA ring buffer */
    return 0;
}

static void hal_log_dry_run_action(uint32_t step, FdirRecoveryAction action) {
    printf("[DRY-RUN] step=%lu action=%s (no hardware command issued)\r\n",
           (unsigned long)step, fdir_action_name(action));
}

int main(void) {
    FdirPolicyState policy;
    fdir_policy_init(&policy);

    CubeSatTelemetryFrame frame;
    memset(&frame, 0, sizeof(frame));
    uint32_t step = 0u;

    /* TODO (Month 3): HAL_Init(), SystemClock_Config(), MX_USART1_UART_Init(), MX_IWDG_Init() */

    while (1) {
        if (hal_read_uart_frame(&frame)) {
            /* Validate framing markers and CRC-16-CCITT before processing */
            uint16_t expected_crc = cubesat_crc16_ccitt(
                ((const uint8_t *)&frame) + 2,
                sizeof(CubeSatTelemetryFrame) - 5
            );
            if (frame.sof != CUBESAT_SOF_MARKER ||
                frame.eof != CUBESAT_EOF_MARKER ||
                frame.crc16 != expected_crc) {
                continue; /* Drop corrupted packet safely */
            }

            /* Advisory AI input would arrive from ground/coprocessor link in HIL phase */
            uint8_t ai_anomaly_flag = (frame.flags & 0x01u) ? 1u : 0u;
            FdirRecoveryAction action = fdir_policy_evaluate(
                &policy, step, &frame, ai_anomaly_flag, SUB_NONE, 0u
            );

            if (action != REC_ACTION_NONE) {
#if DRY_RUN_RECOVERY
                hal_log_dry_run_action(step, action);
#else
                #error "Physical actuation disabled until bench safety review completes."
#endif
            }
            step++;
        }
        /* TODO (Month 3): HAL_IWDG_Refresh(&hiwdg); */
    }
}
