/* a2ctl - FujiNet Go Apple II (its session core) for an AI agent, `make mcp`: runs the machine with
 * the built-in FujiNet, optionally booting a disk image from the FujiNet SD card (CONFIG off), and
 * answers on a Unix socket; tools/a2_mcp.py is the MCP server that talks to it. With A2CTL_WINDOW=1
 * it also shows the screen in an SDL3 window (keys typed there go to the Apple II, with sound).
 *
 *   a2ctl CONFIG_DIR DATA_DIR RUNTIME_SRC SOCKET [DISK_NAME]
 *
 * The debugger engine of FujiNet Go (apple2debug) stays attached all the time, so breakpoints work;
 * the machine runs. Commands, one per line; every answer is "ok" or "err TEXT", lines, then ".":
 *   status                 state (running/stopped), why it stopped, pc, frame, keys busy
 *   dbg LINE               a command of FujiNet Go's debugger console (help: dbg help)
 *   regs                   a x y p sp pc + flags, cycles, line, frame
 *   peek ADDR LEN          hex bytes (CPU view, no soft-switch side effects); ADDR LEN hex
 *   stop | go              stop between two instructions / run on
 *   frames N               run N frames, then stop
 *   wait MS                wait until stopped, at most MS milliseconds
 *   keys SCRIPT            keys as in make shot's KEYS (type, key, joy, button, wait N), played at once
 *   keysbusy               1 while keys are being played
 *   shot PATH              the screen as PNG
 *   text                   the 40-column text screen (page 1), 24 lines
 *   text80                 the 80-column text screen (aux + main memory), 24 lines
 *   boot [DISK_NAME]       power the machine off and on again with DISK_NAME (on the SD card) in
 *                          drive 1, CONFIG off (no name: CONFIG); stopped at the first instruction
 *   reset [cold]           Ctrl-Reset (cold: power cycle)
 *   fujinet                FujiNet's console log
 *   quit                   end a2ctl
 * When the client disconnects, the breakpoints are deleted and a stopped machine runs on.
 *
 * It links FujiNet Go's GPL-3.0-or-later session library, so the a2ctl binary is GPL-3 too.
 */
#include <errno.h>
#include <pthread.h>
#include <signal.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <time.h>
#include <unistd.h>
#include <arpa/inet.h>
#include <netinet/in.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/un.h>
#include <zlib.h>
#include <SDL3/SDL.h>

#include "apple2session.h"
#include "apple2debug.h"

static apple2session *S;
static apple2debug *D;
static pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;   /* the session: one user at a time */
static const char *data_dir_path, *fnini;
static apple2session_start_opts opts;
static volatile int quit_req;

static void die(const char *msg, const char *arg)
{
    fprintf(stderr, "a2ctl: %s%s\n", msg, arg ? arg : "");
    exit(1);
}

static void msleep(int ms) { usleep(ms * 1000); }
static uint64_t frame_now(void) { return apple2session_frame_count(S); }

/* ---- answers --------------------------------------------------------------------------------- */
static char *out;
static size_t out_len, out_cap;

static void say(const char *fmt, ...)
{
    va_list ap;
    va_start(ap, fmt);
    int n = vsnprintf(NULL, 0, fmt, ap);
    va_end(ap);
    if (n < 0) return;
    if (out_len + n + 1 > out_cap) {
        out_cap = (out_len + n + 1) * 2 + 4096;
        out = realloc(out, out_cap);
    }
    va_start(ap, fmt);
    vsnprintf(out + out_len, n + 1, fmt, ap);
    va_end(ap);
    out_len += n;
}

/* ---- keys: make shot's script, played by its own thread from now on --------------------------- */
#define XK_RETURN 0xFF0D
#define XK_ESCAPE 0xFF1B
#define XK_TAB    0xFF09
#define XK_BACKSP 0xFF08
#define XK_DELETE 0xFFFF
#define XK_LEFT   0xFF51
#define XK_UP     0xFF52
#define XK_RIGHT  0xFF53
#define XK_DOWN   0xFF54

static uint64_t cursor;                 /* the frame the next key command starts at */
static volatile int keys_busy;
static char *keys_script;
static pthread_mutex_t keys_lock = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t keys_cond = PTHREAD_COND_INITIALIZER;
static char key_err[128];

