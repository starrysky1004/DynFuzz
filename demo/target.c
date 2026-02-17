#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static void hit_a(const char *buf, size_t len) {
  if (len >= 4 &&
      buf[0] == 'A' && buf[1] == 'F' && buf[2] == 'L' && buf[3] == '1') {
    volatile int x = 0;
    x += 1; /* TARGET_A */
  }
}

static void hit_b(const char *buf, size_t len) {
  if (len >= 4 &&
      buf[0] == 'A' && buf[1] == 'F' && buf[2] == 'L' && buf[3] == '2') {
    volatile int y = 0;
    y += 2; /* TARGET_B */
  }
}

static void maybe_crash(const char *buf, size_t len) {
  if (len >= 5 && memcmp(buf, "CRASH", 5) == 0) {
    volatile int *p = (int *)0;
    *p = 123;
  }
}

int main(int argc, char **argv) {
  if (argc < 2) {
    return 0;
  }

  FILE *f = fopen(argv[1], "rb");
  if (!f) {
    return 0;
  }

  char buf[1024];
  size_t len = fread(buf, 1, sizeof(buf), f);
  fclose(f);

  if (len == 0) {
    return 0;
  }

  hit_a(buf, len);
  hit_b(buf, len);
  maybe_crash(buf, len);

  if (len >= 3 && buf[0] == 'X' && buf[1] == 'Y' && buf[2] == 'Z') {
    puts("XYZ path");
  }

  return 0;
}
