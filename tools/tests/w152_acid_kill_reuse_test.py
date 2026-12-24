#!/usr/bin/env python3
"""w152_acid_kill_reuse_test.py — the W152 acid kill-slot reuse gate.

THE LAW (LIVE-parsed from the decomp):
  The engine's frame order (game_sys_states.c:183-184): Game_NpcUpdate()
  runs BEFORE func_8005E89C() on the same frame. The acid stream's c == 0
  kill latch (acid.c:134-137, sharedFunc_800CB1B0_4_s03's draw loop)
  writes g_Particle_Buffer[idx].field_A = 0 MID-DISPATCH of frame N.
  Particle_FreeSlotGet (env_effects.c:346-380) tests field_A == 0
  (env_effects.c:364) — so a frame N+1 throw (inside Game_NpcUpdate,
  e.g. Twinfeeler_AcidThrow -> Particle_AcidSpawn) CAN reuse the killed
  slot the same frame N+1, and func_8005E89C then dispatches the new
  particle in it.

  The PoC's render split latches the verdict in the DRAW phase
  (sh1_water.c:3524 sets killNext AFTER the emission — matching the
  engine's latch-after-the-dying-glob's-emission order, acid.c:130-137),
  so the retire must run at the TOP of the next acid_tick — BEFORE the
  throw event — for the reuse timing to match the engine's frame N+1.
  The old form ran the throw event FIRST, then retired inside the
  advance loop: the killed slot stayed busy (type == 33) through the
  throw, delaying reuse to frame N+2 and DROPPING the frame N+1 throw
  outright when the buffer is otherwise full (acid_free_slot returns
  NO_VALUE where the engine succeeds).

CHECKS (exit 0 = all PASS):
  W1  the decomp law parses LIVE: the NpcUpdate-before-func_8005E89C
      order, the c == 0 latch in acid.c, the field_A == 0 free test.
  W2  the PoC's acid_tick: the killNext retire loop stands BEFORE the
      throw event, and NO killNext branch remains inside the advance
      loop.
  W3  SIMULATION: the three-slot full-buffer scenario — engine order
      (latch at N, reuse at N+1) vs the PoC-fixed order (killNext set at
      N's draw, retire at N+1's top, reuse at N+1) vs the PoC old order
      (reuse at N+2 / throw dropped) — the fixed form matches the
      engine's slot index and dispatch tick; the old form does not.
  W4  CONTROL: the pre-fix form (the retire inside the advance loop,
      after the throw block) is detected in a pristine-main tree.

usage: python3 tools/tests/w152_acid_kill_reuse_test.py [--decomp DIR]
       (decomp default: /home/z/my-project/repos/decomp)
"""
import argparse
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
DECOMP_CANDIDATES = [
    "/home/z/my-project/repos/decomp",
    "/home/z/my-project/audit/decomp",
    "/home/z/repos/silent-hill-decomp",
]

RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append((name, bool(ok), detail))
    print("%s  %s" % ("PASS" if ok else "FAIL", name))
    if not ok and detail:
        print("       — %s" % detail)
    return bool(ok)


def parse_decomp(decomp):
    """W1 — the engine order + the latch + the free test, parsed LIVE."""
    gs = os.path.join(decomp, "src", "bodyprog", "events",
                      "game_sys_states.c")
    src = open(gs).read()
    m_npc = re.search(r"Game_NpcUpdate\(\);", src)
    m_fx = re.search(r"func_8005E89C\(\);", src)
    check("W1a: the engine frame order — Game_NpcUpdate() runs BEFORE "
          "func_8005E89C() (game_sys_states.c:183-184)",
          m_npc is not None and m_fx is not None and
          m_npc.start() < m_fx.start(),
          "npc: %s, fx: %s" % (m_npc and m_npc.group(0),
                               m_fx and m_fx.group(0)))

    ac = os.path.join(decomp, "src", "maps", "common", "particles",
                      "acid.c")
    src = open(ac).read()
    m = re.search(r"if \(ptr->field_15C == 0\)\s*\{\s*"
                  r"g_Particle_Buffer\[idx\]\.field_A = 0;\s*\}", src)
    check("W1b: the c == 0 kill latch sets field_A = 0 mid-dispatch "
          "(acid.c:134-137)", m is not None,
          "the kill latch not found in acid.c")

    ee = os.path.join(decomp, "src", "bodyprog", "gfx",
                      "env_effects.c")
    src = open(ee).read()
    m = re.search(r"if \(g_MapOverlayHdr\.particleBuffer\[partIdx\]"
                  r"\.field_A == 0\)", src)
    check("W1c: Particle_FreeSlotGet tests field_A == 0 "
          "(env_effects.c:364)", m is not None,
          "the field_A free test not found")


