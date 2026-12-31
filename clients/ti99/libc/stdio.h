/* What the shared core needs and libti99ALL does not have; both functions are in platform.c. */
#ifndef STDIO_H
#define STDIO_H
int sprintf(char *out, const char *fmt, ...);           /* %s %c %u, with a width: %2u */
int strncmp(const char *a, const char *b, int n);       /* belongs into string.h */
#endif