/* frames count only while the machine runs: a stopped machine holds the keys too */
static void wait_until(uint64_t f)
{
    while (frame_now() < f && !quit_req)
        msleep(2);
}

static void press(uint32_t keysym, uint32_t ch, int ctrl, int shift, int n)
{
    wait_until(cursor);
    apple2session_key(S, 1, keysym, ch, ctrl, shift);
    cursor += n;
    wait_until(cursor);
    apple2session_key(S, 0, keysym, ch, ctrl, shift);
    cursor += 3;
}

static int shifted(int c)
{
    /* the emulator starts with Caps Lock on: letters come out upper case, with Shift lower case */
    return (c >= 'a' && c <= 'z') || (c && strchr("!@#$%^&*()_+{}|:\"<>?~", c) != NULL);
}

static int key_named(const char *name, int n)
{
    static const struct { const char *name; uint32_t sym; uint32_t ch; } k[] = {
        { "RETURN", XK_RETURN, 0 }, { "ESC", XK_ESCAPE, 0 }, { "TAB", XK_TAB, 0 },
        { "BACKSPACE", XK_BACKSP, 0 }, { "DELETE", XK_DELETE, 0 }, { "LEFT", XK_LEFT, 0 },
        { "RIGHT", XK_RIGHT, 0 }, { "UP", XK_UP, 0 }, { "DOWN", XK_DOWN, 0 },
        { "SPACE", ' ', ' ' }, { "SEMICOLON", ';', ';' },   /* ';' separates the script's commands */
    };
    for (size_t i = 0; i < sizeof k / sizeof k[0]; i++)
        if (strcasecmp(name, k[i].name) == 0) { press(k[i].sym, k[i].ch, 0, 0, n); return 0; }
    if (strncasecmp(name, "CTRL-", 5) == 0 && name[5] && !name[6]) {
        press(name[5] | 0x20, 0, 1, 0, n);  /* the core resolves Ctrl combos from the lower-case key */
        return 0;
    }
    if (name[0] && !name[1]) { press((unsigned char)name[0], (unsigned char)name[0], 0, shifted(name[0]), n); return 0; }
    snprintf(key_err, sizeof key_err, "unknown key: %s", name);
    return -1;
}

static int joy(const char *dir, int n)
{
    static const struct { const char *d; float x, y; } j[] = {
        { "center", 0, 0 }, { "left", -1, 0 }, { "right", 1, 0 }, { "up", 0, -1 }, { "down", 0, 1 },
        { "upleft", -1, -1 }, { "upright", 1, -1 }, { "downleft", -1, 1 }, { "downright", 1, 1 },
    };
    for (size_t i = 0; i < sizeof j / sizeof j[0]; i++)
        if (strcasecmp(dir, j[i].d) == 0) {
            wait_until(cursor);
            apple2session_paddle(S, j[i].x, j[i].y);
            cursor += n;
            wait_until(cursor);
            apple2session_paddle(S, 0, 0);
            cursor += 3;
            return 0;
        }
    snprintf(key_err, sizeof key_err, "unknown direction: %s", dir);
    return -1;
}

static void run_script(char *script)
{
    char *save = NULL;
    for (char *cmd = strtok_r(script, ";", &save); cmd; cmd = strtok_r(NULL, ";", &save)) {
        while (*cmd == ' ') cmd++;
        if (!*cmd) continue;
        char word[16] = "", a1[64] = "";
        int n = -1;
        if (strncmp(cmd, "type ", 5) == 0) {
            for (const char *p = cmd + 5; *p; p++)
                press((unsigned char)*p, (unsigned char)*p, 0, shifted(*p), 3);
            continue;
        }
        sscanf(cmd, "%15s %63s %d", word, a1, &n);
        if (strcmp(word, "wait") == 0)        cursor += atoi(a1);
        else if (strcmp(word, "key") == 0)  { if (key_named(a1, n > 0 ? n : 3)) return; }
        else if (strcmp(word, "joy") == 0)  { if (joy(a1, n > 0 ? n : 10)) return; }
        else if (strcmp(word, "button") == 0) {
            int b = atoi(a1);
            wait_until(cursor);
            apple2session_paddle_button(S, b, 1);
            cursor += n > 0 ? n : 10;
            wait_until(cursor);
            apple2session_paddle_button(S, b, 0);
            cursor += 3;
        } else {
            snprintf(key_err, sizeof key_err, "unknown key command: %s", word);
            return;
        }
    }
}

