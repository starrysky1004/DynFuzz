#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>

static void crash_now(const char *tag) {
  volatile int sink = tag[0];
  (void)sink;
  *(volatile int *)0 = 123;
}

static unsigned int tiny_hash(const unsigned char *buf, size_t len) {
  unsigned int h = 0x1234u;
  for (size_t i = 0; i < len; i++) {
    h = (h * 33u) ^ buf[i];
    h ^= (h >> 11);
  }
  return h;
}

static void noise_paths(const unsigned char *buf, size_t len) {
  if (len < 4) return;
  unsigned int v = (unsigned char)buf[0] * 3u + (unsigned char)buf[1];
  if (v & 1u) {
    if ((v % 7u) == 0) {
      volatile unsigned int x = v * 5u;
      (void)x;
    } else {
      volatile unsigned int y = v ^ 0x55u;
      (void)y;
    }
  } else {
    if ((v & 0x0fu) == 3u) {
      volatile unsigned int z = v + 17u;
      (void)z;
    }
  }
  if (len > 12 && (buf[2] ^ buf[3]) == 0x5a) {
    volatile unsigned int w = v + buf[2];
    (void)w;
  }
}

static void decoy_front(const unsigned char *buf, size_t len) {
  if (len < 12) return;
  if (buf[6] == 'D') {
    volatile unsigned int sink = buf[6]; /* TARGET_DF0 */
    (void)sink;
  }
  if ((buf[7] & 0x01u) == 0) {
    volatile unsigned int sink = buf[7]; /* TARGET_DF1 */
    (void)sink;
  }
  if (buf[8] == 'X' || buf[8] == 'Y') {
    volatile unsigned int sink = buf[8]; /* TARGET_DF2 */
    (void)sink;
  }
  if ((unsigned char)(buf[9] ^ buf[10]) == 0x5a) {
    volatile unsigned int sink = buf[9]; /* TARGET_DF3 */
    (void)sink;
  }
  if ((buf[11] & 0x0fu) == 0x0a) {
    volatile unsigned int sink = buf[11]; /* TARGET_DF4 */
    (void)sink;
  }
}

static void decoy_mix(const unsigned char *buf, size_t len) {
  if (len < 16) return;
  switch (buf[12] & 0x03u) {
    case 0: {
      volatile unsigned int sink = buf[12]; /* TARGET_DF5 */
      (void)sink;
      break;
    }
    case 1: {
      volatile unsigned int sink = buf[13]; /* TARGET_DF6 */
      (void)sink;
      break;
    }
    case 2: {
      volatile unsigned int sink = buf[14]; /* TARGET_DF7 */
      (void)sink;
      break;
    }
    default: {
      volatile unsigned int sink = buf[15]; /* TARGET_DF8 */
      (void)sink;
      break;
    }
  }
}

static void decoy_spin(const unsigned char *buf, size_t len, unsigned int rounds) {
  if (len == 0) return;
  unsigned int acc = 0x811c9dc5u;
  unsigned int idx = 0;
  for (unsigned int i = 0; i < rounds; i++) {
    idx = (idx + buf[(idx + i) % len] + i) % (unsigned int)len;
    acc = (acc * 16777619u) ^ buf[idx];
  }
  if (acc == 0xdeadbeefu) {
    volatile unsigned int sink = acc;
    (void)sink;
  }
}

static void decoy_0(const unsigned char *buf, size_t len) {
  if (len < 24) return;
  if (buf[6] != 'D' || buf[7] != '0') return;
  if ((buf[8] & 0x03) != 0x01) return;
  if ((unsigned char)(buf[9] ^ buf[10]) != 0x55) return;

  decoy_spin(buf + 9, len - 9, 200u + (buf[11] & 0x3fu));
  if ((buf[12] & 0x02u) != 0) {
    volatile unsigned int sink2 = buf[12]; /* TARGET_D0B */
    (void)sink2;
  }
  volatile unsigned int sink = tiny_hash(buf + 12, 6); /* TARGET_D0 */
  (void)sink;
}

static void decoy_1(const unsigned char *buf, size_t len) {
  if (len < 24) return;
  if (buf[6] != 'D' || buf[7] != '1') return;
  if ((unsigned char)(buf[8] + buf[9]) != 0xa0) return;
  if ((buf[10] & 0x0f) != 0x06) return;

  decoy_spin(buf + 10, len - 10, 220u + (buf[11] & 0x7fu));
  if ((buf[12] & 0x04u) != 0) {
    volatile unsigned int sink2 = buf[12]; /* TARGET_D1B */
    (void)sink2;
  }
  volatile unsigned int sink = tiny_hash(buf + 12, 5); /* TARGET_D1 */
  (void)sink;
}

static void decoy_2(const unsigned char *buf, size_t len) {
  if (len < 24) return;
  if (buf[6] != 'D' || buf[7] != '2') return;
  if ((unsigned char)(buf[8] | buf[9]) != 0x7f) return;
  if ((unsigned char)(buf[10] ^ buf[11]) != 0x33) return;

  decoy_spin(buf + 10, len - 10, 240u + (buf[12] & 0x7fu));
  if ((buf[13] & 0x01u) != 0) {
    volatile unsigned int sink2 = buf[13]; /* TARGET_D2B */
    (void)sink2;
  }
  volatile unsigned int sink = tiny_hash(buf + 13, 6); /* TARGET_D2 */
  (void)sink;
}

