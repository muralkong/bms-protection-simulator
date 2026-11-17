#ifndef BMS_CORE_H
#define BMS_CORE_H
/* Educational host-verified core. A product requires system-level validation. */
#define BMS_CHANNELS 7
#define BMS_CHARGE_BLOCK 117u
#define BMS_DISCHARGE_BLOCK 122u
struct bms_config {
 double ov_trip, ov_release, uv_trip, uv_release;
 double charge_oc_trip, charge_oc_release, discharge_oc_trip, discharge_oc_release;
 double ot_trip, ot_release, communication_timeout, communication_release_age;
 double trip_delay, recovery_delay;
};
struct bms_sample { double time_s, max_cell_v, min_cell_v, current_a, temp_c; int heartbeat; };
struct bms_channel { int active; double trip_since, recovery_since; };
struct bms_state { struct bms_channel channel[BMS_CHANNELS]; double previous_time, last_heartbeat; };
struct bms_result { unsigned mask; int charge_enabled, discharge_enabled; double heartbeat_age_s; };
struct bms_config bms_default_config(void);
int bms_config_valid(const struct bms_config *c);
void bms_init(struct bms_state *s);
/* 0 = success; -1 = invalid timestamp/config. The previous state is retained on error. */
int bms_step(struct bms_state *s, const struct bms_config *c, const struct bms_sample *x, struct bms_result *r);
#endif