static void *keys_thread(void *arg)
{
    (void)arg;
    for (;;) {
        pthread_mutex_lock(&keys_lock);
        while (!keys_script)
            pthread_cond_wait(&keys_cond, &keys_lock);
        char *s = keys_script;
        keys_script = NULL;
        pthread_mutex_unlock(&keys_lock);
        key_err[0] = 0;
        cursor = frame_now();
        run_script(s);
        wait_until(cursor);
        free(s);
        keys_busy = 0;
    }
    return NULL;
}

/* ---- the screen -------------------------------------------------------------------------------- */
static void png_chunk(FILE *f, const char *type, const unsigned char *d, uint32_t n)
{
    unsigned char hdr[8] = { n >> 24, n >> 16, n >> 8, n, type[0], type[1], type[2], type[3] };
    uLong crc = crc32(crc32(0, hdr + 4, 4), d, n);
    unsigned char c[4] = { crc >> 24, crc >> 16, crc >> 8, crc };
    fwrite(hdr, 1, 8, f); fwrite(d, 1, n, f); fwrite(c, 1, 4, f);
}

static uint32_t px[APPLE2SESSION_FB_MAX_WIDTH * APPLE2SESSION_FB_MAX_HEIGHT];

static int write_png(const char *path)
{
    uint64_t serial = 0;
    int w = 0, h = 0;
    if (!apple2session_copy_frame(S, px, &serial, &w, &h))
        return -1;
    size_t rawn = (size_t)h * (1 + 3 * w);
    unsigned char *raw = malloc(rawn), *z;
    uLongf zn = compressBound(rawn);
    z = malloc(zn);
    for (int y = 0; y < h; y++) {
        unsigned char *r = raw + (size_t)y * (1 + 3 * w);
        r[0] = 0;
        for (int x = 0; x < w; x++) {
            uint32_t p = px[y * w + x];
            r[1 + 3 * x] = p >> 16; r[2 + 3 * x] = p >> 8; r[3 + 3 * x] = p;
        }
    }
    compress2(z, &zn, raw, rawn, 6);
    FILE *f = fopen(path, "wb");
    if (!f) { free(raw); free(z); return -1; }
    fwrite("\x89PNG\r\n\x1a\n", 1, 8, f);
    unsigned char ihdr[13] = { w >> 24, w >> 16, w >> 8, w, h >> 24, h >> 16, h >> 8, h, 8, 2, 0, 0, 0 };
    png_chunk(f, "IHDR", ihdr, 13);
    png_chunk(f, "IDAT", z, zn);
    png_chunk(f, "IEND", NULL, 0);
    fclose(f);
    free(raw); free(z);
    return 0;
}

/* the //e character set: $80-$FF normal, $00-$3F inverse; $40-$7F flashing, or with ALTCHAR on
 * MouseText ($40-$5F, shown as '-': mostly lines and frames) and inverse lower case ($60-$7F) */
static int altchar;

static char screen_char(uint8_t b)
{
    int c = b & 0x7f;
    if (b < 0x80) {
        if (altchar && b >= 0x60) c = b;
        else if (altchar && b >= 0x40) c = '-';
        else c = (b & 0x3f) < 0x20 ? (b & 0x3f) + 0x40 : (b & 0x3f);
    }
    return c >= 0x20 && c < 0x7f ? c : ' ';
}

static void text_screen(int cols80)
{
    int used = 0, aux = apple2debug_bank_parse("aux:", &used);
    static char io[8192];
    apple2debug_io_state(D, io, sizeof io);
    altchar = strstr(io, "ALTCHAR on") != NULL;
    for (int row = 0; row < 24; row++) {
        uint16_t a = 0x400 + (row % 8) * 0x80 + (row / 8) * 0x28;
        uint8_t m[40], x[40];
        char line[81];
        int n = 0;
        apple2debug_read(D, a, m, 40);
        if (cols80) {
            if (aux < 0 || apple2debug_read_bank(D, aux, a, x, 40) != 40)
                memset(x, 0xA0, 40);
            for (int i = 0; i < 40; i++) {
                line[n++] = screen_char(x[i]);   /* aux holds the even columns */
                line[n++] = screen_char(m[i]);
            }
        } else {
            for (int i = 0; i < 40; i++)
                line[n++] = screen_char(m[i]);
        }
        while (n > 0 && line[n - 1] == ' ') n--;
        line[n] = 0;
        say("%s\n", line);
    }
}

