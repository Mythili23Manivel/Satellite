/**
 * @file fdir_policy.h
 * @brief Deterministic safety-constrained FDIR recovery policy interface for STM32 OBC.
 *
 * SAFETY RULE: AI/ML outputs are treated strictly as untrusted advisory flags.
 * Only this deterministic policy table may select a recovery action.
 */

#ifndef STM32_FDIR_POLICY_H
#define STM32_FDIR_POLICY_H

#include <stdint.h>
#include "../communication_protocol/packet_codec.h"

/* Enforce dry-run logging during initial laboratory bring-up */
#define DRY_RUN_RECOVERY 1

#define FDIR_PERSISTENCE_STEPS   3u
#define FDIR_MAX_RETRIES         2u
#define FDIR_COOLDOWN_STEPS      6u
#define FDIR_CRIT_VOLTAGE_MV     6250u

typedef enum {
    REC_ACTION_NONE = 0,
    REC_ACTION_SUBSYSTEM_RESET,
    REC_ACTION_COMM_REINIT,
    REC_ACTION_SENSOR_REINIT,
    REC_ACTION_CONFIG_RESTORE,
    REC_ACTION_SAFE_MODE
} FdirRecoveryAction;

typedef enum {
    SUB_NONE = 0,
    SUB_EPS,
    SUB_THERMAL,
    SUB_COMM,
    SUB_SENSOR_PAYLOAD,
    SUB_OBC
} FdirSubsystem;

typedef struct {
    uint8_t  consecutive_anomalies;
    uint8_t  retry_counts[6];
    uint32_t last_action_step[6];
    uint8_t  safe_mode_active;
} FdirPolicyState;

void fdir_policy_init(FdirPolicyState *state);

FdirRecoveryAction fdir_policy_evaluate(
    FdirPolicyState *state,
    uint32_t step,
    const CubeSatTelemetryFrame *frame,
    uint8_t ai_anomaly_flag,
    FdirSubsystem advisory_sub,
    uint8_t advisory_confidence_pct
);

const char *fdir_action_name(FdirRecoveryAction action);

#endif /* STM32_FDIR_POLICY_H */
