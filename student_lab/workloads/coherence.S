/*
 * Small, libc-free RV64 Linux guest for the Ruby/Garnet coherence lab.
 *
 * Invocation: coherence.riscv <rank> <cores> <shared|private> <rounds>
 *   rank:   0 .. cores-1
 *   cores:  1, 2, or 4
 *   rounds: 1 .. 1,000,000
 *
 * Each round has 2*cores phases. The owner performs exactly one target
 * access in a phase, immediately followed by m5_work_end(step, rank):
 *   phase 0 .. cores-1: rank=phase reads
 *   phase cores:         rank 0 writes round+1
 *   phase cores+1 .. 2*cores-1: rank=phase-cores rereads
 *
 * step = round*2*cores + phase. Shared mode uses target VA 0x50000000
 * for every rank. Private mode uses 0x50000000 + 64*rank. The target page
 * must be mapped read/write in every process to the same physical page
 * (the lab uses PA 0x0c000000) and initialized to zero before execution.
 *
 * Control state, ready, and abort live at VA+0x800, +0x808, and +0x810.
 * They share a control cache line that is separate from all target lines.
 * The parent must map the whole 4 KiB page in each process. The page's
 * initial zeroing also initializes the ready/abort handshake words.
 *
 * m5ops.h assigns WORK_END function 0x5b. gem5's RISC-V encoding is
 * 0x0000007b | (function << 25), hence the raw instruction 0xb600007b.
 * Its arguments are in a0 (step) and a1 (rank). These are loaded before
 * each target access so the marker is the very next instruction after it.
 */

.option norvc
.option norelax

.section .text
.align 2
.globl _start
.type _start, @function
_start:
    /* Initial Linux stack: argc, argv[0], argv[1], ... */
    ld      t0, 0(sp)
    li      t1, 5
    bne     t0, t1, .Lbad_exit

    ld      a0, 16(sp)               /* rank */
    jal     ra, .Lparse_u32
    beqz    a1, .Lbad_exit
    mv      s0, a0

    ld      a0, 24(sp)               /* core count */
    jal     ra, .Lparse_u32
    beqz    a1, .Lbad_exit
    mv      s1, a0

    ld      a0, 40(sp)               /* rounds */
    jal     ra, .Lparse_u32
    beqz    a1, .Lbad_exit
    mv      s2, a0

    li      t0, 1
    beq     s1, t0, .Lcores_valid
    li      t0, 2
    beq     s1, t0, .Lcores_valid
    li      t0, 4
    bne     s1, t0, .Lbad_exit
.Lcores_valid:
    bgeu    s0, s1, .Lbad_exit
    beqz    s2, .Lbad_exit

    /* Canonical equal-length flags: 0=shared, 1=private. */
    ld      a0, 32(sp)               /* pattern */
    lbu     t0, 0(a0)
    lbu     t1, 1(a0)
    addi    t2, t0, -'0'
    sltiu   t3, t2, 2
    bnez    t1, .Lpattern_alias
    beqz    t3, .Lbad_exit
    mv      s3, t2
    j       .Lpattern_valid
.Lpattern_alias:
    /* Keep the descriptive spelling accepted for manual invocations. */
    ld      a0, 32(sp)
    lla     a1, .Lshared
    jal     ra, .Lstring_equal
    bnez    a0, .Lpattern_shared
    ld      a0, 32(sp)
    lla     a1, .Lprivate
    jal     ra, .Lstring_equal
    beqz    a0, .Lbad_exit
    li      s3, 1
    j       .Lpattern_valid
.Lpattern_shared:
    li      s3, 0
.Lpattern_valid:

    li      s4, 0x50000000          /* fixed target-page VA */
    slli    t0, s0, 6
    mul     t0, t0, s3              /* stride is 0 for shared, 64 for private */
    add     s5, s4, t0
    li      t0, 0x800
    add     s6, s4, t0              /* control line, separate from target */

    /* Rank zero resets the phase state, then publishes readiness. */
    bnez    s0, .Lwait_ready
    sd      zero, 0(s6)              /* phase state */
    sd      zero, 16(s6)             /* abort flag */
    sd      zero, 8(s6)              /* clear ready before publishing it */
    fence   w, w
    li      t0, 1
    sd      t0, 8(s6)
    j       .Lready
.Lwait_ready:
    ld      t0, 8(s6)
    li      t1, 1
    bne     t0, t1, .Lwait_ready
    fence   r, rw
.Lready:

    li      s7, 0                    /* current round */
.Lround:
    bgeu    s7, s2, .Lsuccess
    slli    t0, s1, 1                /* phases per round = 2*cores */
    mul     s8, s7, t0               /* global step base for this round */
    li      s9, 0                    /* phase within round */
.Lphase:
    slli    t0, s1, 1
    bgeu    s9, t0, .Lnext_round
    add     t2, s8, s9               /* global, zero-based step */

    /*
     * A lagging process can find state > step only after this phase's
     * owner has completed it. Skip it then, including if this process is
     * the owner resuming after it had already released the phase.
     */