/* ---- booting ----------------------------------------------------------------------------------- */
/* fnconfig.ini: CONFIG off and the disk in drive slot 1 from host slot 1 (the SD card), or CONFIG
 * on and no mounts. Other lines stay as they are. */
static int set_boot_disk(const char *ini, const char *disk)
{
    FILE *f = fopen(ini, "r");
    if (!f) return -1;
    char *buf = NULL, line[512];
    size_t bufn = 0;
    FILE *o = open_memstream(&buf, &bufn);
    int skip = 0;
    while (fgets(line, sizeof line, f)) {
        if (line[0] == '[') skip = strncmp(line, "[Mount", 6) == 0;
        if (skip) continue;
        if (strncmp(line, "configenabled=", 14) == 0)
            fprintf(o, "configenabled=%d\n", disk ? 0 : 1);
        else
            fputs(line, o);
    }
    if (disk) fprintf(o, "\n[Mount1]\nhostslot=1\npath=/%s\nmode=r\n", disk);
    fclose(o); fclose(f);
    f = fopen(ini, "w");
    if (!f) { free(buf); return -1; }
    fwrite(buf, 1, bufn, f);
    fclose(f);
    free(buf);
    return 0;
}

static int port_free(int port)
{
    int fd = socket(AF_INET, SOCK_STREAM, 0), one = 1, ok;
    struct sockaddr_in a = { .sin_family = AF_INET, .sin_port = htons(port) };
    a.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    setsockopt(fd, SOL_SOCKET, SO_REUSEADDR, &one, sizeof one);
    ok = bind(fd, (struct sockaddr *)&a, sizeof a) == 0;
    close(fd);
    return ok;
}

/* power off, the disk into the config, power on: the attached debugger stops the new machine at
 * its first instruction */
static int boot(const char *disk)
{
    if (apple2session_is_running(S))
        apple2session_stop(S);
    if (set_boot_disk(fnini, disk))
        return -1;
    if (apple2session_start(S, &opts) != 0)
        return -1;
    D = apple2session_debugger(S);
    apple2debug_attach(D);
    for (int i = 0; i < 200 && !apple2debug_is_stopped(D); i++)
        msleep(5);
    return 0;
}

/* ---- commands ---------------------------------------------------------------------------------- */
static void state(void)
{
    char why[160];
    int addr = -1;
    apple2debug_stop_reason(D, why, sizeof why, &addr);
    apple2debug_cpu cpu;
    apple2debug_cpu_get(D, &cpu);
    say("state %s\n", apple2debug_is_stopped(D) ? "stopped" : "running");
    say("reason %s\n", why);
    say("pc %04x\n", cpu.pc);
    say("frame %llu\n", (unsigned long long)frame_now());
    say("keys %d\n", keys_busy);
    say("fujinet %s\n", apple2session_fujinet_link(S) ? "up" : "down");
}

static int wait_stopped(int ms)
{
    for (int i = 0; i < ms / 5 && !apple2debug_is_stopped(D); i++)
        msleep(5);
    return apple2debug_is_stopped(D);
}

