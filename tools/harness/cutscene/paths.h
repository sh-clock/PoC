/* where the harnesses look: DMS_DIR (the loose .DMS files), FEED_TRUTH (feedtruth.txt) */
#include <stdio.h>
#include <stdlib.h>
static const char *h_env(const char *k, const char *d) { const char *v = getenv(k); return v && v[0] ? v : d; }
static const char *h_dms(const char *name) { static char b[600]; snprintf(b, sizeof b, "%s/%s.DMS", h_env("DMS_DIR", "input/anim"), name); return b; }
static FILE *h_truth(void) { FILE *f = fopen(h_env("FEED_TRUTH", "feedtruth.txt"), "r"); if (!f) { fprintf(stderr, "no feedtruth.txt (FEED_TRUTH)\n"); exit(2); } return f; }
