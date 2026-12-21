#include <stdio.h>

static int alpha(void) {
  return puts("alpha"); /* TARGET_ALPHA */
}

static int beta(void) {
  return puts("beta"); /* TARGET_BETA */
}

int main(int argc, char **argv) {
  FILE *input = argc > 1 ? fopen(argv[1], "rb") : stdin;
  if (!input) return 1;
  int c = fgetc(input);
  if (input != stdin) fclose(input);
  if (c == 'A') alpha(); /* TARGET_MAIN_LOW */
  else if (c == 'B') beta(); /* TARGET_MAIN_HIGH */
  return 0;
}