.Lwait_phase:
    ld      t0, 16(s6)               /* abort */
    bnez    t0, .Lbad_exit
    ld      t1, 0(s6)                /* completed-step state */
    beq     t1, t2, .Lphase_ready
    bltu    t1, t2, .Lwait_phase
    j       .Ladvance_phase
.Lphase_ready:
    fence   r, rw                    /* acquire the preceding phase */

    /* Determine owner: reads use rank=phase; write uses rank 0;
     * rereads use rank=phase-cores. */
    bltu    s9, s1, .Lowner_initial
    beq     s9, s1, .Lowner_write
    sub     t3, s9, s1
    j       .Lowner_known
.Lowner_initial:
    mv      t3, s9
    j       .Lowner_known
.Lowner_write:
    li      t3, 0
.Lowner_known:
    bne     s0, t3, .Ladvance_phase

    /* The target load and marker are adjacent instructions. */
    beq     s9, s1, .Lwrite_target
    mv      a0, t2                   /* m5_work_end workid = global step */
    mv      a1, s0                   /* m5_work_end threadid = rank */
    ld      t6, 0(s5)
    .word   0xb600007b               /* m5_work_end(step, rank) */

    /*
     * Compute both candidates and select arithmetically:
     * initial: shared=round, private rank0=round, other private=0;
     * reread: shared=round+1, private=0.
     */
    sltu    t4, s9, s1              /* 1 in initial-read phases */
    sltu    t5, zero, s0
    and     t5, t5, s3
    xori    t5, t5, 1
    mul     t5, s7, t5              /* initial-read candidate */
    xori    t1, s3, 1
    addi    t0, s7, 1
    mul     t0, t0, t1              /* reread candidate */
    sub     t5, t5, t0
    mul     t5, t5, t4
    add     t4, t0, t5
    bne     t6, t4, .Ltarget_mismatch
    j       .Lrelease_phase

.Lwrite_target:
    addi    t6, s7, 1                /* value known; do not load target */
    mv      a0, t2
    mv      a1, s0
    sd      t6, 0(s5)
    .word   0xb600007b               /* m5_work_end(step, rank) */

.Lrelease_phase:
    fence   rw, w                    /* publish target access before state */
    addi    t4, t2, 1
    sd      t4, 0(s6)
.Ladvance_phase:
    addi    s9, s9, 1
    j       .Lphase

.Lnext_round:
    addi    s7, s7, 1
    j       .Lround

.Lsuccess:
    li      a0, 1                    /* write success string (13 bytes) */
    lla     a1, .Lok_message
    li      a2, 13
    li      a7, 64                   /* Linux RISC-V write */
    ecall
    li      t0, 13
    bne     a0, t0, .Lbad_exit
    li      a0, 0
    li      a7, 93
    ecall
    j       .Lbad_exit

.Ltarget_mismatch:
    li      t0, 1
    sd      t0, 16(s6)               /* wake other processes out of polling */
    fence   w, w
.Lbad_exit:
    li      a0, 1
    li      a7, 93                   /* Linux RISC-V exit(status) */
    ecall
    j       .Lbad_exit
.size _start, .-_start

/* Parse a nonempty unsigned decimal string, capped at 1,000,000. */
.type .Lparse_u32, @function
.Lparse_u32:
    mv      t4, a0                   /* input pointer */
    li      a0, 0                    /* parsed value */
    li      t3, 0                    /* digit count */
.Lparse_loop:
    lbu     t0, 0(t4)
    beqz    t0, .Lparse_done
    li      t1, '0'
    bltu    t0, t1, .Lparse_invalid
    li      t1, '9'
    bgtu    t0, t1, .Lparse_invalid
    addi    t0, t0, -'0'
    li      t1, 100000
    bgtu    a0, t1, .Lparse_invalid
    li      t1, 10
    mul     a0, a0, t1
    add     a0, a0, t0
    li      t1, 1000000
    bgtu    a0, t1, .Lparse_invalid
    addi    t3, t3, 1
    addi    t4, t4, 1
    j       .Lparse_loop
.Lparse_done:
    beqz    t3, .Lparse_invalid
    li      a1, 1
    ret
.Lparse_invalid:
    li      a1, 0
    ret
.size .Lparse_u32, .-.Lparse_u32

/* a0=left string, a1=right string; return a0=1 iff equal. */
.type .Lstring_equal, @function
.Lstring_equal:
.Lstring_loop:
    lbu     t0, 0(a0)
    lbu     t1, 0(a1)
    bne     t0, t1, .Lstring_no
    beqz    t0, .Lstring_yes
    addi    a0, a0, 1
    addi    a1, a1, 1
    j       .Lstring_loop
.Lstring_yes:
    li      a0, 1
    ret
.Lstring_no:
    li      a0, 0
    ret
.size .Lstring_equal, .-.Lstring_equal

.section .rodata
.align 2
.Lshared:
    .asciz  "shared"
.Lprivate:
    .asciz  "private"
.Lok_message:
    .ascii  "COHERENCE_OK\n"
.Lok_message_end:

.section .note.GNU-stack,"",@progbits
