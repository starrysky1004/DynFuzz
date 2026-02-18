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

static void easy_0(const unsigned char *buf, size_t len) {
  if (len < 14) return;
  if (memcmp(buf, "EA0:", 4) != 0) return;
  if ((buf[4] & 0x0f) != 0x0a) return;

  unsigned char n = (unsigned char)((buf[5] % 6) + 7); /* 7..12 */
  if (n > len - 6) n = (unsigned char)(len - 6);

  char s[8];
  for (unsigned int i = 0; i < n; i++) {
    s[i] = (char)buf[6 + (i % (len - 6))]; /* TARGET_EA0 */
  }
  if (n > 8 && s[0] == 'a') crash_now("EA0");
}

static void easy_1(const unsigned char *buf, size_t len) {
  if (len < 14) return;
  if (memcmp(buf, "EA1:", 4) != 0) return;
  if ((unsigned char)(buf[4] + buf[5]) != 0xb0) return;

  unsigned char n = (unsigned char)((buf[6] % 6) + 7);
  if (n > len - 6) n = (unsigned char)(len - 6);

  char s[8];
  for (unsigned int i = 0; i < n; i++) {
    s[i] = (char)buf[6 + (i % (len - 6))]; /* TARGET_EA1 */
  }
  if (n > 8 && s[1] == 'b') crash_now("EA1");
}

static void easy_2(const unsigned char *buf, size_t len) {
  if (len < 14) return;
  if (memcmp(buf, "EA2:", 4) != 0) return;
  if ((unsigned char)(buf[4] ^ buf[5]) != 0x5a) return;

  unsigned char n = (unsigned char)((buf[6] % 6) + 7);
  if (n > len - 6) n = (unsigned char)(len - 6);

  char s[8];
  for (unsigned int i = 0; i < n; i++) {
    s[i] = (char)buf[6 + (i % (len - 6))]; /* TARGET_EA2 */
  }
  if (n > 8 && s[2] == 'c') crash_now("EA2");
}

static void mid_0(const unsigned char *buf, size_t len) {
  if (len < 20) return;
  if (memcmp(buf, "MD0:", 4) != 0) return;

  unsigned int sum = 0;
  for (unsigned int i = 4; i < 8; i++) {
    sum += buf[i];
  }
  if ((sum & 0xff) != 0x50) return;
  if ((buf[8] & 0x03) != 0x02) return;

  unsigned char n = (unsigned char)((buf[9] % 5) + 8); /* 8..12 */
  if (n > len - 10) n = (unsigned char)(len - 10);

  char m[9];
  for (unsigned int i = 0; i < n; i++) {
    m[i] = (char)buf[10 + (i % (len - 10))]; /* TARGET_MD0 */
  }
  if (n > 9 && m[0] == 'M' && m[1] == '0') crash_now("MD0");
}

static void mid_1(const unsigned char *buf, size_t len) {
  if (len < 22) return;
  if (memcmp(buf, "MD1:", 4) != 0) return;

  unsigned int h = tiny_hash(buf + 4, 6);
  if ((h & 0xff) != 0xa7) return;
  if (buf[10] != (unsigned char)(buf[11] ^ 0x5a)) return;

  unsigned char n = (unsigned char)((buf[12] % 5) + 8);
  if (n > len - 13) n = (unsigned char)(len - 13);

  char m[9];
  for (unsigned int i = 0; i < n; i++) {
    m[i] = (char)buf[13 + (i % (len - 13))]; /* TARGET_MD1 */
  }
  if (n > 9 && m[0] == '1' && m[1] == 'D') crash_now("MD1");
}

static void mid_2(const unsigned char *buf, size_t len) {
  if (len < 22) return;
  if (memcmp(buf, "MD2:", 4) != 0) return;
  if ((unsigned char)(buf[4] | buf[5]) != 0x7f) return;
  if ((unsigned char)(buf[6] + buf[7]) != 0x90) return;

  unsigned char n = (unsigned char)((buf[8] % 5) + 8);
  if (n > len - 9) n = (unsigned char)(len - 9);

  char m[9];
  for (unsigned int i = 0; i < n; i++) {
    m[i] = (char)buf[9 + (i % (len - 9))]; /* TARGET_MD2 */
  }
  if (n > 9 && m[0] == '2') crash_now("MD2");
}

static void hard_0(const unsigned char *buf, size_t len) {
  if (len < 28) return;
  if (memcmp(buf, "HD0:", 4) != 0) return;
  if (buf[4] != 'X' || buf[5] != 'Y') return;
  if (((buf[6] + buf[7]) & 0xff) != 0xc3) return;

  unsigned int h = tiny_hash(buf + 8, 8);
  if ((h % 97u) != 31u) return;

  unsigned char n = (unsigned char)((buf[16] % 6) + 8); /* 8..13 */
  if (n > len - 17) n = (unsigned char)(len - 17);

  char hbuf[8];
  for (unsigned int i = 0; i < n; i++) {
    hbuf[i] = (char)buf[17 + (i % (len - 17))]; /* TARGET_HD0 */
  }
  if (n > 9 && hbuf[0] == 'H' && hbuf[1] == '0') crash_now("HD0");
}

static void hard_1(const unsigned char *buf, size_t len) {
  if (len < 28) return;
  if (memcmp(buf, "HD1:", 4) != 0) return;
  if (buf[4] != 'Q') return;
  if ((unsigned char)(buf[5] ^ buf[6]) != 0x3c) return;
  if ((unsigned char)(buf[7] + buf[8]) != 0xaa) return;

  unsigned int h = tiny_hash(buf + 9, 7);
  if ((h & 0x1ff) != 0x155) return;

  unsigned char n = (unsigned char)((buf[16] % 6) + 8);
  if (n > len - 17) n = (unsigned char)(len - 17);

  char hbuf[8];
  for (unsigned int i = 0; i < n; i++) {
    hbuf[i] = (char)buf[17 + (i % (len - 17))]; /* TARGET_HD1 */
  }
  if (n > 9 && hbuf[0] == 'H' && hbuf[1] == '1') crash_now("HD1");
}

int main(int argc, char **argv) {
  if (argc < 2) return 0;

  FILE *f = fopen(argv[1], "rb");
  if (!f) return 0;

  unsigned char buf[2048];
  size_t len = fread(buf, 1, sizeof(buf), f);
  fclose(f);

  if (len == 0) return 0;

  noise_paths(buf, len);
  easy_0(buf, len);
  easy_1(buf, len);
  easy_2(buf, len);
  mid_0(buf, len);
  mid_1(buf, len);
  mid_2(buf, len);
  hard_0(buf, len);
  hard_1(buf, len);

  return 0;
}