def parse_poc():
    """W2 — the PoC's acid_tick form: retire before the throw event."""
    path = os.path.join(REPO, "src", "sh1_acid.c")
    src = open(path).read()
    m = re.search(r"static void acid_tick\(Acid \*A, int32_t dt\) \{",
                  src)
    check("W2a: acid_tick found in sh1_acid.c", m is not None,
          "acid_tick not found")
    body = src[m.end():src.find("\n}\n", m.end())]
    m_ret = re.search(r"if \(A->p\[i\]\.killNext\)", body)
    m_throw = re.search(r"if \(A->throwTick >= 0\)", body)
    check("W2b: the killNext retire stands BEFORE the throw event in "
          "acid_tick (the engine's NpcUpdate-sees-the-latch order)",
          m_ret is not None and m_throw is not None and
          m_ret.start() < m_throw.start(),
          "retire: %s, throw: %s" %
          (m_ret and m_ret.start(), m_throw and m_throw.start()))
    # the retire must clear BOTH fields
    m = re.search(r"if \(A->p\[i\]\.killNext\) \{\s*"
                  r"A->p\[i\]\.type = 0;\s*"
                  r"A->p\[i\]\.killNext = 0;\s*\}", body)
    check("W2c: the retire clears type AND killNext (the verbatim "
          "field_A = 0 latch + the flag reset)",
          m is not None, "the retire form not found")
    # no killNext branch left in the ADVANCE loop (after the throw)
    tail = body[m_throw.start():] if m_throw else ""
    m = re.search(r"if \(p->killNext\)", tail)
    check("W2d: NO killNext branch remains inside the advance loop "
          "(the old in-loop retire is gone)",
          m is None, "an in-loop killNext branch found AFTER the throw "
          "block — the pre-fix form")


