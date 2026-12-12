#!/usr/bin/env python3
"""W94-F2 NUMERIC PROOF — the INDEPENDENT .ANM decoder.

Fresh python, written from the decomp sources directly (NOT sharing any
engine code):
  - src/bodyprog/chara/anim.c  Anim_BonesInit :31-69, Anim_BonesUpdate
    :71-179 (VERBATIM semantics, integer-exact), Anim_PlayLoop :284-341,
    Anim_BlendLinear :343-400, Anim_TimestepGet :17-29
  - include/bodyprog/chara/anim.h  ANIM_STATUS :50-51
  - src/bodyprog/player/player_control.c:206-264 HARRY_BASE_ANIM_INFOS
    (the 4 variable-duration rows at the PoC's documented NEUTRAL
    substitution: WalkForward Q12(22), RunForward Q12(32),
    WalkBackward Q12(23), IdleExhausted Q12(30))
    + the two-pass upper/lower player update :1249-1261
    (HARRY_UPPER_BODY_BONE_MASK bits 0..10 / LOWER bits 11..17,
     player.h:23-24)
Outputs the same CSV row schema as the engine's --anm-dump; diff the two.
"""
import struct, sys

Q12 = lambda x: int(round(x * 4096.0))
Q12_MULT_PRECISE = lambda a, b: (a * b) >> 12
FP_FROM = lambda x: x >> 12
Q12_FRACT = lambda x: x & 0xFFF
NO_VALUE = -1
DT = 136  # g_DeltaTime @ interval 2 (game_main.c:289-292)

class Anm:
    def __init__(self, path):
        d = open(path, 'rb').read()
        (self.data_offset, self.rot_n, self.tra_n, self.kf_size,
         self.bone_n, _, self.active_flags, self.file_size,
         self.kf_count, self.scale_log2, self.root_y) = \
            struct.unpack_from('<HBBHBBIIHBB', d, 0)
        assert self.kf_size == self.rot_n * 9 + self.tra_n * 3
        self.buf = d
        self.parent, self.rot_idx, self.tra_idx = [], [], []
        self.tra_init = []
        for i in range(self.bone_n):
            p, r, t = struct.unpack_from('<bbb', d, 0x14 + 6 * i)
            ti = struct.unpack_from('<3b', d, 0x14 + 6 * i + 3)
            self.parent.append(p); self.rot_idx.append(r)
            self.tra_idx.append(t); self.tra_init.append(ti)

    def kf_data(self, k):
        return self.buf[self.data_offset + self.kf_size * k]

    def bones_init(self, bones):
        """Anim_BonesInit anim.c:31-69: bone 0 stays ZERO (GsInitCoordinate2
        anim.c:39); static-translation bones get translationInitial <<
        scaleLog2 (:49-55); static-rotation bones get the identity
        (Q12 4096 diag, :58-67)."""
        bones[0] = ([0, 0, 0], [0] * 9)
        for b in range(1, self.bone_n):
            t = [0, 0, 0]; m = None
            if self.tra_idx[b] < 0:
                t = [self.tra_init[b][i] << self.scale_log2 for i in range(3)]
            if self.rot_idx[b] < 0:
                m = [4096 if i == j else 0 for i in range(3) for j in range(3)]
            old_t, old_m = bones[b]
            bones[b] = (t, m if m is not None else old_m)

    def bones_update(self, bones, kf0, kf1, alpha, is_player, disabled_mask):
        """Anim_BonesUpdate anim.c:71-179 VERBATIM (integer-exact)."""
        base0 = self.data_offset + self.kf_size * kf0
        base1 = self.data_offset + self.kf_size * kf1
        active = (~disabled_mask) & 0xFFFFFFFF if is_player \
            else self.active_flags
        for b in range(1, self.bone_n):
            if not (active & (1 << b)):
                continue
            t, m = bones[b]
            ti = self.tra_idx[b]
            if ti >= 0:
                f0 = struct.unpack_from('<3b', self.buf, base0 + ti * 3)
                f1 = struct.unpack_from('<3b', self.buf, base1 + ti * 3)
                t = [(f0[i] << self.scale_log2) +
                     (((f1[i] - f0[i]) * alpha) >> (12 - self.scale_log2))
                     for i in range(3)]
                if ti == 0:
                    t[1] -= self.root_y       # anim.c:142-145
            ri = self.rot_idx[b]
            if ri >= 0:
                r0 = struct.unpack_from('<9b', self.buf,
                                        base0 + self.tra_n * 3 + ri * 9)
                r1 = struct.unpack_from('<9b', self.buf,
                                        base1 + self.tra_n * 3 + ri * 9)
                m = [(r0[e] << 5) + (((r1[e] - r0[e]) * alpha) >> 7)
                     for e in range(9)]
            bones[b] = (t, m)
        if is_player:   # copy player hips translation to torso (:171-178)
            bones[1] = (list(bones[11][0]), bones[1][1])

