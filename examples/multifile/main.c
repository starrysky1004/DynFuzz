#include <stdio.h>
int toy_worker(int value);

int main(int argc, char** argv) {
  FILE* input = argc > 1 ? fopen(argv[1], "rb") : stdin;
  if (!input) return 1;
  int value = fgetc(input);
  if (input != stdin) fclose(input);
  toy_worker(value);
  return 0;
}
