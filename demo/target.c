#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>

static void vuln_stack_copy(const char *buf, size_t len) {
  if (len < 8) return;
  if (memcmp(buf, "MAGIC:", 6) != 0) return;

  /* Target A: stack overflow (strcpy into small buffer). */
  char small[8];
  strcpy(small, buf + 6); /* TARGET_A */

  if (small[0] == 'Z') {
    puts("A reached");
  }
}

static void vuln_off_by_one(const char *buf, size_t len) {
  if (len < 12) return;
  if (buf[0] != 'A' || buf[1] != 'F' || buf[2] != 'L') return;
  if ((unsigned char)buf[3] + (unsigned char)buf[4] != 0x90) return;

  /* Target B: off-by-one write (loop writes 9 bytes into 8). */
  char out[8];
  for (size_t i = 0; i <= 8; i++) {
    out[i] = buf[i + 5]; /* TARGET_B */
  }

  if (out[7] == '!') {
    puts("B reached");
  }
}

static void vuln_heap_overflow(const char *buf, size_t len) {
  if (len < 20) return;
  if (memcmp(buf, "HEAP:", 5) != 0) return;
  if (buf[5] != 'O' || buf[6] != 'K') return;
  if ((unsigned char)buf[7] < 16) return;

  /* Target C: heap overflow (memcpy larger than allocation). */
  char *p = (char *)malloc(8);
  if (!p) return;
  memcpy(p, buf + 8, (unsigned char)buf[7]); /* TARGET_C */
  if (p[0] == 'Q') {
    puts("C reached");
  }
  free(p);
}

static void checksum_gate(const char *buf, size_t len) {
  if (len < 6) return;
  unsigned int sum = 0;
  for (size_t i = 0; i < 6; i++) {
    sum += (unsigned char)buf[i];
  }
  if (sum == 420) {
    puts("gate open");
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

  checksum_gate(buf, len);
  vuln_stack_copy(buf, len);
  vuln_off_by_one(buf, len);
  vuln_heap_overflow(buf, len);

  if (len >= 3 && buf[0] == 'X' && buf[1] == 'Y' && buf[2] == 'Z') {
    puts("XYZ path");
  }

  return 0;
}