static void decoy_3(const unsigned char *buf, size_t len) {
  if (len < 24) return;
  if (buf[6] != 'D' || buf[7] != '3') return;
  if ((buf[8] & 0x0f) != 0x0b) return;
  if (buf[9] != buf[10]) return;

  decoy_spin(buf + 9, len - 9, 260u + (buf[11] & 0x3fu));
  if ((buf[12] & 0x08u) != 0) {
    volatile unsigned int sink2 = buf[12]; /* TARGET_D3B */
    (void)sink2;
  }
  volatile unsigned int sink = tiny_hash(buf + 12, 7); /* TARGET_D3 */
  (void)sink;
}

static void decoy_4(const unsigned char *buf, size_t len) {
  if (len < 24) return;
  if (buf[6] != 'D' || buf[7] != '4') return;
  if ((unsigned char)(buf[8] + buf[9] + buf[10]) != 0x90) return;
  if ((buf[11] & 0xf0) != 0xa0) return;

  decoy_spin(buf + 10, len - 10, 280u + (buf[12] & 0x3fu));
  if ((buf[13] & 0x02u) != 0) {
    volatile unsigned int sink2 = buf[13]; /* TARGET_D4B */
    (void)sink2;
  }
  volatile unsigned int sink = tiny_hash(buf + 13, 5); /* TARGET_D4 */
  (void)sink;
}

static void decoy_5(const unsigned char *buf, size_t len) {
  if (len < 24) return;
  if (buf[6] != 'D' || buf[7] != '5') return;
  if ((unsigned char)(buf[8] ^ buf[9]) != 0x5a) return;
  if ((unsigned char)(buf[10] + buf[11]) != 0xb0) return;

  decoy_spin(buf + 10, len - 10, 300u + (buf[12] & 0x3fu));
  if ((buf[13] & 0x10u) != 0) {
    volatile unsigned int sink2 = buf[13]; /* TARGET_D5B */
    (void)sink2;
  }
  volatile unsigned int sink = tiny_hash(buf + 13, 6); /* TARGET_D5 */
  (void)sink;
}

static void decoy_6(const unsigned char *buf, size_t len) {
  if (len < 24) return;
  if (buf[6] != 'D' || buf[7] != '6') return;
  if ((unsigned char)(buf[8] & buf[9]) != 0x20) return;
  if ((unsigned char)(buf[10] | buf[11]) != 0x7e) return;

  decoy_spin(buf + 10, len - 10, 320u + (buf[12] & 0x3fu));
  if ((buf[13] & 0x20u) != 0) {
    volatile unsigned int sink2 = buf[13]; /* TARGET_D6B */
    (void)sink2;
  }
  volatile unsigned int sink = tiny_hash(buf + 13, 6); /* TARGET_D6 */
  (void)sink;
}

static void decoy_7(const unsigned char *buf, size_t len) {
  if (len < 24) return;
  if (buf[6] != 'D' || buf[7] != '7') return;
  if ((unsigned char)(buf[8] + buf[9]) != 0x66) return;
  if ((unsigned char)(buf[10] ^ buf[11]) != 0x6a) return;

  decoy_spin(buf + 10, len - 10, 340u + (buf[12] & 0x3fu));
  if ((buf[13] & 0x01u) != 0) {
    volatile unsigned int sink2 = buf[13]; /* TARGET_D7B */
    (void)sink2;
  }
  volatile unsigned int sink = tiny_hash(buf + 13, 7); /* TARGET_D7 */
  (void)sink;
}

static void decoy_8(const unsigned char *buf, size_t len) {
  if (len < 22) return;
  if (buf[6] != 'D' || buf[7] != '8') return;
  if (buf[8] != 'X') return;
  if ((buf[9] & 0x07) != 0x03) return;

  decoy_spin(buf + 8, len - 8, 360u + (buf[10] & 0x3fu));
  if ((buf[11] & 0x04u) != 0) {
    volatile unsigned int sink2 = buf[11]; /* TARGET_D8B */
    (void)sink2;
  }
  volatile unsigned int sink = tiny_hash(buf + 11, 6); /* TARGET_D8 */
  (void)sink;
}

static void decoy_9(const unsigned char *buf, size_t len) {
  if (len < 22) return;
  if (buf[6] != 'D' || buf[7] != '9') return;
  if ((unsigned char)(buf[8] + buf[9]) != 0x80) return;
  if ((buf[10] & 0x0f) != 0x0d) return;

  decoy_spin(buf + 9, len - 9, 380u + (buf[11] & 0x3fu));
  if ((buf[12] & 0x08u) != 0) {
    volatile unsigned int sink2 = buf[12]; /* TARGET_D9B */
    (void)sink2;
  }
  volatile unsigned int sink = tiny_hash(buf + 12, 6); /* TARGET_D9 */
  (void)sink;
}

static void decoy_10(const unsigned char *buf, size_t len) {
  if (len < 20) return;
  if (buf[6] != 'E' || buf[7] != '0') return;
  if ((unsigned char)(buf[8] ^ buf[9]) != 0x2a) return;

  if ((buf[10] & 0x01u) == 0) {
    volatile unsigned int sink = buf[10]; /* TARGET_D10 */
    (void)sink;
  }
  if ((buf[11] & 0x08u) != 0) {
    volatile unsigned int sink = buf[11]; /* TARGET_D10B */
    (void)sink;
  }
}

