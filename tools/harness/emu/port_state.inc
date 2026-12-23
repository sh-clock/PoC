static int h_in, h_fn;
static void h_state(void) { static FILE *o; static int t; const char *f = getenv("E_STATE"); if (!f) return; if (!o) o = fopen(f, "w");
    const Sh1DmsPlayer *p = &g_cutPlayer; fprintf(o, "T %d %d %d %d %d %s\n", t++, h_in, p->semStep, h_fn, p->timerQ12, p->semSegDms);
    for (int i = 0; i < g_anmInstCount; i++) { AnmCharaInst *n = &g_anmInsts[i]; if (!n->c) continue; const char *nm = sh1_anm_row_name(n->c, n->idRow);
        fprintf(o, "P %s %d st%d k%d a%d t%d pos %d %d %d rot %d %d %d dms%d", nm, sh1_anm_row_chara_id(n->c, n->idRow), n->lower.anim.status, n->lower.anim.keyframeIdx, n->lower.anim.alpha, n->lower.anim.time, n->posQ12[0], n->posQ12[1], n->posQ12[2], n->rotQ312[0], n->rotQ312[1], n->rotQ312[2], n->dmsIdx);
        if (n->c->isPlayer) fprintf(o, " x st%d k%d a%d t%d", n->upper.anim.status, n->upper.anim.keyframeIdx, n->upper.anim.alpha, n->upper.anim.time); fprintf(o, "\n"); }
    if (p->ended) fflush(o); }
