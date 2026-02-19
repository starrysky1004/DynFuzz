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
  if (len < 2) return;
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
}

static void decoy_burn(const unsigned char *buf, size_t len, unsigned int rounds) {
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

static void decoy_branch(const unsigned char *buf, size_t len, unsigned int seed) {
  if (len == 0) return;
  unsigned int acc = seed ^ 0x9e3779b9u;
  unsigned int mode = (seed ^ buf[0]) & 0x03u;

  if (mode == 0) {
    for (unsigned int i = 0; i < 32; i++) {
      acc = (acc + buf[i % len]) ^ (acc >> 1);
    }
  } else if (mode == 1) {
    for (unsigned int i = 0; i < 32; i++) {
      acc = (acc * 33u) + buf[(i * 3u) % len];
    }
  } else if (mode == 2) {
    for (unsigned int i = 0; i < 32; i++) {
      acc ^= (unsigned int)(buf[(i * 5u) % len] << (i & 7u));
    }
  } else {
    for (unsigned int i = 0; i < 32; i++) {
      acc += (unsigned int)(buf[(i * 7u) % len] ^ 0x5au);
    }
  }

  if ((acc & 0xffu) == 0x7du) {
    volatile unsigned int sink = acc;
    (void)sink;
  }
}

static void decoy_0(const unsigned char *buf, size_t len) {
  if (len < 20) return;
  if (buf[6] != 'D' || buf[7] != '0') return;
  if ((buf[8] & 0x07) != 0x03) return;

  unsigned char n = (unsigned char)((buf[9] % 5) + 3); /* 3..7 */
  if (n > len - 10) n = (unsigned char)(len - 10);

  char d[8];
  for (unsigned int i = 0; i < n; i++) {
    d[i] = (char)buf[10 + (i % (len - 10))]; /* TARGET_D0 */
  }
  decoy_burn(buf + 10, len - 10, 2200u + ((unsigned int)buf[9] & 0x1ffu));
  decoy_branch(buf + 10, len - 10, (unsigned int)buf[8]);
  if (n > 6 && d[0] == 'X') {
    volatile char sink = d[1];
    (void)sink;
  }
}

static void decoy_1(const unsigned char *buf, size_t len) {
  if (len < 20) return;
  if (buf[6] != 'D' || buf[7] != '1') return;
  if (((unsigned char)buf[8] ^ (unsigned char)buf[9]) != 0x5a) return;

  unsigned char n = (unsigned char)((buf[10] % 5) + 3);
  if (n > len - 11) n = (unsigned char)(len - 11);

  char d[8];
  for (unsigned int i = 0; i < n; i++) {
    d[i] = (char)buf[11 + (i % (len - 11))]; /* TARGET_D1 */
  }
  decoy_burn(buf + 11, len - 11, 2200u + ((unsigned int)buf[10] & 0x1ffu));
  decoy_branch(buf + 11, len - 11, (unsigned int)buf[9]);
  if (n > 6 && d[1] == 'Y') {
    volatile char sink = d[2];
    (void)sink;
  }
}

static void decoy_2(const unsigned char *buf, size_t len) {
  if (len < 20) return;
  if (buf[6] != 'D' || buf[7] != '2') return;
  if ((unsigned char)(buf[8] + buf[9]) != 0x90) return;

  unsigned char n = (unsigned char)((buf[10] % 5) + 3);
  if (n > len - 11) n = (unsigned char)(len - 11);

  char d[8];
  for (unsigned int i = 0; i < n; i++) {
    d[i] = (char)buf[11 + (i % (len - 11))]; /* TARGET_D2 */
  }
  decoy_burn(buf + 11, len - 11, 2200u + ((unsigned int)buf[10] & 0x1ffu));
  decoy_branch(buf + 11, len - 11, (unsigned int)buf[8]);
  if (n > 6 && d[2] == 'Z') {
    volatile char sink = d[3];
    (void)sink;
  }
}

static void decoy_3(const unsigned char *buf, size_t len) {
  if (len < 20) return;
  if (buf[6] != 'D' || buf[7] != '3') return;
  if (buf[8] != 'K') return;

  unsigned char n = (unsigned char)((buf[9] % 5) + 3);
  if (n > len - 10) n = (unsigned char)(len - 10);

  char d[8];
  for (unsigned int i = 0; i < n; i++) {
    d[i] = (char)buf[10 + (i % (len - 10))]; /* TARGET_D3 */
  }
  decoy_burn(buf + 10, len - 10, 2200u + ((unsigned int)buf[9] & 0x1ffu));
  decoy_branch(buf + 10, len - 10, (unsigned int)buf[8]);
  if (n > 6 && d[3] == 'Q') {
    volatile char sink = d[4];
    (void)sink;
  }
}

static void decoy_4(const unsigned char *buf, size_t len) {
  if (len < 20) return;
  if (buf[6] != 'D' || buf[7] != '4') return;
  if ((unsigned char)(buf[8] | buf[9]) != 0x7f) return;

  unsigned char n = (unsigned char)((buf[10] % 5) + 3);
  if (n > len - 11) n = (unsigned char)(len - 11);

  char d[8];
  for (unsigned int i = 0; i < n; i++) {
    d[i] = (char)buf[11 + (i % (len - 11))]; /* TARGET_D4 */
  }
  decoy_burn(buf + 11, len - 11, 2200u + ((unsigned int)buf[10] & 0x1ffu));
  decoy_branch(buf + 11, len - 11, (unsigned int)buf[9]);
  if (n > 6 && d[4] == 'R') {
    volatile char sink = d[5];
    (void)sink;
  }
}

static void decoy_5(const unsigned char *buf, size_t len) {
  if (len < 20) return;
  if (buf[6] != 'D' || buf[7] != '5') return;
  if ((buf[8] & 0x0f) != 0x0a) return;
  if ((buf[9] & 0x0f) != 0x05) return;

  unsigned char n = (unsigned char)((buf[10] % 5) + 3);
  if (n > len - 11) n = (unsigned char)(len - 11);

  char d[8];
  for (unsigned int i = 0; i < n; i++) {
    d[i] = (char)buf[11 + (i % (len - 11))]; /* TARGET_D5 */
  }
  decoy_burn(buf + 11, len - 11, 2200u + ((unsigned int)buf[10] & 0x1ffu));
  decoy_branch(buf + 11, len - 11, (unsigned int)buf[9]);
  if (n > 6 && d[5] == 'S') {
    volatile char sink = d[6];
    (void)sink;
  }
}

static void decoy_6(const unsigned char *buf, size_t len) {
  if (len < 20) return;
  if (buf[6] != 'D' || buf[7] != '6') return;
  if ((buf[8] % 7) != 3) return;

  unsigned char n = (unsigned char)((buf[9] % 5) + 3);
  if (n > len - 10) n = (unsigned char)(len - 10);

  char d[8];
  for (unsigned int i = 0; i < n; i++) {
    d[i] = (char)buf[10 + (i % (len - 10))]; /* TARGET_D6 */
  }
  decoy_burn(buf + 10, len - 10, 2200u + ((unsigned int)buf[9] & 0x1ffu));
  decoy_branch(buf + 10, len - 10, (unsigned int)buf[8]);
  if (n > 6 && d[6] == 'T') {
    volatile char sink = d[7];
    (void)sink;
  }
}

static void decoy_7(const unsigned char *buf, size_t len) {
  if (len < 20) return;
  if (buf[6] != 'D' || buf[7] != '7') return;
  if ((unsigned char)(buf[8] + buf[9]) != 0x70) return;

  unsigned char n = (unsigned char)((buf[10] % 5) + 3);
  if (n > len - 11) n = (unsigned char)(len - 11);

  char d[8];
  for (unsigned int i = 0; i < n; i++) {
    d[i] = (char)buf[11 + (i % (len - 11))]; /* TARGET_D7 */
  }
  decoy_burn(buf + 11, len - 11, 2200u + ((unsigned int)buf[10] & 0x1ffu));
  decoy_branch(buf + 11, len - 11, (unsigned int)buf[8]);
  if (n > 6 && d[0] == 'U') {
    volatile char sink = d[1];
    (void)sink;
  }
}

static void decoy_8(const unsigned char *buf, size_t len) {
  if (len < 20) return;
  if (buf[6] != 'D' || buf[7] != '8') return;
  if (((unsigned char)buf[8] ^ (unsigned char)buf[9]) != 0x33) return;

  unsigned char n = (unsigned char)((buf[10] % 5) + 3);
  if (n > len - 11) n = (unsigned char)(len - 11);

  char d[8];
  for (unsigned int i = 0; i < n; i++) {
    d[i] = (char)buf[11 + (i % (len - 11))]; /* TARGET_D8 */
  }
  decoy_burn(buf + 11, len - 11, 2200u + ((unsigned int)buf[10] & 0x1ffu));
  decoy_branch(buf + 11, len - 11, (unsigned int)buf[9]);
  if (n > 6 && d[2] == 'V') {
    volatile char sink = d[3];
    (void)sink;
  }
}

static void decoy_9(const unsigned char *buf, size_t len) {
  if (len < 20) return;
  if (buf[6] != 'D' || buf[7] != '9') return;
  if (buf[8] != buf[9]) return;

  unsigned char n = (unsigned char)((buf[10] % 5) + 3);
  if (n > len - 11) n = (unsigned char)(len - 11);

  char d[8];
  for (unsigned int i = 0; i < n; i++) {
    d[i] = (char)buf[11 + (i % (len - 11))]; /* TARGET_D9 */
  }
  decoy_burn(buf + 11, len - 11, 2200u + ((unsigned int)buf[10] & 0x1ffu));
  decoy_branch(buf + 11, len - 11, (unsigned int)buf[9]);
  if (n > 6 && d[3] == 'W') {
    volatile char sink = d[4];
    (void)sink;
  }
}

static void easy_0(const unsigned char *buf, size_t len) {
  if (len < 20) return;
  if (buf[6] != 'A' || buf[7] != '0') return;
  if ((buf[8] & 0x0f) != 0x0a) return;

  unsigned char n = (unsigned char)((buf[9] % 6) + 7); /* 7..12 */
  if (n > len - 10) n = (unsigned char)(len - 10);

  char s[8];
  for (unsigned int i = 0; i < n; i++) {
    s[i] = (char)buf[10 + (i % (len - 10))]; /* TARGET_EA0 */
  }
  if (n > 8 && s[0] == 'a') crash_now("EA0");
  if (n > 9 && s[1] == 'b') crash_now("EA0B");
}

static void easy_1(const unsigned char *buf, size_t len) {
  if (len < 20) return;
  if (buf[6] != 'A' || buf[7] != '1') return;
  if ((unsigned char)(buf[8] + buf[9]) != 0xb0) return;

  unsigned char n = (unsigned char)((buf[10] % 6) + 7);
  if (n > len - 11) n = (unsigned char)(len - 11);

  char s[8];
  for (unsigned int i = 0; i < n; i++) {
    s[i] = (char)buf[11 + (i % (len - 11))]; /* TARGET_EA1 */
  }
  if (n > 8 && s[1] == 'c') crash_now("EA1");
  if (n > 9 && s[2] == 'd') crash_now("EA1D");
}

static void mid_0(const unsigned char *buf, size_t len) {
  if (len < 24) return;
  if (buf[6] != 'B' || buf[7] != '0') return;

  unsigned int sum = 0;
  for (unsigned int i = 8; i < 12; i++) {
    sum += buf[i];
  }
  if ((sum & 0xff) != 0x50) return;
  if ((buf[12] & 0x03) != 0x02) return;

  unsigned char n = (unsigned char)((buf[13] % 5) + 8); /* 8..12 */
  if (n > len - 14) n = (unsigned char)(len - 14);

  char m[9];
  for (unsigned int i = 0; i < n; i++) {
    m[i] = (char)buf[14 + (i % (len - 14))]; /* TARGET_MD0 */
  }
  if (n > 9 && m[0] == 'M' && m[1] == '0') crash_now("MD0");
  if (n > 10 && m[2] == 'X') crash_now("MD0X");
}

static void mid_1(const unsigned char *buf, size_t len) {
  if (len < 26) return;
  if (buf[6] != 'B' || buf[7] != '1') return;

  unsigned int h = tiny_hash(buf + 8, 6);
  if ((h & 0xff) != 0xa7) return;
  if (buf[14] != (unsigned char)(buf[15] ^ 0x5a)) return;

  unsigned char n = (unsigned char)((buf[16] % 5) + 8);
  if (n > len - 17) n = (unsigned char)(len - 17);

  char m[9];
  for (unsigned int i = 0; i < n; i++) {
    m[i] = (char)buf[17 + (i % (len - 17))]; /* TARGET_MD1 */
  }
  if (n > 9 && m[0] == '1' && m[1] == 'D') crash_now("MD1");
  if (n > 10 && m[2] == 'Y') crash_now("MD1Y");
}

static void mid_2(const unsigned char *buf, size_t len) {
  if (len < 26) return;
  if (buf[6] != 'B' || buf[7] != '2') return;
  if ((unsigned char)(buf[8] | buf[9]) != 0x7f) return;
  if ((unsigned char)(buf[10] + buf[11]) != 0x90) return;

  unsigned char n = (unsigned char)((buf[12] % 5) + 8);
  if (n > len - 13) n = (unsigned char)(len - 13);

  char m[9];
  for (unsigned int i = 0; i < n; i++) {
    m[i] = (char)buf[13 + (i % (len - 13))]; /* TARGET_MD2 */
  }
  if (n > 9 && m[0] == '2') crash_now("MD2");
  if (n > 10 && m[2] == 'Z') crash_now("MD2Z");
}

static void hard_0(const unsigned char *buf, size_t len) {
  if (len < 32) return;
  if (buf[6] != 'C' || buf[7] != '0') return;
  if (buf[8] != 'X' || buf[9] != 'Y') return;
  if (((buf[10] + buf[11]) & 0xff) != 0xc3) return;

  unsigned int h = tiny_hash(buf + 12, 8);
  if ((h % 97u) != 31u) return;

  unsigned char n = (unsigned char)((buf[20] % 6) + 8); /* 8..13 */
  if (n > len - 21) n = (unsigned char)(len - 21);

  char hbuf[8];
  for (unsigned int i = 0; i < n; i++) {
    hbuf[i] = (char)buf[21 + (i % (len - 21))]; /* TARGET_HD0 */
  }
  if (n > 9 && hbuf[0] == 'H' && hbuf[1] == '0') crash_now("HD0");
  if (n > 10 && hbuf[2] == 'Q') crash_now("HD0Q");
}

static void hard_1(const unsigned char *buf, size_t len) {
  if (len < 32) return;
  if (buf[6] != 'C' || buf[7] != '1') return;
  if (buf[8] != 'Q') return;
  if ((unsigned char)(buf[9] ^ buf[10]) != 0x3c) return;
  if ((unsigned char)(buf[11] + buf[12]) != 0xaa) return;

  unsigned int h = tiny_hash(buf + 13, 7);
  if ((h & 0x1ff) != 0x155) return;

  unsigned char n = (unsigned char)((buf[20] % 6) + 8);
  if (n > len - 21) n = (unsigned char)(len - 21);

  char hbuf[8];
  for (unsigned int i = 0; i < n; i++) {
    hbuf[i] = (char)buf[21 + (i % (len - 21))]; /* TARGET_HD1 */
  }
  if (n > 9 && hbuf[0] == 'H' && hbuf[1] == '1') crash_now("HD1");
  if (n > 10 && hbuf[3] == 'R') crash_now("HD1R");
}

static void hard_2(const unsigned char *buf, size_t len) {
  if (len < 34) return;
  if (buf[6] != 'C' || buf[7] != '2') return;
  if ((unsigned char)(buf[8] + buf[9]) != 0x9a) return;
  if ((unsigned char)(buf[10] | buf[11]) != 0x7e) return;

  unsigned int h = tiny_hash(buf + 12, 10);
  if ((h % 131u) != 17u) return;

  unsigned char n = (unsigned char)((buf[22] % 6) + 8);
  if (n > len - 23) n = (unsigned char)(len - 23);

  char hbuf[8];
  for (unsigned int i = 0; i < n; i++) {
    hbuf[i] = (char)buf[23 + (i % (len - 23))]; /* TARGET_HD2 */
  }
  if (n > 9 && hbuf[0] == 'H' && hbuf[2] == '2') crash_now("HD2");
  if (n > 10 && hbuf[4] == 'S') crash_now("HD2S");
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

  noise_paths(buf, len);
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
  easy_0(buf, len);
  easy_1(buf, len);
  mid_0(buf, len);
  mid_1(buf, len);
  mid_2(buf, len);
  hard_0(buf, len);
  hard_1(buf, len);
  hard_2(buf, len);

  return 0;
}