static void command(char *c)
{
    char *arg = strchr(c, ' ');
    if (arg) *arg++ = 0; else arg = c + strlen(c);

    if (!strcmp(c, "status")) {
        say("ok\n");
        state();
    } else if (!strcmp(c, "dbg")) {
        static char buf[1 << 18];
        int n = apple2debug_command(D, arg, buf, sizeof buf - 1);
        buf[n < 0 ? 0 : n] = 0;
        say("ok\n%s", buf);
        if (n > 0 && buf[n - 1] != '\n') say("\n");
    } else if (!strcmp(c, "regs")) {
        apple2debug_cpu r;
        apple2debug_cpu_get(D, &r);
        say("ok\na %02x\nx %02x\ny %02x\np %02x\nsp %04x\npc %04x\n", r.a, r.x, r.y, r.p, r.sp, r.pc);
        say("flags %c%c-%c%c%c%c%c\n", r.nf ? 'N' : '-', r.vf ? 'V' : '-', r.bf ? 'B' : '-',
            r.df ? 'D' : '-', r.if_ ? 'I' : '-', r.zf ? 'Z' : '-', r.cf ? 'C' : '-');
        say("cycles %llu\nline %d\nframe %u\ncpu %s%s\n", (unsigned long long)r.cycles, r.line, r.frame,
            r.is_65c02 ? "65C02" : "6502", r.jammed ? " (jammed)" : "");
    } else if (!strcmp(c, "peek")) {
        unsigned a, n;
        if (sscanf(arg, "%x %x", &a, &n) != 2 || a > 0xFFFF || n > 0x10000) { say("err peek ADDR LEN (hex)\n"); return; }
        if (a + n > 0x10000) n = 0x10000 - a;
        static uint8_t b[0x10000];
        apple2debug_read(D, a, b, n);
        say("ok\n");
        for (unsigned i = 0; i < n; i++) say("%02x", b[i]);
        say("\n");
    } else if (!strcmp(c, "stop")) {
        apple2debug_stop(D);
        wait_stopped(1000);
        say("ok\n");
        state();
    } else if (!strcmp(c, "go")) {
        if (apple2debug_is_stopped(D)) apple2debug_resume(D);
        say("ok\n");
    } else if (!strcmp(c, "frames")) {
        long n = atol(arg);
        uint64_t end = frame_now() + (n > 0 ? n : 1);
        if (apple2debug_is_stopped(D)) apple2debug_resume(D);
        pthread_mutex_unlock(&lock);
        while (frame_now() < end && !apple2debug_is_stopped(D) && !quit_req)
            msleep(2);
        pthread_mutex_lock(&lock);
        if (!apple2debug_is_stopped(D)) {
            apple2debug_stop(D);
            wait_stopped(1000);
        }
        say("ok\n");
        state();
    } else if (!strcmp(c, "wait")) {
        int ms = atoi(arg);
        pthread_mutex_unlock(&lock);
        wait_stopped(ms);
        pthread_mutex_lock(&lock);
        say("ok\n");
        state();
    } else if (!strcmp(c, "keys")) {
        pthread_mutex_lock(&keys_lock);
        if (keys_busy) {
            pthread_mutex_unlock(&keys_lock);
            say("err keys are still being played\n");
            return;
        }
        keys_busy = 1;
        keys_script = strdup(arg);
        pthread_cond_signal(&keys_cond);
        pthread_mutex_unlock(&keys_lock);
        say("ok\n");
    } else if (!strcmp(c, "keysbusy")) {
        say("ok\n%d\n%s\n", keys_busy, key_err);
    } else if (!strcmp(c, "shot")) {
        if (write_png(arg)) say("err cannot write %s\n", arg); else say("ok\n");
    } else if (!strcmp(c, "text")) {
        say("ok\n");
        text_screen(0);
    } else if (!strcmp(c, "text80")) {
        say("ok\n");
        text_screen(1);
    } else if (!strcmp(c, "boot")) {
        if (keys_busy) { say("err keys are still being played\n"); return; }
        if (boot(*arg ? arg : NULL)) { say("err boot failed: %s\n", apple2session_last_error(S)); return; }
        say("ok\n");
        state();
    } else if (!strcmp(c, "reset")) {
        int was = apple2debug_is_stopped(D);
        if (was) apple2debug_resume(D);
        apple2session_reset(S, !strcmp(arg, "cold"));
        say("ok\n");
    } else if (!strcmp(c, "fujinet")) {
        static char log[1 << 16];
        int n = apple2session_fujinet_copy_log(S, log, sizeof log - 1);
        log[n < 0 ? 0 : n] = 0;
        say("ok\n%s\n", log);
    } else {
        say("err unknown command '%s'\n", c);
    }
}

/* ---- the socket -------------------------------------------------------------------------------- */
static void reply(int fd, const char *s, size_t n)
{
    while (n) {
        ssize_t k = write(fd, s, n);
        if (k <= 0) return;
        s += k; n -= k;
    }
}

