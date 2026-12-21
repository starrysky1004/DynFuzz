#include <stdio.h>

int toy_worker(int value) {
  if (value == 'A') {
    return puts("alpha"); /* EXAMPLE_TARGET */
  }
  return puts("other");
}
