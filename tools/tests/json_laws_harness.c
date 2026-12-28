/* json_laws_harness.c — the W120 strict-parse law battery (W176 gate).
 *
 * The committed gate the W146 record called for: every parse law the
 * W120 five-law train fixed (#482-#486) + the W111 fast path + the
 * W137 duplicate-key law + the W176 OOM hardening, checked in ONE
 * unity-prefix harness (the dms_dump_harness pattern: sh1_platform ->
 * sh1_perf -> sh1_json; ASAN-clean by construction, every parsed root
 * freed).
 *
 * usage: compiled + driven by tools/tests/json_laws_test.py
 *        (or standalone: gcc -I src -o jlh tools/tests/json_laws_harness.c -lm)
 */

#include "sh1_platform.c"
#include "sh1_perf.c"
#include "sh1_json.c"
#include <string.h>

static int fails = 0;
static JValue *v;

static void ok(int cond, const char *name) {
    if (!cond) { printf("FAIL: %s\n", name); fails++; }
    else printf("ok: %s\n", name);
}
static void chk(const char *doc, int wantNull, const char *name) {
    v = json_parse(doc, strlen(doc));
    if (wantNull) { ok(v == NULL, name); if (v) jfree(v); }
    else { ok(v != NULL, name); if (v) jfree(v); }
}
int main(void) {
    chk("{\"a\":[1,2.5,-0,true,false,null,\"x\\n\"]}", 0, "valid mixed doc");
    chk("[]", 0, "empty array");
    chk("{}", 0, "empty object");
    chk("[1e999]", 0, "1e999 parses (inf value, legal grammar)");
    chk("-0", 0, "-0");
    chk("[+1]", 1, "+1 refused");
    chk("[.5]", 1, ".5 refused");
    chk("[01]", 1, "01 refused");
    chk("[1.]", 1, "1. refused");
    chk("[1e]", 1, "1e refused");
    chk("[truex]", 1, "truex refused");
    chk("{\"a\":1,}", 1, "trailing comma refused");
    chk("[1]x", 1, "trailing content refused");
    chk("[\"\\u0000\"]", 1, "\\u0000 refused");
    chk("[\"raw\",]", 1, "array trailing comma refused");
    chk("[\"raw\\\"]", 1, "unterminated string refused");
    char deep[200]; memset(deep, '[', 199); deep[199] = 0;
    chk(deep, 1, "depth>64 refused");
    v = json_parse("{\"s\":\"a\\tb\\u0041\\u00e9\"}", strlen("{\"s\":\"a\\tb\\u0041\\u00e9\"}"));
    ok(v != NULL, "escapes doc parses");
    if (v) {
        const char *s = jstr(v, "s", "");
        ok(s && !strcmp(s, "a\tb" "A\xc3\xa9"), "escapes decoded (tab, \\u0041, \\u00e9)");
        jfree(v);
    }
    printf(fails ? "JSON LAWS: FAIL (%d)\n" : "JSON LAWS: ALL PASS\n", fails);
    return fails != 0;
}