static void client(int fd)
{
    FILE *in = fdopen(dup(fd), "r");
    char *line = NULL;
    size_t cap = 0;
    ssize_t n;
    while ((n = getline(&line, &cap, in)) > 0) {
        while (n && (line[n - 1] == '\n' || line[n - 1] == '\r')) line[--n] = 0;
        if (!strcmp(line, "quit")) {
            reply(fd, "ok\n.\n", 5);
            quit_req = 1;
            break;
        }
        pthread_mutex_lock(&lock);
        out_len = 0;
        command(line);
        say(".\n");
        char *copy = malloc(out_len);
        memcpy(copy, out, out_len);
        size_t len = out_len;
        pthread_mutex_unlock(&lock);
        reply(fd, copy, len);
        free(copy);
    }
    free(line);
    fclose(in);
}

static void *server(void *path)
{
    int s = socket(AF_UNIX, SOCK_STREAM, 0);
    struct sockaddr_un a = { .sun_family = AF_UNIX };
    snprintf(a.sun_path, sizeof a.sun_path, "%s", (const char *)path);
    unlink(a.sun_path);
    mode_t um = umask(077);             /* the socket: owner only */
    int bad = s < 0 || bind(s, (struct sockaddr *)&a, sizeof a) || listen(s, 1);
    umask(um);
    if (bad) die("socket: ", strerror(errno));
    printf("a2ctl: listening on %s\n", a.sun_path);
    fflush(stdout);
    while (!quit_req) {
        int fd = accept(s, NULL, NULL);
        if (fd < 0) continue;
        client(fd);
        close(fd);
        if (quit_req) break;
        /* the agent has gone: no breakpoints left behind, a stopped machine runs on */
        pthread_mutex_lock(&lock);
        char tmp[256];
        apple2debug_breakpoint_clear(D);
        apple2debug_command(D, "trace off", tmp, sizeof tmp);
        if (apple2debug_is_stopped(D)) apple2debug_resume(D);
        pthread_mutex_unlock(&lock);
    }
    unlink(a.sun_path);
    return NULL;
}

/* ---- the window (optional, main thread) -------------------------------------------------------- */
static const char shift_us[] = "`~1!2@3#4$5%6^7&8*9(0)-_=+[{]}\\|;:'\",<.>/?";

static void window_key(const SDL_KeyboardEvent *e)
{
    SDL_Keycode k = e->key;
    int ctrl = (e->mod & SDL_KMOD_CTRL) != 0, shift = (e->mod & SDL_KMOD_SHIFT) != 0;
    uint32_t sym = 0, ch = 0;
    switch (k) {
    case SDLK_RETURN: case SDLK_KP_ENTER: sym = XK_RETURN; break;
    case SDLK_ESCAPE: sym = XK_ESCAPE; break;
    case SDLK_TAB: sym = XK_TAB; break;
    case SDLK_BACKSPACE: sym = XK_BACKSP; break;
    case SDLK_DELETE: sym = XK_DELETE; break;
    case SDLK_LEFT: sym = XK_LEFT; break;
    case SDLK_RIGHT: sym = XK_RIGHT; break;
    case SDLK_UP: sym = XK_UP; break;
    case SDLK_DOWN: sym = XK_DOWN; break;
    default:
        if (k >= 0x20 && k < 0x7f) {
            sym = ch = (uint32_t)k;
            if (shift && !(k >= 'a' && k <= 'z'))
                for (const char *p = shift_us; *p; p += 2)
                    if (*p == (char)k) { sym = ch = (unsigned char)p[1]; break; }
            if (ctrl) { sym = k | 0x20; ch = 0; }
        }
    }
    if (!sym) return;
    if (ctrl && e->down && (k == SDLK_F12 || k == SDLK_BACKSPACE)) return;
    apple2session_key(S, e->down, sym, ch, ctrl, shift);
}