# ---- HARRY_BASE_ANIM_INFOS (player_control.c:206-264; the neutral
# variable-duration substitution documented by the PoC port) ------------
def anim_infos():
    S = lambda anim, act: (anim << 1) | (1 if act else 0)
    rows = [
        # playbackFn, status, linkStatus, duration, startKf, endKf
        ('blend', S(0, False), S(0, True), Q12(10.0), NO_VALUE, 0),
        ('loop', S(0, True), NO_VALUE, Q12(30.0), NO_VALUE, 1),
        ('blend', S(1, False), S(1, True), Q12(10.0), NO_VALUE, 0),
        ('loop', S(1, True), NO_VALUE, Q12(0.0), 0, 0),
        ('blend', S(2, False), S(2, True), Q12(50.0), NO_VALUE, 1),
        ('loop', S(2, True), NO_VALUE, Q12(22.0), 1, 23),   # WalkForward
        ('blend', S(3, False), S(3, True), Q12(20.0), NO_VALUE, 26),
        ('loop', S(3, True), NO_VALUE, Q12(32.0), 26, 45),
        ('blend', S(4, False), S(4, True), Q12(20.0), NO_VALUE, 46),
        ('loop', S(4, True), NO_VALUE, Q12(23.0), 46, 69),
        ('blend', S(5, False), S(5, True), Q12(50.0), NO_VALUE, 70),
        ('loop', S(5, True), NO_VALUE, Q12(30.0), 70, 94),
        ('blend', S(6, False), S(6, True), Q12(50.0), NO_VALUE, 95),
        ('loop', S(6, True), NO_VALUE, Q12(30.0), 95, 119),
        ('blend', S(7, False), S(7, True), Q12(20.0), NO_VALUE, 121),
        ('loop', S(7, True), NO_VALUE, Q12(20.0), 121, 133),
        ('blend', S(8, False), S(8, True), Q12(20.0), NO_VALUE, 136),
        ('loop', S(8, True), NO_VALUE, Q12(20.0), 136, 148),
        ('blend', S(9, False), S(9, True), Q12(50.0), NO_VALUE, 150),
        ('once', S(9, True), S(9, True), Q12(15.0), 150, 159),
        ('blend', S(10, False), S(10, True), Q12(50.0), NO_VALUE, 160),
        ('once', S(10, True), S(10, True), Q12(15.0), 160, 169),
        ('blend', S(11, False), S(11, True), Q12(50.0), NO_VALUE, 170),
        ('once', S(11, True), S(11, True), Q12(15.0), 170, 179),
        ('blend', S(12, False), S(12, True), Q12(50.0), NO_VALUE, 180),
        ('loop', S(12, True), NO_VALUE, Q12(15.0), 180, 192),
        ('blend', S(13, False), S(13, True), Q12(50.0), NO_VALUE, 193),
        ('loop', S(13, True), NO_VALUE, Q12(15.0), 193, 205),
        ('blend', S(14, False), S(14, True), Q12(50.0), NO_VALUE, 206),
        ('once', S(14, True), S(14, True), Q12(28.0), 206, 217),
        ('blend', S(15, False), S(15, True), Q12(50.0), NO_VALUE, 219),
        ('once', S(15, True), S(15, True), Q12(28.0), 219, 230),
        ('blend', S(16, False), S(16, True), Q12(10.0), NO_VALUE, 240),
        ('once', S(16, True), S(16, True), Q12(10.0), 240, 247),
        ('blend', S(17, False), S(17, True), Q12(50.0), NO_VALUE, 248),
        ('loop', S(17, True), NO_VALUE, Q12(7.0), 248, 320),  # LookAround
        ('blend', S(18, False), S(18, True), Q12(50.0), NO_VALUE, 321),
        ('once', S(18, True), S(18, True), Q12(20.0), 321, 336),
        ('blend', S(19, False), S(19, True), Q12(50.0), NO_VALUE, 337),
        ('once', S(19, True), S(19, True), Q12(15.0), 337, 349),
        ('blend', S(20, False), S(20, True), Q12(50.0), NO_VALUE, 350),
        ('once', S(20, True), S(20, True), Q12(20.0), 350, 365),
        ('blend', S(21, False), S(21, True), Q12(50.0), NO_VALUE, 366),
        ('once', S(21, True), S(21, True), Q12(15.0), 366, 378),
        ('blend', S(22, False), S(22, True), Q12(30.0), NO_VALUE, 387),
        ('once', S(22, True), S(22, True), Q12(20.0), 387, 417),
        ('blend', S(23, False), S(23, True), Q12(30.0), NO_VALUE, 418),
        ('once', S(23, True), S(23, True), Q12(20.0), 418, 456),
        ('blend', S(24, False), S(24, True), Q12(5.0), NO_VALUE, 457),
        ('once', S(24, True), S(24, True), Q12(20.0), 457, 484),
        ('blend', S(25, False), S(25, True), Q12(5.0), NO_VALUE, 485),
        ('once', S(25, True), S(25, True), Q12(20.0), 485, 502),
        ('blend', S(26, False), S(26, True), Q12(5.0), NO_VALUE, 503),
        ('loop', S(26, True), NO_VALUE, Q12(10.0), 503, 542),
        ('blend', S(27, False), S(27, True), Q12(5.0), NO_VALUE, 543),
        ('loop', S(27, True), NO_VALUE, Q12(30.0), 543, 567),
    ]
    return rows   # index == the packed status

