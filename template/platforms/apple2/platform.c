/* The Apple //e's machine layer (cc65's 40-column text console): the rp_ calls of
 * retro_platform.h. */
#include <apple2enh.h>
#include <conio.h>
#include <string.h>
#include "retro_platform.h"

unsigned char rp_init(void)
{
    videomode(VIDEOMODE_40COL);
    clrscr();
    cursor(0);
    return RP_OK | RP_NO_NETWORK;       /* no network calls in this start; fujinet-lib adds them */
}

void rp_exit(void)
{
    /* At its end a ProDOS SYS program goes back to ProDOS, which clears the screen for its own
       program selector: wait for a key first, so that the last screen stays readable. */
    cputs("\r\n(A KEY ENDS THE PROGRAM)");
    cgetc();
}

void rp_clear(void)
{
    clrscr();
}

/* cc65's console does not scroll: past the last line it goes back to the top line (libsrc/apple2/
   cputc.s, newline). The lines are moved by hand. Text page 1 is not linear: row y starts at
   $400 + (y & 7) * $80 + (y / 8) * $28 (Apple IIe Technical Reference Manual p.66); a space in
   normal text is $A0. */
static unsigned char *text_line(unsigned char y)
{
    return (unsigned char *)(0x400 + (y & 7) * 0x80 + (y >> 3) * 0x28);
}

static void scroll_up(void)
{
    unsigned char y;

    for (y = 0; y < 23; ++y)
        memcpy(text_line(y), text_line(y + 1), 40);
    memset(text_line(23), 0xA0, 40);
}

static void next_line(void)
{
    if (wherey() >= 23) {
        scroll_up();
        gotoxy(0, 23);
    } else
        gotoxy(0, wherey() + 1);
}

void rp_print(const char *s)
{
    for (; *s; ++s) {
        if (*s == '\n')
            next_line();
        else if (wherex() == 39 && wherey() >= 23) {
            cputc(*s);                  /* the last cell: print it, then scroll, not wrap */
            scroll_up();
            gotoxy(0, 23);
        } else
            cputc(*s);
    }
}

/* the keyboard's codes -> the codes of retro_platform.h */
static unsigned char key_code(unsigned char c)
{
    switch (c) {
    case CH_CURS_UP:    return RP_KEY_UP;
    case CH_CURS_DOWN:  return RP_KEY_DOWN;
    case CH_CURS_LEFT:  return RP_KEY_LEFT;
    case CH_CURS_RIGHT: return RP_KEY_RIGHT;
    case CH_DEL:        return RP_KEY_DEL;
    case CH_ENTER:      return RP_KEY_ENTER;
    case CH_ESC:        return RP_KEY_ESC;
    }
    if (c >= 'a' && c <= 'z')
        return c - 'a' + 'A';
    return c;
}

unsigned char rp_key(void)
{
    return kbhit() ? key_code(cgetc()) : RP_KEY_NONE;
}

unsigned char rp_wait_key(void)
{
    return key_code(cgetc());           /* the Apple's joystick (paddles) does not type keys */
}