static void decoy_11(const unsigned char *buf, size_t len) {
  if (len < 20) return;
  if (buf[6] != 'E' || buf[7] != '1') return;
  if ((unsigned char)(buf[8] + buf[9]) != 0x7f) return;

  if ((buf[10] & 0x02u) != 0) {
    volatile unsigned int sink = buf[10]; /* TARGET_D11 */
    (void)sink;
  }
  if ((buf[11] & 0x04u) != 0) {
    volatile unsigned int sink = buf[11]; /* TARGET_D11B */
    (void)sink;
  }
}

static void decoy_12(const unsigned char *buf, size_t len) {
  if (len < 20) return;
  if (buf[6] != 'E' || buf[7] != '2') return;
  if ((unsigned char)(buf[8] | buf[9]) != 0x7e) return;

  if ((buf[10] & 0x10u) != 0) {
    volatile unsigned int sink = buf[10]; /* TARGET_D12 */
    (void)sink;
  }
  if ((buf[11] & 0x20u) != 0) {
    volatile unsigned int sink = buf[11]; /* TARGET_D12B */
    (void)sink;
  }
}

static void decoy_13(const unsigned char *buf, size_t len) {
  if (len < 20) return;
  if (buf[6] != 'E' || buf[7] != '3') return;
  if ((unsigned char)(buf[8] + buf[9] + buf[10]) != 0x90) return;

  if ((buf[11] & 0x01u) != 0) {
    volatile unsigned int sink = buf[11]; /* TARGET_D13 */
    (void)sink;
  }
  if ((buf[12] & 0x02u) != 0) {
    volatile unsigned int sink = buf[12]; /* TARGET_D13B */
    (void)sink;
  }
}

__attribute__((noinline)) static void hit_r0(void) {
  volatile int x = 1; /* TARGET_R0 */
  if (x) crash_now("R0");
}

__attribute__((noinline)) static void hit_r1(void) {
  volatile int x = 1; /* TARGET_R1 */
  if (x) crash_now("R1");
}

__attribute__((noinline)) static void hit_r2(void) {
  volatile int x = 1; /* TARGET_R2 */
  if (x) crash_now("R2");
}

__attribute__((noinline)) static void hit_r3(void) {
  volatile int x = 1; /* TARGET_R3 */
  if (x) crash_now("R3");
}

__attribute__((noinline)) static void hit_r4(void) {
  volatile int x = 1; /* TARGET_R4 */
  if (x) crash_now("R4");
}

__attribute__((noinline)) static void hit_r5(void) {
  volatile int x = 1; /* TARGET_R5 */
  if (x) crash_now("R5");
}

__attribute__((noinline)) static void hit_r6(void) {
  volatile int x = 1; /* TARGET_R6 */
  if (x) crash_now("R6");
}

__attribute__((noinline)) static void hit_r7(void) {
  volatile int x = 1; /* TARGET_R7 */
  if (x) crash_now("R7");
}

__attribute__((noinline)) static void hit_r8(void) {
  volatile int x = 1; /* TARGET_R8 */
  if (x) crash_now("R8");
}

__attribute__((noinline)) static void hit_r9(void) {
  volatile int x = 1; /* TARGET_R9 */
  if (x) crash_now("R9");
}

__attribute__((noinline)) static void hit_r10(void) {
  volatile int x = 1; /* TARGET_R10 */
  if (x) crash_now("R10");
}

__attribute__((noinline)) static void hit_r11(void) {
  volatile int x = 1; /* TARGET_R11 */
  if (x) crash_now("R11");
}

static void real_0(const unsigned char *buf, size_t len) {
  if (len < 24) return;
  if (buf[6] != 'R' || buf[7] != '0') return;
  if ((unsigned char)(buf[8] ^ buf[9]) != 0x5a) return;
  if (buf[10] != 'E') return;
  if ((buf[11] & 0x0f) != 0x0a) return;

  if (buf[12] == '0' && buf[13] == 'X') hit_r0();
}

static void real_1(const unsigned char *buf, size_t len) {
  if (len < 24) return;
  if (buf[6] != 'R' || buf[7] != '1') return;
  if ((unsigned char)(buf[8] + buf[9] + buf[10]) != 0x90) return;
  if ((unsigned char)(buf[11] ^ buf[12]) != 0x3c) return;
  if (buf[13] != 'M') return;

  if (buf[14] == '1') hit_r1();
}

static void real_2(const unsigned char *buf, size_t len) {
  if (len < 28) return;
  if (buf[6] != 'R' || buf[7] != '2') return;
  if (memcmp(buf + 8, "CORE", 4) != 0) return;
  if ((unsigned char)(buf[12] + buf[13]) != 0xc3) return;

  unsigned int h = tiny_hash(buf + 14, 6);
  if ((h & 0xff) != 0x5a) return;

  if (buf[20] == '2') hit_r2();
}

static void real_3(const unsigned char *buf, size_t len) {
  if (len < 26) return;
  if (buf[6] != 'R' || buf[7] != '3') return;
  if ((unsigned char)(buf[8] | buf[9]) != 0x7f) return;
  if ((unsigned char)(buf[10] + buf[11]) != 0xaa) return;
  if ((unsigned char)(buf[12] ^ buf[13]) != 0x6b) return;

  if (buf[14] == '3') hit_r3();
}