class Model:
    def __init__(self, status, is_player):
        self.status = status
        self.time = 0
        self.keyframe_idx = 0
        self.alpha = 0
        self.flags = 3           # AnimFlag_Unlocked|Visible
        self.is_player = is_player

def timestep(model, info):
    if model.flags & 1:
        return Q12_MULT_PRECISE(info[3], DT)
    return 0

def playback(anm, model, info, bones, disabled):
    fn = info[0]
    if fn == 'loop':   # Anim_PlayLoop :284-341
        sk, ek = info[4], info[5]
        nk, kc = ek + 1, ek + 1 - sk
        st, nst, dur = Q12(sk), Q12(nk), Q12(kc)
        ts = timestep(model, info)
        nt = model.time + ts
        while nt < st: nt += dur
        while nt >= nst: nt -= dur
        k0 = FP_FROM(nt); k1 = k0 + 1
        if k1 == nk: k1 = sk
        alpha = Q12_FRACT(nt)
        if model.flags & 3:
            anm.bones_update(bones, k0, k1, alpha, model.is_player, disabled)
        model.time, model.keyframe_idx, model.alpha = nt, k0, 0
    elif fn == 'once':   # Anim_PlayOnce :223-282
        set_new = False
        ts = timestep(model, info)
        nt = model.time
        nk = FP_FROM(nt)
        if ts != 0:
            nt += ts
            et = Q12(info[5])
            if nt >= et: nt, set_new = et, True
            else:
                stt = Q12(info[4])
                if nt <= stt: nt, set_new = stt, True
            nk = FP_FROM(nt)
        alpha = Q12_FRACT(nt)
        if model.flags & 3:
            anm.bones_update(bones, nk, nk + 1, alpha, model.is_player, disabled)
        model.time, model.keyframe_idx, model.alpha = nt, nk, 0
        if set_new: model.status = info[2]
    elif fn == 'blend':   # Anim_BlendLinear :343-400
        set_new = False
        sk, ek = info[4], info[5]
        if sk == NO_VALUE: sk = model.keyframe_idx
        ts = timestep(model, info)
        alpha = model.alpha + ts
        model.time = Q12(ek) if alpha >= Q12(0.5) else Q12(sk)
        if alpha >= Q12(1.0):
            sk = ek
            model.keyframe_idx = ek
            alpha, set_new = 0, True
        if model.flags & 3:
            anm.bones_update(bones, sk, ek, alpha, model.is_player, disabled)
        model.alpha = alpha
        if set_new: model.status = info[2]
    else:
        raise ValueError(fn)

