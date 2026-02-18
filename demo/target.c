#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>

static int check_sum(const char *buf, size_t len, unsigned int target) {
  unsigned int sum = 0;
  size_t limit = len < 8 ? len : 8;
  for (size_t i = 0; i < limit; i++) {
    sum += (unsigned char)buf[i];
  }
  return sum == target;
}

static void vuln_stack_a(const char *buf, size_t len) {
  if (len < 12) return;
  if (memcmp(buf, "STACKA:", 7) != 0) return;
  if (!check_sum(buf, len, 500)) return;

  char small[8];
  memcpy(small, buf + 7, len - 7); /* TARGET_A */
  if (small[0] == 'Z') {
    puts("A reached");
  }
}

static void vuln_stack_b(const char *buf, size_t len) {
  if (len < 10) return;
  if (buf[0] != 'B' || buf[1] != 'B') return;
  if (buf[2] != ':' || buf[3] != '1') return;
  if ((unsigned char)buf[4] + (unsigned char)buf[5] != 0x90) return;

  char tiny[6];
  strcpy(tiny, buf + 4); /* TARGET_B */
  if (tiny[0] == 'Y') {
    puts("B reached");
  }
}

static void vuln_stack_c(const char *buf, size_t len) {
  if (len < 16) return;
  if (memcmp(buf, "STACKC:", 7) != 0) return;
  if (buf[7] < '0' || buf[7] > '9') return;

  unsigned int count = (unsigned int)(buf[7] - '0') + 8;
  char out[8];
  for (unsigned int i = 0; i < count; i++) {
    out[i] = buf[8 + (i % (len - 8))]; /* TARGET_C */
  }
  if (out[0] == 'Q') {
    puts("C reached");
  }
}

static void benign_path(const char *buf, size_t len) {
  if (len < 4) return;
  if (buf[0] == 'X' && buf[1] == 'Y' && buf[2] == 'Z') {
    puts("XYZ path");
  }
}

int main(int argc, char **argv) {
  if (argc < 2) return 0;

  FILE *f = fopen(argv[1], "rb");
  if (!f) return 0;

  char buf[1024];
  size_t len = fread(buf, 1, sizeof(buf), f);
  fclose(f);

  if (len == 0) return 0;

  vuln_stack_a(buf, len);
  vuln_stack_b(buf, len);
  vuln_stack_c(buf, len);
  benign_path(buf, len);

  return 0;
}
