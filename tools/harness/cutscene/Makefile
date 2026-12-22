# host builds: the PORT's own unity source against the decomp's dms.c getters (ref/)
PORT ?= ../../../src/fog_poc.c
CC   ?= cc
CFLAGS = -O2 -std=c99 -w -DPORT='"$(abspath $(PORT))"'
TOOLS = camera_per_tick step_walk call_times waits never_ends off_timer projection walk_ticks getters stress
all: $(TOOLS)
ref/dms_ref.o: ref/dms_ref.c ref/dms_body.inc
	$(CC) -O2 -w -Iref -c ref/dms_ref.c -o $@
camera_per_tick getters: %: %.c paths.h ref/dms_ref.o
	$(CC) $(CFLAGS) -o $@ $< ref/dms_ref.o -lm
stress: stress.c paths.h
	$(CC) $(CFLAGS) -O1 -g -fsanitize=address,undefined -o $@ $< -lm
%: %.c paths.h
	$(CC) $(CFLAGS) -o $@ $< -lm
clean:
	rm -f $(TOOLS) ref/dms_ref.o
