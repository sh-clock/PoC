#!/bin/bash
# cc1.sh SRC OUT MAP [extra] : compile one verbatim decomp file for the host
set -o pipefail
gcc -E -std=gnu89 -undef -D_LANGUAGE_C -DSKIP_ASM -DNON_MATCHING -DVER_USA -Dconst= ${3:+-D$3} $4 -nostdinc -Iinc -Iinc/psyq -Iinc/decomp -Isrc $1 | python3 noasm.py $5 > $2.i && \
gcc -c -O1 -g -o $2 -w -std=gnu89 -fpreprocessed -fno-builtin -fno-strict-aliasing -fcommon -ffunction-sections -fdata-sections $2.i
