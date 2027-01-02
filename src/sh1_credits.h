/* ==================================================================== */
/* sh1_credits.h — the Silent Hill 1 STAFF ROLL (credits) port, W222-A4  */
/* ==================================================================== */
/* The engine: screens/stf_roll/credits.c — GameState_Credits_Update     */
/* (the outer state 21), the 3-phase machine (setup / roll / restore),   */
/* the per-frame 2D scroller func_801E3684 (3 draw passes: 2 semiTrans   */
/* ghost passes at y-1/y+1 + the solid pass), Credits_TextDraw's         */
/* control-code law, and the per-ending params D_801E5558 (XA 723-726,   */
/* scrollDelay, roll length).  The walk tail: map7_s03_3.c's ending      */
/* event fns hand off via func_801E2E28/ED8/FC0 into GameState_Credits.  */
#ifndef SH1_CREDITS_H
#define SH1_CREDITS_H

/* the ending selection (GameEnding, include/bodyprog/game.h:171-180;    */
/* the table rows are D_801E5558 indices) */
#define SH1_CREDITS_GOODPLUS 1
#define SH1_CREDITS_GOOD     2
#define SH1_CREDITS_BADPLUS  3
#define SH1_CREDITS_BAD      4
#define SH1_CREDITS_UFO      5

int  sh1_credits_ending_from_name(const char *name); /* -1 unknown */
void sh1_credits_set_ending(int idx);   /* the ending the roll plays for */

/* THE ARMS.  boot: play the roll standalone (--credits-boot).  walk_end:*/
/* the ending-family driver's walk reached its END — the engine's        */
/* map7_s03_3.c:8321 handoff fn (func_801E2E28 seed + XA fire +          */
/* func_801E2FC0 gate -> GameState_Credits).  Returns 1 if armed.        */
void sh1_credits_boot_arm(void);
int  sh1_credits_walk_end_arm(const char *driverName);

int  sh1_credits_active(void);          /* a roll is armed/running      */

/* THE FRAME — one call per presented frame: advances the state machine  */
/* on the session clock (60 Hz vblank units, held on pause like the      */
/* cutscene clock, W112-H) and, past the setup settle, paints the roll   */
/* over the whole framebuffer (the engine's own full-screen 2D mode —    */
/* the 3D scene is gone: the interlaced clear + the roll are the frame). */
void sh1_credits_frame(double sessionT, int w, int h, unsigned char *rgb);

/* the debug dump (FOGPOC_CREDITS_DUMP=1): sampled scroll-law rows for   */
/* the gate (tools/tests/credits_roll_test.py recomputes the law from    */
/* the BIN independently and diffs) */
void sh1_credits_dump_samples(void);

#endif /* SH1_CREDITS_H */
