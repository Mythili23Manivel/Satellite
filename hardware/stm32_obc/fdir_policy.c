/**
 * @file fdir_policy.c
 * @brief Deterministic safety-constrained FDIR state machine for STM32 OBC.
 *
 * Pure ANSI C99 — compiles cleanly on host GCC for unit verification and
 * integrates directly into STM32CubeIDE / PlatformIO projects.
 */

#include "fdir_policy.h"
#include <string.h>

void fdir_policy_init(FdirPolicyState *state) {
    memset(state, 0, sizeof(*state));
}

const char *fdir_action_name(FdirRecoveryAction action) {
    switch (action) {
        case REC_ACTION_SUBSYSTEM_RESET: return "SUBSYSTEM_RESET";
        case REC_ACTION_COMM_REINIT:     return "COMM_REINIT";
        case REC_ACTION_SENSOR_REINIT:   return "SENSOR_REINIT";
        case REC_ACTION_CONFIG_RESTORE:  return "CONFIG_RESTORE";
        case REC_ACTION_SAFE_MODE:       return "SAFE_MODE";
        default:                         return "NONE";
    }
}

FdirRecoveryAction fdir_policy_evaluate(
    FdirPolicyState *state,
    uint32_t step,
    const CubeSatTelemetryFrame *frame,
    uint8_t ai_anomaly_flag,
    FdirSubsystem advisory_sub,
    uint8_t advisory_confidence_pct
) {
    if (state->safe_mode_active) {
        return REC_ACTION_NONE;
    }

    if (!ai_anomaly_flag) {
        state->consecutive_anomalies = 0u;
        return REC_ACTION_NONE;
    }

    if (state->consecutive_anomalies < 255u) {
        state->consecutive_anomalies++;
    }

    /* Gate 1: Persistence check */
    if (state->consecutive_anomalies < FDIR_PERSISTENCE_STEPS) {
        return REC_ACTION_NONE;
    }

    /* Gate 2: Direct hardware brownout guard */
    if (frame->bus_voltage_mv <= FDIR_CRIT_VOLTAGE_MV) {
        state->safe_mode_active = 1u;
        return REC_ACTION_SAFE_MODE;
    }

    /* Gate 3: Confidence threshold */
    if (advisory_sub == SUB_NONE || advisory_confidence_pct < 55u) {
        if (state->consecutive_anomalies >= (uint8_t)(FDIR_PERSISTENCE_STEPS * 3u)) {
            state->safe_mode_active = 1u;
            return REC_ACTION_SAFE_MODE;
        }
        return REC_ACTION_NONE;
    }

    uint8_t idx = (uint8_t)advisory_sub;
    if (idx > SUB_OBC) {
        return REC_ACTION_NONE;
    }

    /* Gate 4: Cooldown check */
    if (state->last_action_step[idx] > 0u &&
        (step - state->last_action_step[idx]) < FDIR_COOLDOWN_STEPS) {
        return REC_ACTION_NONE;
    }

    /* Gate 5: Retry limit escalation */
    if (state->retry_counts[idx] >= FDIR_MAX_RETRIES) {
        state->safe_mode_active = 1u;
        return REC_ACTION_SAFE_MODE;
    }

    /* Gate 6: Deterministic policy table */
    FdirRecoveryAction action = REC_ACTION_SAFE_MODE;
    switch (advisory_sub) {
        case SUB_EPS:
            action = (frame->bus_voltage_mv < 6800u)
                         ? REC_ACTION_SAFE_MODE
                         : REC_ACTION_SUBSYSTEM_RESET;
            break;
        case SUB_THERMAL:
            action = REC_ACTION_CONFIG_RESTORE;
            break;
        case SUB_COMM:
            action = REC_ACTION_COMM_REINIT;
            break;
        case SUB_SENSOR_PAYLOAD:
            action = REC_ACTION_SENSOR_REINIT;
            break;
        case SUB_OBC:
            action = (frame->mem_usage_pct > 72u)
                         ? REC_ACTION_CONFIG_RESTORE
                         : REC_ACTION_SUBSYSTEM_RESET;
            break;
        default:
            action = REC_ACTION_SAFE_MODE;
            break;
    }

    state->last_action_step[idx] = step;
    if (action == REC_ACTION_SAFE_MODE) {
        state->safe_mode_active = 1u;
    } else {
        state->retry_counts[idx]++;
    }

    return action;
}
