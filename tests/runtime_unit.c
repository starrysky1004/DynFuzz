/* Exercise internal runtime state using synthetic observations, without a target. */
#define AFL_LIB 1
/* The production Makefile supplies this path; this harness never uses QEMU. */
#define BIN_PATH "/unused"
#include "../afl-2.57b/afl-fuzz.c"
#include <assert.h>

static void check_weights(void) {
  num_targets = 2;
  init_dynamic_weight_state(&target_states[0], "toy.c:1", 100);
  struct dynamic_weight_state* state = &target_states[0];
  update_dynamic_weight(state);
  assert(state->dynamic_weight == 100.0);
  state->recent_executions = 10;
  state->recent_discoveries = 2;
  assert(calculate_efficiency_factor(state) == EFFICIENCY_MAX);
  state->initial_distance = state->prev_distance = state->last_avg_distance = 10;
  state->distance_history_pos = 1;
  state->distance_history[0] = 10;
  state->recent_discoveries = 0;
  state->distance_history_count = DISTANCE_HISTORY_SIZE - 1;
  update_dynamic_weight(state);
  double ordinary = state->dynamic_weight;
  state->distance_history_count++;
  update_dynamic_weight(state);
  assert(fabs(state->dynamic_weight - ordinary * STAGNATION_PENALTY) < 1e-9);
  mark_target_triggered(0);
  assert(state->success_factor == TRIGGERED_SUCCESS_FACTOR);
  assert(isfinite(state->dynamic_weight));
  state->static_weight = DECOY_WEIGHT_CUTOFF;
  assert(get_target_weight_scale(0) == DECOY_QUEUE_PENALTY);
}

static void check_attribution(void) {
  num_targets = 2;
  dynamic_weight_enabled = 1;
  trace_bits = ck_alloc(DYNFUZZ_SHM_SIZE);
  u64* stats = (u64*)(trace_bits + DYNFUZZ_TARGET_DIST_OFFSET);
  u8* hits = trace_bits + DYNFUZZ_TARGET_HIT_OFFSET;
  hits[0] = hits[1] = 1;
  stats[0] = 2; stats[1] = 1;
  stats[2] = 5; stats[3] = 1;
  target_states[0].static_weight = target_states[1].static_weight = 100;
  assert(select_trigger_target_on_crash() == 0);
  target_states[0].static_weight = DECOY_WEIGHT_CUTOFF;
  assert(select_trigger_target_on_crash() == 1);
  hits[0] = hits[1] = 0;
  assert(select_trigger_target_on_crash() == -1);
  ck_free(trace_bits);
}

static void check_logs(const char* directory) {
  struct rlimit limit = {64, 64};
  assert(setrlimit(RLIMIT_NOFILE, &limit) == 0);
  out_dir = (u8*)directory;
  num_targets = MAX_TARGETS;
  dynamic_weight_enabled = 1;
  for (u32 i = 0; i < num_targets; i++) {
    init_dynamic_weight_state(&target_states[i], "toy.c:1", 100);
    update_dynamic_weight(&target_states[i]);
  }
  start_time = get_cur_time() - 10000;
  init_weight_stats_log();
  log_weight_stats_all();
  close_weight_logs();
  for (u32 i = 0; i < num_targets; i++) {
    char filename[4096], line[1024];
    snprintf(filename, sizeof(filename), "%s/weight_plot/target_%u.csv", directory, i);
    FILE* stream = fopen(filename, "r");
    assert(stream != NULL);
    assert(fgets(line, sizeof(line), stream));
    assert(fgets(line, sizeof(line), stream));
    fclose(stream);
  }
}

int main(int argc, char** argv) {
  assert(argc >= 2);
  if (!strcmp(argv[1], "cooling")) {
    assert(argc == 3);
    printf("%llu\n", (unsigned long long)parse_cooling_seconds(argv[2]));
  } else if (!strcmp(argv[1], "logs")) {
    assert(argc == 3);
    check_logs(argv[2]);
  } else {
    check_weights();
    check_attribution();
  }
  return 0;
}
