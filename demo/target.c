#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>

static void crash_now(const char *tag) {
  volatile int sink = tag[0];
  (void)sink;
  *(volatile int *)0 = 123;
}

static void easy_0(const char *buf, size_t len) {
  if (len < 12) return;
  if (memcmp(buf, "EZ0:", 4) != 0) return;

  unsigned char n = (unsigned char)buf[4];
  n = (unsigned char)((n % 6) + 7); /* 7..12 */
  if (n > len - 5) n = (unsigned char)(len - 5);

  char s[8];
  for (unsigned int i = 0; i < n; i++) {
    s[i] = buf[5 + (i % (len - 5))]; /* TARGET_EZ0 */
  }
  if (n > 8) crash_now("EZ0");
}

static void easy_1(const char *buf, size_t len) {
  if (len < 12) return;
  if (memcmp(buf, "EZ1:", 4) != 0) return;

  unsigned char n = (unsigned char)buf[5];
  n = (unsigned char)((n % 6) + 7);
  if (n > len - 5) n = (unsigned char)(len - 5);

  char s[8];
  for (unsigned int i = 0; i < n; i++) {
    s[i] = buf[5 + (i % (len - 5))]; /* TARGET_EZ1 */
  }
  if (n > 8) crash_now("EZ1");
}

static void easy_2(const char *buf, size_t len) {
  if (len < 12) return;
  if (memcmp(buf, "EZ2:", 4) != 0) return;

  unsigned char n = (unsigned char)buf[6];
  n = (unsigned char)((n % 6) + 7);
  if (n > len - 5) n = (unsigned char)(len - 5);

  char s[8];
  for (unsigned int i = 0; i < n; i++) {
    s[i] = buf[5 + (i % (len - 5))]; /* TARGET_EZ2 */
  }
  if (n > 8) crash_now("EZ2");
}

static void easy_3(const char *buf, size_t len) {
  if (len < 12) return;
  if (memcmp(buf, "EZ3:", 4) != 0) return;

  unsigned char n = (unsigned char)buf[7];
  n = (unsigned char)((n % 6) + 7);
  if (n > len - 5) n = (unsigned char)(len - 5);

  char s[8];
  for (unsigned int i = 0; i < n; i++) {
    s[i] = buf[5 + (i % (len - 5))]; /* TARGET_EZ3 */
  }
  if (n > 8) crash_now("EZ3");
}

static void easy_4(const char *buf, size_t len) {
  if (len < 12) return;
  if (memcmp(buf, "EZ4:", 4) != 0) return;

  unsigned char n = (unsigned char)buf[4];
  n = (unsigned char)((n & 0x0f) + 6);
  if (n > len - 5) n = (unsigned char)(len - 5);

  char s[8];
  for (unsigned int i = 0; i < n; i++) {
    s[i] = buf[5 + (i % (len - 5))]; /* TARGET_EZ4 */
  }
  if (n > 8) crash_now("EZ4");
}

static void easy_5(const char *buf, size_t len) {
  if (len < 12) return;
  if (memcmp(buf, "EZ5:", 4) != 0) return;

  unsigned char n = (unsigned char)buf[4];
  n = (unsigned char)(((n >> 1) & 0x07) + 7);
  if (n > len - 5) n = (unsigned char)(len - 5);

  char s[8];
  for (unsigned int i = 0; i < n; i++) {
    s[i] = buf[5 + (i % (len - 5))]; /* TARGET_EZ5 */
  }
  if (n > 8) crash_now("EZ5");
}

static void mid_0(const char *buf, size_t len) {
  if (len < 20) return;
  if (memcmp(buf, "MD0:", 4) != 0) return;
  if ((unsigned char)buf[4] + (unsigned char)buf[5] != 0x90) return;

  unsigned char n = (unsigned char)(buf[6] % 4);
  n = (unsigned char)(n + 8); /* 8..11 */
  if (n > len - 7) n = (unsigned char)(len - 7);

  char m[9];
  for (unsigned int i = 0; i < n; i++) {
    m[i] = buf[7 + (i % (len - 7))]; /* TARGET_MD0 */
  }
  if (n > 9 && m[0] == 'M') crash_now("MD0");
}

static void mid_1(const char *buf, size_t len) {
  if (len < 20) return;
  if (memcmp(buf, "MD1:", 4) != 0) return;

  unsigned int sum = 0;
  for (unsigned int i = 4; i < 8; i++) {
    sum += (unsigned char)buf[i];
  }
  if (sum != 0x120) return;

  unsigned char n = (unsigned char)(buf[8] % 4);
  n = (unsigned char)(n + 8);

  char m[9];
  for (unsigned int i = 0; i < n; i++) {
    m[i] = buf[9 + (i % (len - 9))]; /* TARGET_MD1 */
  }
  if (n > 9 && m[0] == '1') crash_now("MD1");
}

static void hard_0(const char *buf, size_t len) {
  if (len < 24) return;
  if (memcmp(buf, "HD0:", 4) != 0) return;
  if (buf[4] != 'X' || buf[5] != 'Y') return;
  if (((unsigned char)buf[6] ^ (unsigned char)buf[7]) != 0x5A) return;

  unsigned int sum = 0;
  for (unsigned int i = 8; i < 12; i++) {
    sum += (unsigned char)buf[i];
  }
  if (sum != 0x1A0) return;

  unsigned char n = (unsigned char)(buf[12] % 6);
  n = (unsigned char)(n + 8); /* 8..13 */

  char h[8];
  for (unsigned int i = 0; i < n; i++) {
    h[i] = buf[13 + (i % (len - 13))]; /* TARGET_HD0 */
  }
  if (n > 9 && h[0] == 'H') crash_now("HD0");
}

static void hard_1(const char *buf, size_t len) {
  if (len < 24) return;
  if (memcmp(buf, "HD1:", 4) != 0) return;

  unsigned int sum = 0;
  for (unsigned int i = 4; i < 7; i++) {
    sum += (unsigned char)buf[i];
  }
  if (sum != 0x150) return;

  unsigned char n = (unsigned char)(buf[7] % 6);
  n = (unsigned char)(n + 8);

  char h[8];
  for (unsigned int i = 0; i <= n; i++) {
    h[i] = buf[8 + (i % (len - 8))]; /* TARGET_HD1 */
  }
  if (n > 9 && h[0] == '1') crash_now("HD1");
}

int main(int argc, char **argv) {
  if (argc < 2) return 0;

  FILE *f = fopen(argv[1], "rb");
  if (!f) return 0;

  char buf[1024];
  size_t len = fread(buf, 1, sizeof(buf), f);
  fclose(f);

  if (len == 0) return 0;

  easy_0(buf, len);
  easy_1(buf, len);
  easy_2(buf, len);
  easy_3(buf, len);
  easy_4(buf, len);
  easy_5(buf, len);
  mid_0(buf, len);
  mid_1(buf, len);
  hard_0(buf, len);
  hard_1(buf, len);

  return 0;
}