static void real_4(const unsigned char *buf, size_t len) {
  if (len < 34) return;
  if (buf[6] != 'R' || buf[7] != '4') return;
  if (memcmp(buf + 8, "STACK", 5) != 0) return;
  if ((unsigned char)(buf[13] ^ buf[14]) != 0x6a) return;

  unsigned int h = tiny_hash(buf + 15, 8);
  if ((h & 0x7f) != 0x2d) return;

  if (buf[23] == '4') hit_r4();
}

static void real_5(const unsigned char *buf, size_t len) {
  if (len < 30) return;
  if (buf[6] != 'R' || buf[7] != '5') return;

  unsigned int sum = (unsigned int)buf[8] + buf[9] + buf[10] + buf[11];
  if ((sum & 0xff) != 0x10) return;
  if ((unsigned char)(buf[12] & buf[13]) != 0x20) return;
  if (memcmp(buf + 14, "RID", 3) != 0) return;

  if (buf[17] == '5') hit_r5();
}

static void real_6(const unsigned char *buf, size_t len) {
  if (len < 36) return;
  if (buf[6] != 'R' || buf[7] != '6') return;
  if (memcmp(buf + 8, "FINAL", 5) != 0) return;

  unsigned int h = tiny_hash(buf + 13, 10);
  if ((h % 131u) != 17u) return;
  if ((unsigned char)(buf[23] ^ buf[24]) != 0x5a) return;

  if (buf[25] == '6') hit_r6();
}

static void real_7(const unsigned char *buf, size_t len) {
  if (len < 38) return;
  if (buf[6] != 'R' || buf[7] != '7') return;
  if ((unsigned char)(buf[8] + buf[9]) != 0x99) return;
  if ((unsigned char)(buf[10] | buf[11]) != 0x7e) return;

  unsigned int h = tiny_hash(buf + 12, 12);
  if ((h & 0x1ff) != 0x155) return;

  if (buf[24] == '7') hit_r7();
}

static void real_8(const unsigned char *buf, size_t len) {
  if (len < 28) return;
  if (buf[6] != 'R' || buf[7] != '8') return;
  if (memcmp(buf + 8, "LOCK", 4) != 0) return;
  if ((unsigned char)(buf[12] + buf[13]) != 0x6b) return;

  unsigned int h = tiny_hash(buf + 14, 4);
  if ((h & 0x3f) != 0x1d) return;

  if (buf[18] == '8') hit_r8();
}

static void real_9(const unsigned char *buf, size_t len) {
  if (len < 28) return;
  if (buf[6] != 'R' || buf[7] != '9') return;
  if ((unsigned char)(buf[8] ^ buf[9]) != 0x5a) return;
  if ((unsigned char)(buf[10] + buf[11]) != 0x80) return;

  unsigned int h = tiny_hash(buf + 12, 6);
  if ((h % 29u) != 7u) return;

  if (buf[19] == '9') hit_r9();
}

static void real_10(const unsigned char *buf, size_t len) {
  if (len < 30) return;
  if (buf[6] != 'R' || buf[7] != 'A') return;
  if (memcmp(buf + 8, "SEED", 4) != 0) return;
  if ((unsigned char)(buf[12] + buf[13]) != 0x90) return;
  if ((buf[14] & 0x03u) != 0x02) return;

  if (buf[18] == 'A') hit_r10();
}

static void real_11(const unsigned char *buf, size_t len) {
  if (len < 32) return;
  if (buf[6] != 'R' || buf[7] != 'B') return;
  if (memcmp(buf + 8, "PATH", 4) != 0) return;
  if ((unsigned char)(buf[12] ^ buf[13]) != 0x6a) return;

  unsigned int h = tiny_hash(buf + 14, 8);
  if ((h % 97u) != 31u) return;

  if (buf[22] == 'B') hit_r11();
}

int main(int argc, char **argv) {
  if (argc < 2) return 0;

  FILE *f = fopen(argv[1], "rb");
  if (!f) return 0;

  unsigned char buf[4096];
  size_t len = fread(buf, 1, sizeof(buf), f);
  fclose(f);

  if (len < 16) return 0;
  if (memcmp(buf, "MAGIC:", 6) != 0) return 0;

  if (len > 12 && buf[6] == 'D') {
    volatile unsigned int sink = buf[6]; /* TARGET_DM0 */
    (void)sink;
  }
  if (len > 14 && (buf[7] & 0x01u) == 0) {
    volatile unsigned int sink = buf[7]; /* TARGET_DM1 */
    (void)sink;
  }
  if (len > 16 && (unsigned char)(buf[8] ^ buf[9]) == 0x5a) {
    volatile unsigned int sink = buf[8]; /* TARGET_DM2 */
    (void)sink;
  }
  if (len > 18 && (buf[10] & 0x0fu) == 0x0a) {
    volatile unsigned int sink = buf[10]; /* TARGET_DM3 */
    (void)sink;
  }

  static void path_spray(const unsigned char *buf, size_t len);
  path_spray(buf, len);

  noise_paths(buf, len);
  decoy_front(buf, len);
  decoy_mix(buf, len);
  decoy_0(buf, len);
  decoy_1(buf, len);
  decoy_2(buf, len);
  decoy_3(buf, len);
  decoy_4(buf, len);
  decoy_5(buf, len);
  decoy_6(buf, len);
  decoy_7(buf, len);
  decoy_8(buf, len);
  decoy_9(buf, len);
  decoy_10(buf, len);
  decoy_11(buf, len);
  decoy_12(buf, len);
  decoy_13(buf, len);
  real_0(buf, len);
  real_1(buf, len);
  real_2(buf, len);
  real_3(buf, len);
  real_4(buf, len);
  real_5(buf, len);
  real_6(buf, len);
  real_7(buf, len);
  real_8(buf, len);
  real_9(buf, len);
  real_10(buf, len);
  real_11(buf, len);

  return 0;
}