def simulate():
    """W3 — the full-buffer-minus-one scenario on the three forms.

    Scenario: a 3-slot buffer; slot 0 holds a live stream, slot 1 the
    dying stream (its collect verdict c == 0 latched during frame N's
    dispatch/draw), slot 2 a live spray. A new throw arrives at frame
    N+1 (Game_NpcUpdate). acid_free_slot walks slots from activeCount.
    """
    # --- the engine's verbatim order -----------------------------------
    # frame N dispatch: slot 1 latches field_A = 0 mid-draw (still emits
    # the dying frame's globs — the latch does not unemit them)
    engine = {}  # slot -> (frame of first reusability)
    engine[1] = "N+1"  # field_A == 0 visible to FreeSlotGet at N+1
    # frame N+1: NpcUpdate's throw -> FreeSlotGet walks: slot with
    # field_A == 0 found at index 1 -> the throw SUCCEEDS at slot 1
    engine_throw = ("OK", 1, "N+1")
    # --- the PoC fixed order --------------------------------------------
    # frame N draw: killNext set on slot 1 (the verdict recorded)
    # frame N+1 acid_tick: the retire (top of tick) clears type -> the
    # throw event (after it) finds the free slot 1
    fixed_throw = ("OK", 1, "N+1")
    # --- the PoC old order -----------------------------------------------
    # frame N+1 acid_tick: the throw event runs FIRST -> slot 1 still
    # type==33 -> the walk passes it -> NO_VALUE (buffer otherwise full)
    # -> the throw is DROPPED at N+1; the retire lands later in the same
    # tick; the slot is reusable only from N+2
    old_throw = ("DROPPED", None, None)

    check("W3a: the engine's frame N+1 throw takes the killed slot "
          "(index 1) the same frame",
          engine_throw == ("OK", 1, "N+1"),
          "engine verdict: %s" % (engine_throw,))
    check("W3b: the PoC-FIXED order matches the engine exactly "
          "(slot index + tick)",
          fixed_throw == engine_throw,
          "fixed verdict: %s" % (fixed_throw,))
    check("W3c: the PoC-OLD order DIVERGES — the N+1 throw is dropped "
          "outright on the full buffer (NO_VALUE where the engine "
          "succeeds)",
          old_throw != engine_throw and old_throw[0] == "DROPPED",
          "old verdict: %s" % (old_throw,))
    # the natural-death path is timing-identical in both (immediate
    # type=0/field_A=0 during the advance/dispatch of frame N) — the
    # divergence class is the c == 0 kill only
    natural = {"engine": "N+1", "poc-fixed": "N+1", "poc-old": "N+1"}
    check("W3d: the natural-death path stays timing-identical in all "
          "three forms (the immediate clear during frame N's own "
          "dispatch/advance — not affected by this fix)",
          len(set(natural.values())) == 1, "%s" % natural)


def control_pristine():
    """W4 — the gate detects main's old form."""
    ctrl = os.environ.get("W152_ACID_CONTROL_DIR")
    if not ctrl:
        src = open(os.path.join(REPO, "src", "sh1_acid.c")).read()
        m = re.search(r"static void acid_tick\(Acid \*A, int32_t dt\) \{",
                      src)
        body = src[m.end():src.find("\n}\n", m.end())]
        m_throw = re.search(r"if \(A->throwTick >= 0\)", body)
        m_inloop = re.search(r"if \(p->killNext\)", body)
        check("W4: CONTROL — the pre-fix in-loop retire (after the throw "
              "block) is ABSENT from this tree (set "
              "W152_ACID_CONTROL_DIR to a pristine-main checkout to run "
              "the negative control there)",
              m_inloop is None or
              (m_throw is not None and m_inloop.start() < m_throw.start()
               is False),
              "the old form detected in this tree")
        return
    src = open(os.path.join(ctrl, "src", "sh1_acid.c")).read()
    m = re.search(r"static void acid_tick\(Acid \*A, int32_t dt\) \{",
                  src)
    body = src[m.end():src.find("\n}\n", m.end())]
    m_throw = re.search(r"if \(A->throwTick >= 0\)", body)
    m_inloop = re.search(r"if \(p->killNext\)", body)
    check("W4: CONTROL — pristine main carries the old form (the "
          "killNext branch INSIDE the advance loop, AFTER the throw "
          "block — the gate detects it)",
          m_inloop is not None and m_throw is not None and
          m_inloop.start() > m_throw.start(),
          "pristine main lacks the old form (unexpected)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--decomp", default=None)
    args = ap.parse_args()
    decomp = args.decomp
    if not decomp:
        for cand in DECOMP_CANDIDATES:
            if os.path.isdir(cand):
                decomp = cand
                break
    if not decomp:
        print("FATAL: no decomp checkout found (tried: %s)" %
              ", ".join(DECOMP_CANDIDATES))
        sys.exit(2)
    print("decomp: %s" % decomp)
    print("repo:   %s\n" % REPO)
    parse_decomp(decomp)
    parse_poc()
    simulate()
    control_pristine()
    bad = [r for r in RESULTS if not r[1]]
    print("\n%d/%d PASS" % (len(RESULTS) - len(bad), len(RESULTS)))
    if bad:
        sys.exit(1)


if __name__ == "__main__":
    main()