static void window_loop(void)
{
    if (!SDL_InitSubSystem(SDL_INIT_VIDEO)) die("SDL video: ", SDL_GetError());
    SDL_Window *win = SDL_CreateWindow("Apple II - make mcp", 560 * 2, 384 * 2, SDL_WINDOW_RESIZABLE);
    SDL_Renderer *r = win ? SDL_CreateRenderer(win, NULL) : NULL;
    if (!r) die("SDL window: ", SDL_GetError());
    SDL_SetRenderVSync(r, 1);
    SDL_SetRenderLogicalPresentation(r, 560, 384, SDL_LOGICAL_PRESENTATION_LETTERBOX);
    SDL_Texture *t = NULL;
    int tw = 0, th = 0;
    static uint32_t fb[APPLE2SESSION_FB_MAX_WIDTH * APPLE2SESSION_FB_MAX_HEIGHT];
    uint64_t serial = 0;
    while (!quit_req) {
        SDL_Event e;
        while (SDL_PollEvent(&e)) {
            if (e.type == SDL_EVENT_QUIT) quit_req = 1;
            else if (e.type == SDL_EVENT_KEY_DOWN || e.type == SDL_EVENT_KEY_UP) {
                if (e.type == SDL_EVENT_KEY_DOWN && e.key.key == SDLK_F12)
                    apple2session_reset(S, (e.key.mod & SDL_KMOD_SHIFT) != 0);
                else
                    window_key(&e.key);
            }
        }
        int w, h;
        if (apple2session_is_running(S) && apple2session_copy_frame(S, fb, &serial, &w, &h)) {
            if (!t || w != tw || h != th) {
                if (t) SDL_DestroyTexture(t);
                t = SDL_CreateTexture(r, SDL_PIXELFORMAT_XRGB8888, SDL_TEXTUREACCESS_STREAMING, w, h);
                tw = w; th = h;
                SDL_SetRenderLogicalPresentation(r, w, h, SDL_LOGICAL_PRESENTATION_LETTERBOX);
            }
            SDL_UpdateTexture(t, NULL, fb, w * 4);
        }
        SDL_SetRenderDrawColor(r, 0, 0, 0, 255);
        SDL_RenderClear(r);
        if (t) SDL_RenderTexture(r, t, NULL, NULL);
        SDL_RenderPresent(r);
    }
}

/* ---- main -------------------------------------------------------------------------------------- */
int main(int argc, char **argv)
{
    if (argc < 5 || argc > 6) {
        fprintf(stderr, "usage: a2ctl CONFIG_DIR DATA_DIR RUNTIME_SRC SOCKET [DISK_NAME]\n");
        return 2;
    }
    signal(SIGPIPE, SIG_IGN);
    int window = getenv("A2CTL_WINDOW") && atoi(getenv("A2CTL_WINDOW"));
    const char *disk = argc > 5 && argv[5][0] ? argv[5] : NULL;
    /* a2ctl that has just quit may still be closing its FujiNet: wait up to 5 s */
    for (int i = 0; i < 50 && (!port_free(APPLE2SESSION_SLIP_PORT) || !port_free(APPLE2SESSION_WEBUI_PORT)); i++)
        msleep(100);
    if (!port_free(APPLE2SESSION_SLIP_PORT) || !port_free(APPLE2SESSION_WEBUI_PORT)) {
        fprintf(stderr, "a2ctl: port %d or %d is in use - is FujiNet Go (make run) or make shot still running?\n",
                APPLE2SESSION_SLIP_PORT, APPLE2SESSION_WEBUI_PORT);
        return 1;
    }
    apple2session_paths paths = { argv[1], argv[2], NULL, argv[3] };
    S = apple2session_new(&paths);
    if (!S) die("cannot create the session", NULL);
    apple2session_default_opts(S, &opts);
    opts.enable_audio = window;
    opts.enable_gamepad = 0;
    opts.enable_fujinet = 1;
    opts.external_fujinet = 0;
    data_dir_path = apple2session_data_path(S);
    static char ini[1024];
    snprintf(ini, sizeof ini, "%s/fujinet/fnconfig.ini", data_dir_path);
    fnini = ini;
    /* the config is read by FujiNet when it starts: provisioned on the first run by a start/stop */
    if (access(fnini, F_OK) != 0) {
        if (apple2session_start(S, &opts) != 0) die("start failed: ", apple2session_last_error(S));
        apple2session_stop(S);
    }
    if (boot(disk)) die("start failed: ", apple2session_last_error(S));
    apple2debug_resume(D);

    pthread_t th;
    pthread_create(&th, NULL, keys_thread, NULL);
    pthread_create(&th, NULL, server, argv[4]);
    if (window)
        window_loop();
    else
        while (!quit_req) msleep(50);
    unlink(argv[4]);
    apple2debug_detach(D);
    apple2session_stop(S);
    apple2session_free(S);
    return 0;
}