static void path_spray(const unsigned char *buf, size_t len) {
  if (len < 24) return;
  unsigned int acc = 0;

  switch (buf[18] & 0x3fu) {
    case 0x00: acc += 0x01u; break;
    case 0x01: acc += 0x02u; break;
    case 0x02: acc += 0x03u; break;
    case 0x03: acc += 0x04u; break;
    case 0x04: acc += 0x05u; break;
    case 0x05: acc += 0x06u; break;
    case 0x06: acc += 0x07u; break;
    case 0x07: acc += 0x08u; break;
    case 0x08: acc += 0x09u; break;
    case 0x09: acc += 0x0au; break;
    case 0x0a: acc += 0x0bu; break;
    case 0x0b: acc += 0x0cu; break;
    case 0x0c: acc += 0x0du; break;
    case 0x0d: acc += 0x0eu; break;
    case 0x0e: acc += 0x0fu; break;
    case 0x0f: acc += 0x10u; break;
    case 0x10: acc += 0x11u; break;
    case 0x11: acc += 0x12u; break;
    case 0x12: acc += 0x13u; break;
    case 0x13: acc += 0x14u; break;
    case 0x14: acc += 0x15u; break;
    case 0x15: acc += 0x16u; break;
    case 0x16: acc += 0x17u; break;
    case 0x17: acc += 0x18u; break;
    case 0x18: acc += 0x19u; break;
    case 0x19: acc += 0x1au; break;
    case 0x1a: acc += 0x1bu; break;
    case 0x1b: acc += 0x1cu; break;
    case 0x1c: acc += 0x1du; break;
    case 0x1d: acc += 0x1eu; break;
    case 0x1e: acc += 0x1fu; break;
    case 0x1f: acc += 0x20u; break;
    case 0x20: acc += 0x21u; break;
    case 0x21: acc += 0x22u; break;
    case 0x22: acc += 0x23u; break;
    case 0x23: acc += 0x24u; break;
    case 0x24: acc += 0x25u; break;
    case 0x25: acc += 0x26u; break;
    case 0x26: acc += 0x27u; break;
    case 0x27: acc += 0x28u; break;
    case 0x28: acc += 0x29u; break;
    case 0x29: acc += 0x2au; break;
    case 0x2a: acc += 0x2bu; break;
    case 0x2b: acc += 0x2cu; break;
    case 0x2c: acc += 0x2du; break;
    case 0x2d: acc += 0x2eu; break;
    case 0x2e: acc += 0x2fu; break;
    case 0x2f: acc += 0x30u; break;
    case 0x30: acc += 0x31u; break;
    case 0x31: acc += 0x32u; break;
    case 0x32: acc += 0x33u; break;
    case 0x33: acc += 0x34u; break;
    case 0x34: acc += 0x35u; break;
    case 0x35: acc += 0x36u; break;
    case 0x36: acc += 0x37u; break;
    case 0x37: acc += 0x38u; break;
    case 0x38: acc += 0x39u; break;
    case 0x39: acc += 0x3au; break;
    case 0x3a: acc += 0x3bu; break;
    case 0x3b: acc += 0x3cu; break;
    case 0x3c: acc += 0x3du; break;
    case 0x3d: acc += 0x3eu; break;
    case 0x3e: acc += 0x3fu; break;
    case 0x3f: acc += 0x40u; break;
  }

  switch (buf[19] & 0x3fu) {
    case 0x00: acc ^= 0x01u; break;
    case 0x01: acc ^= 0x04u; break;
    case 0x02: acc ^= 0x07u; break;
    case 0x03: acc ^= 0x0au; break;
    case 0x04: acc ^= 0x0du; break;
    case 0x05: acc ^= 0x10u; break;
    case 0x06: acc ^= 0x13u; break;
    case 0x07: acc ^= 0x16u; break;
    case 0x08: acc ^= 0x19u; break;
    case 0x09: acc ^= 0x1cu; break;
    case 0x0a: acc ^= 0x1fu; break;
    case 0x0b: acc ^= 0x22u; break;
    case 0x0c: acc ^= 0x25u; break;
    case 0x0d: acc ^= 0x28u; break;
    case 0x0e: acc ^= 0x2bu; break;
    case 0x0f: acc ^= 0x2eu; break;
    case 0x10: acc ^= 0x31u; break;
    case 0x11: acc ^= 0x34u; break;
    case 0x12: acc ^= 0x37u; break;
    case 0x13: acc ^= 0x3au; break;
    case 0x14: acc ^= 0x3du; break;
    case 0x15: acc ^= 0x40u; break;
    case 0x16: acc ^= 0x43u; break;
    case 0x17: acc ^= 0x46u; break;
    case 0x18: acc ^= 0x49u; break;
    case 0x19: acc ^= 0x4cu; break;
    case 0x1a: acc ^= 0x4fu; break;
    case 0x1b: acc ^= 0x52u; break;
    case 0x1c: acc ^= 0x55u; break;
    case 0x1d: acc ^= 0x58u; break;
    case 0x1e: acc ^= 0x5bu; break;
    case 0x1f: acc ^= 0x5eu; break;
    case 0x20: acc ^= 0x61u; break;
    case 0x21: acc ^= 0x64u; break;
    case 0x22: acc ^= 0x67u; break;
    case 0x23: acc ^= 0x6au; break;
    case 0x24: acc ^= 0x6du; break;
    case 0x25: acc ^= 0x70u; break;
    case 0x26: acc ^= 0x73u; break;
    case 0x27: acc ^= 0x76u; break;
    case 0x28: acc ^= 0x79u; break;
    case 0x29: acc ^= 0x7cu; break;
    case 0x2a: acc ^= 0x7fu; break;
    case 0x2b: acc ^= 0x82u; break;
    case 0x2c: acc ^= 0x85u; break;
    case 0x2d: acc ^= 0x88u; break;
    case 0x2e: acc ^= 0x8bu; break;
    case 0x2f: acc ^= 0x8eu; break;
    case 0x30: acc ^= 0x91u; break;
    case 0x31: acc ^= 0x94u; break;
    case 0x32: acc ^= 0x97u; break;
    case 0x33: acc ^= 0x9au; break;
    case 0x34: acc ^= 0x9du; break;
    case 0x35: acc ^= 0xa0u; break;
    case 0x36: acc ^= 0xa3u; break;
    case 0x37: acc ^= 0xa6u; break;
    case 0x38: acc ^= 0xa9u; break;
    case 0x39: acc ^= 0xacu; break;
    case 0x3a: acc ^= 0xafu; break;
    case 0x3b: acc ^= 0xb2u; break;
    case 0x3c: acc ^= 0xb5u; break;
    case 0x3d: acc ^= 0xb8u; break;
    case 0x3e: acc ^= 0xbbu; break;
    case 0x3f: acc ^= 0xbeu; break;
  }

  switch (buf[20] & 0x3fu) {
    case 0x00: acc += 0x07u; break;
    case 0x01: acc += 0x0cu; break;
    case 0x02: acc += 0x11u; break;
    case 0x03: acc += 0x16u; break;
    case 0x04: acc += 0x1bu; break;
    case 0x05: acc += 0x20u; break;
    case 0x06: acc += 0x25u; break;
    case 0x07: acc += 0x2au; break;
    case 0x08: acc += 0x2fu; break;
    case 0x09: acc += 0x34u; break;
    case 0x0a: acc += 0x39u; break;
    case 0x0b: acc += 0x3eu; break;
    case 0x0c: acc += 0x43u; break;
    case 0x0d: acc += 0x48u; break;
    case 0x0e: acc += 0x4du; break;
    case 0x0f: acc += 0x52u; break;
    case 0x10: acc += 0x57u; break;
    case 0x11: acc += 0x5cu; break;
    case 0x12: acc += 0x61u; break;
    case 0x13: acc += 0x66u; break;
    case 0x14: acc += 0x6bu; break;
    case 0x15: acc += 0x70u; break;
    case 0x16: acc += 0x75u; break;
    case 0x17: acc += 0x7au; break;
    case 0x18: acc += 0x7fu; break;
    case 0x19: acc += 0x84u; break;
    case 0x1a: acc += 0x89u; break;
    case 0x1b: acc += 0x8eu; break;
    case 0x1c: acc += 0x93u; break;
    case 0x1d: acc += 0x98u; break;
    case 0x1e: acc += 0x9du; break;
    case 0x1f: acc += 0xa2u; break;
    case 0x20: acc += 0xa7u; break;
    case 0x21: acc += 0xacu; break;
    case 0x22: acc += 0xb1u; break;
    case 0x23: acc += 0xb6u; break;
    case 0x24: acc += 0xbbu; break;
    case 0x25: acc += 0xc0u; break;
    case 0x26: acc += 0xc5u; break;
    case 0x27: acc += 0xcau; break;
    case 0x28: acc += 0xcfu; break;
    case 0x29: acc += 0xd4u; break;
    case 0x2a: acc += 0xd9u; break;
    case 0x2b: acc += 0xdeu; break;
    case 0x2c: acc += 0xe3u; break;
    case 0x2d: acc += 0xe8u; break;
    case 0x2e: acc += 0xedu; break;
    case 0x2f: acc += 0xf2u; break;
    case 0x30: acc += 0xf7u; break;
    case 0x31: acc += 0xfcu; break;
    case 0x32: acc += 0x01u; break;
    case 0x33: acc += 0x06u; break;
    case 0x34: acc += 0x0bu; break;
    case 0x35: acc += 0x10u; break;
    case 0x36: acc += 0x15u; break;
    case 0x37: acc += 0x1au; break;
    case 0x38: acc += 0x1fu; break;
    case 0x39: acc += 0x24u; break;
    case 0x3a: acc += 0x29u; break;
    case 0x3b: acc += 0x2eu; break;
    case 0x3c: acc += 0x33u; break;
    case 0x3d: acc += 0x38u; break;
    case 0x3e: acc += 0x3du; break;
    case 0x3f: acc += 0x42u; break;
  }

  switch (buf[21] & 0x3fu) {
    case 0x00: acc ^= 0x21u; break;
    case 0x01: acc ^= 0x28u; break;
    case 0x02: acc ^= 0x2fu; break;
    case 0x03: acc ^= 0x36u; break;
    case 0x04: acc ^= 0x3du; break;
    case 0x05: acc ^= 0x44u; break;
    case 0x06: acc ^= 0x4bu; break;
    case 0x07: acc ^= 0x52u; break;
    case 0x08: acc ^= 0x59u; break;
    case 0x09: acc ^= 0x60u; break;
    case 0x0a: acc ^= 0x67u; break;
    case 0x0b: acc ^= 0x6eu; break;
    case 0x0c: acc ^= 0x75u; break;
    case 0x0d: acc ^= 0x7cu; break;
    case 0x0e: acc ^= 0x83u; break;
    case 0x0f: acc ^= 0x8au; break;
    case 0x10: acc ^= 0x91u; break;
    case 0x11: acc ^= 0x98u; break;
    case 0x12: acc ^= 0x9fu; break;
    case 0x13: acc ^= 0xa6u; break;
    case 0x14: acc ^= 0xadu; break;
    case 0x15: acc ^= 0xb4u; break;
    case 0x16: acc ^= 0xbbu; break;
    case 0x17: acc ^= 0xc2u; break;
    case 0x18: acc ^= 0xc9u; break;
    case 0x19: acc ^= 0xd0u; break;
    case 0x1a: acc ^= 0xd7u; break;
    case 0x1b: acc ^= 0xdeu; break;
    case 0x1c: acc ^= 0xe5u; break;
    case 0x1d: acc ^= 0xecu; break;
    case 0x1e: acc ^= 0xf3u; break;
    case 0x1f: acc ^= 0xfau; break;
    case 0x20: acc ^= 0x01u; break;
    case 0x21: acc ^= 0x08u; break;
    case 0x22: acc ^= 0x0fu; break;
    case 0x23: acc ^= 0x16u; break;
    case 0x24: acc ^= 0x1du; break;
    case 0x25: acc ^= 0x24u; break;
    case 0x26: acc ^= 0x2bu; break;
    case 0x27: acc ^= 0x32u; break;
    case 0x28: acc ^= 0x39u; break;
    case 0x29: acc ^= 0x40u; break;
    case 0x2a: acc ^= 0x47u; break;
    case 0x2b: acc ^= 0x4eu; break;
    case 0x2c: acc ^= 0x55u; break;
    case 0x2d: acc ^= 0x5cu; break;
    case 0x2e: acc ^= 0x63u; break;
    case 0x2f: acc ^= 0x6au; break;
    case 0x30: acc ^= 0x71u; break;
    case 0x31: acc ^= 0x78u; break;
    case 0x32: acc ^= 0x7fu; break;
    case 0x33: acc ^= 0x86u; break;
    case 0x34: acc ^= 0x8du; break;
    case 0x35: acc ^= 0x94u; break;
    case 0x36: acc ^= 0x9bu; break;
    case 0x37: acc ^= 0xa2u; break;
    case 0x38: acc ^= 0xa9u; break;
    case 0x39: acc ^= 0xb0u; break;
    case 0x3a: acc ^= 0xb7u; break;
    case 0x3b: acc ^= 0xbeu; break;
    case 0x3c: acc ^= 0xc5u; break;
    case 0x3d: acc ^= 0xccu; break;
    case 0x3e: acc ^= 0xd3u; break;
    case 0x3f: acc ^= 0xdau; break;
  }

  switch (buf[22] & 0x3fu) {
    case 0x00: acc += 0x13u; break;
    case 0x01: acc += 0x1cu; break;
    case 0x02: acc += 0x25u; break;
    case 0x03: acc += 0x2eu; break;
    case 0x04: acc += 0x37u; break;
    case 0x05: acc += 0x40u; break;
    case 0x06: acc += 0x49u; break;
    case 0x07: acc += 0x52u; break;
    case 0x08: acc += 0x5bu; break;
    case 0x09: acc += 0x64u; break;
    case 0x0a: acc += 0x6du; break;
    case 0x0b: acc += 0x76u; break;
    case 0x0c: acc += 0x7fu; break;
    case 0x0d: acc += 0x88u; break;
    case 0x0e: acc += 0x91u; break;
    case 0x0f: acc += 0x9au; break;
    case 0x10: acc += 0xa3u; break;
    case 0x11: acc += 0xacu; break;
    case 0x12: acc += 0xb5u; break;
    case 0x13: acc += 0xbeu; break;
    case 0x14: acc += 0xc7u; break;
    case 0x15: acc += 0xd0u; break;
    case 0x16: acc += 0xd9u; break;
    case 0x17: acc += 0xe2u; break;
    case 0x18: acc += 0xebu; break;
    case 0x19: acc += 0xf4u; break;
    case 0x1a: acc += 0xfdu; break;
    case 0x1b: acc += 0x06u; break;
    case 0x1c: acc += 0x0fu; break;
    case 0x1d: acc += 0x18u; break;
    case 0x1e: acc += 0x21u; break;
    case 0x1f: acc += 0x2au; break;
    case 0x20: acc += 0x33u; break;
    case 0x21: acc += 0x3cu; break;
    case 0x22: acc += 0x45u; break;
    case 0x23: acc += 0x4eu; break;
    case 0x24: acc += 0x57u; break;
    case 0x25: acc += 0x60u; break;
    case 0x26: acc += 0x69u; break;
    case 0x27: acc += 0x72u; break;
    case 0x28: acc += 0x7bu; break;
    case 0x29: acc += 0x84u; break;
    case 0x2a: acc += 0x8du; break;
    case 0x2b: acc += 0x96u; break;
    case 0x2c: acc += 0x9fu; break;
    case 0x2d: acc += 0xa8u; break;
    case 0x2e: acc += 0xb1u; break;
    case 0x2f: acc += 0xbau; break;
    case 0x30: acc += 0xc3u; break;
    case 0x31: acc += 0xccu; break;
    case 0x32: acc += 0xd5u; break;
    case 0x33: acc += 0xdeu; break;
    case 0x34: acc += 0xe7u; break;
    case 0x35: acc += 0xf0u; break;
    case 0x36: acc += 0xf9u; break;
    case 0x37: acc += 0x02u; break;
    case 0x38: acc += 0x0bu; break;
    case 0x39: acc += 0x14u; break;
    case 0x3a: acc += 0x1du; break;
    case 0x3b: acc += 0x26u; break;
    case 0x3c: acc += 0x2fu; break;
    case 0x3d: acc += 0x38u; break;
    case 0x3e: acc += 0x41u; break;
    case 0x3f: acc += 0x4au; break;
  }

  switch (buf[23] & 0x3fu) {
    case 0x00: acc ^= 0x5du; break;
    case 0x01: acc ^= 0x68u; break;
    case 0x02: acc ^= 0x73u; break;
    case 0x03: acc ^= 0x7eu; break;
    case 0x04: acc ^= 0x89u; break;
    case 0x05: acc ^= 0x94u; break;
    case 0x06: acc ^= 0x9fu; break;
    case 0x07: acc ^= 0xaau; break;
    case 0x08: acc ^= 0xb5u; break;
    case 0x09: acc ^= 0xc0u; break;
    case 0x0a: acc ^= 0xcbu; break;
    case 0x0b: acc ^= 0xd6u; break;
    case 0x0c: acc ^= 0xe1u; break;
    case 0x0d: acc ^= 0xecu; break;
    case 0x0e: acc ^= 0xf7u; break;
    case 0x0f: acc ^= 0x02u; break;
    case 0x10: acc ^= 0x0du; break;
    case 0x11: acc ^= 0x18u; break;
    case 0x12: acc ^= 0x23u; break;
    case 0x13: acc ^= 0x2eu; break;
    case 0x14: acc ^= 0x39u; break;
    case 0x15: acc ^= 0x44u; break;
    case 0x16: acc ^= 0x4fu; break;
    case 0x17: acc ^= 0x5au; break;
    case 0x18: acc ^= 0x65u; break;
    case 0x19: acc ^= 0x70u; break;
    case 0x1a: acc ^= 0x7bu; break;
    case 0x1b: acc ^= 0x86u; break;
    case 0x1c: acc ^= 0x91u; break;
    case 0x1d: acc ^= 0x9cu; break;
    case 0x1e: acc ^= 0xa7u; break;
    case 0x1f: acc ^= 0xb2u; break;
    case 0x20: acc ^= 0xbdu; break;
    case 0x21: acc ^= 0xc8u; break;
    case 0x22: acc ^= 0xd3u; break;
    case 0x23: acc ^= 0xdeu; break;
    case 0x24: acc ^= 0xe9u; break;
    case 0x25: acc ^= 0xf4u; break;
    case 0x26: acc ^= 0xffu; break;
    case 0x27: acc ^= 0x0au; break;
    case 0x28: acc ^= 0x15u; break;
    case 0x29: acc ^= 0x20u; break;
    case 0x2a: acc ^= 0x2bu; break;
    case 0x2b: acc ^= 0x36u; break;
    case 0x2c: acc ^= 0x41u; break;
    case 0x2d: acc ^= 0x4cu; break;
    case 0x2e: acc ^= 0x57u; break;
    case 0x2f: acc ^= 0x62u; break;
    case 0x30: acc ^= 0x6du; break;
    case 0x31: acc ^= 0x78u; break;
    case 0x32: acc ^= 0x83u; break;
    case 0x33: acc ^= 0x8eu; break;
    case 0x34: acc ^= 0x99u; break;
    case 0x35: acc ^= 0xa4u; break;
    case 0x36: acc ^= 0xafu; break;
    case 0x37: acc ^= 0xbau; break;
    case 0x38: acc ^= 0xc5u; break;
    case 0x39: acc ^= 0xd0u; break;
    case 0x3a: acc ^= 0xdbu; break;
    case 0x3b: acc ^= 0xe6u; break;
    case 0x3c: acc ^= 0xf1u; break;
    case 0x3d: acc ^= 0xfcu; break;
    case 0x3e: acc ^= 0x07u; break;
    case 0x3f: acc ^= 0x12u; break;
  }

  if ((acc & 0xffu) == 0x5au) {
    volatile unsigned int sink = acc;
    (void)sink;
  }
}