UPPER = 0x000007FF   # HARRY_UPPER_BODY_BONE_MASK (player.h:23)
LOWER = 0x0001F800   # HARRY_LOWER_BODY_BONE_MASK (player.h:24)

def run_player(anm, lower_status, upper_status, ticks, csv, name='Harry',
                dt0=False):
    """the two-pass update (player_control.c:1249-1261) + the dump rows"""
    infos = anim_infos()
    bones = [([0, 0, 0], [0] * 9) for _ in range(anm.bone_n)]
    anm.bones_init(bones)
    lower = Model(lower_status, True)
    upper = Model(upper_status, True)
    for tick in range(ticks):
        dt_save = None
        if dt0 and tick == 0:
            global DT
            dt_save = DT
            DT = 0   # the engine's t=0 first-frame snap (playback_step dt=0)
        # pass 1: the player (lower) model, UPPER bones disabled
        playback(anm, lower, infos[lower.status], bones, UPPER)
        # pass 2: the extra (upper) model, LOWER bones disabled
        playback(anm, upper, infos[upper.status], bones, LOWER)
        if dt_save is not None:
            DT = dt_save
        for b in range(anm.bone_n):
            t, m = bones[b]
            csv.append("%d,%s,0,%d,%d,%d,%d,%s,%s" % (
                tick, name, b, anm.parent[b], anm.rot_idx[b], anm.tra_idx[b],
                ",".join(str(x) for x in t), ",".join(str(x) for x in m)))

def run_npc(anm, kf_start, kf_end, rate, ticks, csv, name):
    """the synthetic NPC range: PlayLoop over [start,end] at rate kf/s,
    seeded at Q12(kfStart) (Chara_AnimSet chara.h:259-268)"""
    infos = None
    bones = [([0, 0, 0], [0] * 9) for _ in range(anm.bone_n)]
    anm.bones_init(bones)
    st, ek = kf_start, kf_end
    nk, kc = ek + 1, ek + 1 - st
    stq, nstq, dur = Q12(st), Q12(nk), Q12(kc)
    ts = Q12_MULT_PRECISE(Q12(rate), DT)
    time = Q12(st)
    for tick in range(ticks):
        nt = time + ts
        while nt < stq: nt += dur
        while nt >= nstq: nt -= dur
        k0 = FP_FROM(nt); k1 = k0 + 1
        if k1 == nk: k1 = st
        alpha = Q12_FRACT(nt)
        anm.bones_update(bones, k0, k1, alpha, False, 0)
        time = nt
        for b in range(anm.bone_n):
            t, m = bones[b]
            csv.append("%d,%s,0,%d,%d,%d,%d,%s,%s" % (
                tick, name, b, anm.parent[b], anm.rot_idx[b], anm.tra_idx[b],
                ",".join(str(x) for x in t), ",".join(str(x) for x in m)))

def main():
    mode = sys.argv[1]
    csv = []
    if mode == 'hero':   # run_hero TICKS LOWER_STATUS UPPER_STATUS
        anm = Anm('input/anim/HB_BASE.ANM')
        run_player(anm, int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[2]),
                   csv, dt0=(len(sys.argv) > 5 and sys.argv[5] == 'dt0'))
    elif mode == 'coc':  # run_coc TICKS
        anm = Anm('input/anim/COC.ANM')
        run_npc(anm, 94, anm.kf_count - 1, 30, int(sys.argv[2]), csv, 'Creeper')
    sys.stdout.write("\n".join(csv) + "\n")

if __name__ == '__main__':
    main()
