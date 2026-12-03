"""
👑🐾 Solo Leveling & Desktop Companion Suite — Windows 10 Professional Edition
Unified Flagship Desktop Companion featuring:
- 🐜 Shadow Marshal Beru (Dynamic flight, cyan soulfire, tears of devotion, royal praise)
- 🗡️ Blood-Red Commander Igris (Marching stride, crimson soulfire, knightly fealty)
- 🐱 Cute Calico Cat (Pointy ears, twitching whiskers, emerald eyes, purring, bat paws)
- 🕷️ The Amazing Spider-Man (Web throwing thwip!, web swinging, wall crawling on screen edges)
- 🐶 Cute Golden Puppy (4x AA procedural renderer, wagging tail, floppy ears, sweet woofs)
- 🤖 Pip (spring-animated robot with six actions and six finishes)
- 🪟 Windows 10 Light Mode Context Menu (Snug submenu alignment, 1px border, hover highlight, checkmarks)
- ⏰ Configurable Reminder System (15m, 30m, 45m, 60m intervals for Water, Posture, Eye Relief, Walk, Coffee)
- 💬 Full-Display Speech Bubbles (Dynamic bounding box, multi-line auto-wrap, zero word clipping)
- 👤 Professional System Tray Menu (Grouped Character submenu, Reminders submenu, live status)
- 🛡️ Awake mode keeps Windows and the display awake
- ⌨️ Global Hotkeys: Ctrl+B (Awake Mode / Shadow Domain), Ctrl+Shift+Q (Hide / Show)
"""

import tkinter as tk
from tkinter import messagebox, ttk
import random
import math
import time
import threading
import sys
import os
import json
import argparse
from collections import deque
from pathlib import Path

from PIL import Image, ImageDraw, ImageTk, ImageFont
import pystray

from companion_reminders import CARE_LABELS, SNOOZE_MINUTES, CareSchedule, read_care_preferences
from companion_settings import SettingsWindow
from companion_robot import DEFAULT_FINISH, ROBOT_ACTIONS, ROBOT_FINISHES, render_pip
from companion_windows import (
    AwakeMode, CompanionInstance, GlobalHotkeys, HOTKEY_DEFAULTS, enable_monitor_dpi_awareness,
    move_window, nearest_work_area, work_areas,
)
from desktop_puppy import PuppyRenderer

# ══════════════════════════════════════════════════════════════════════
#  WINDOWS 10 LIGHT MODE CONTEXT MENU (SNUG SUBMENU POSITIONING)
# ══════════════════════════════════════════════════════════════════════

class Win10LightContextMenu:
    """
    Authentic Windows 10 Light Mode Context Menu.
    - Crisp surface (#FCFCFC / #F3F3F3) with 1px border (#C8C8C8)
    - Classic Windows 10 hover selection highlight (#E5E5E5)
    - High-contrast typography (Segoe UI, #111111)
    - Windows Blue accent (#0078D7) for checkmarks and headers
    - Pixel-perfect submenu positioning immediately adjacent to hovered row (no jumping!)
    - Auto-dismiss on click-outside or Escape
    """
    BG_COLOR        = "#FCFCFC"
    BORDER_COLOR    = "#C8C8C8"
    HOVER_BG        = "#E5E5E5"
    TEXT_COLOR      = "#111111"
    TEXT_MUTED      = "#555555"
    ACCENT_BLUE     = "#0078D7"
    SEPARATOR_COLOR = "#E2E2E2"

    def __init__(self, master, items, is_submenu=False, parent_menu=None):
        self.master = master
        self.items = items
        self.is_submenu = is_submenu
        self.parent_menu = parent_menu
        self.active_submenu = None
        self.active_submenu_item = None
        self.master_click_binding = None
        self.focus_check = None

        self.win = tk.Toplevel(master)
        self.win.withdraw()
        self.win.wm_overrideredirect(True)
        self.win.attributes("-topmost", True)
        self.win.configure(bg=self.BORDER_COLOR)

        self.container = tk.Frame(self.win, bg=self.BG_COLOR, padx=2, pady=3)
        self.container.pack(fill="both", expand=True, padx=1, pady=1)

        self._build_items()

        if not is_submenu:
            self.win.bind("<Escape>", lambda e: self.dismiss_all())
            self.master_click_binding = self.master.bind("<Button-1>", self._on_master_click, add="+")
            self.win.bind("<FocusOut>", self._on_focus_out)

    def _build_items(self):
        for item in self.items:
            itype = item.get("type")
            if itype == "separator":
                sep = tk.Frame(self.container, bg=self.SEPARATOR_COLOR, height=1)
                sep.pack(fill="x", padx=6, pady=3)
                continue

            if itype == "header":
                hdr_frame = tk.Frame(self.container, bg="#F0F0F0", padx=6, pady=4)
                hdr_frame.pack(fill="x", pady=(0, 2))
                
                # App icon thumbnail if provided
                icon_img = item.get("icon_img")
                if icon_img:
                    icon_lbl = tk.Label(hdr_frame, image=icon_img, bg="#F0F0F0")
                    icon_lbl.image = icon_img
                    icon_lbl.pack(side="left", padx=(0, 6))

                txt_frame = tk.Frame(hdr_frame, bg="#F0F0F0")
                txt_frame.pack(side="left", fill="both", expand=True)

                lbl_top = tk.Label(txt_frame, text=item.get("title", ""), bg="#F0F0F0",
                                   fg=self.ACCENT_BLUE, font=("Segoe UI", 8, "bold"), anchor="w")
                lbl_top.pack(fill="x")
                if "subtitle" in item:
                    lbl_sub = tk.Label(txt_frame, text=item.get("subtitle", ""), bg="#F0F0F0",
                                       fg=self.TEXT_MUTED, font=("Segoe UI", 7), anchor="w")
                    lbl_sub.pack(fill="x")
                continue

            row = tk.Frame(self.container, bg=self.BG_COLOR, padx=6, pady=3, cursor="arrow")
            row.pack(fill="x", pady=1)

            # Left icon (fixed width column)
            icon_lbl = tk.Label(row, text=item.get("icon", " "), bg=self.BG_COLOR,
                                fg=self.TEXT_COLOR, font=("Segoe UI Emoji", 10), width=2, anchor="center")
            icon_lbl.pack(side="left", padx=(2, 6))

            # Center text
            txt_lbl = tk.Label(row, text=item.get("label", ""), bg=self.BG_COLOR,
                               fg=self.TEXT_COLOR, font=("Segoe UI", 9), anchor="w")
            txt_lbl.pack(side="left", fill="x", expand=True)

            # Right badge / checkmark / chevron
            right_text = ""
            right_color = self.TEXT_MUTED
            if item.get("submenu"):
                right_text = "›"
            elif item.get("checked"):
                right_text = "✓"
                right_color = self.ACCENT_BLUE
            elif item.get("shortcut"):
                right_text = item.get("shortcut")

            right_lbl = tk.Label(row, text=right_text, bg=self.BG_COLOR,
                                 fg=right_color, font=("Segoe UI", 8, "bold" if item.get("checked") else "normal"), anchor="e")
            right_lbl.pack(side="right", padx=(10, 4))

            widgets = [row, icon_lbl, txt_lbl, right_lbl]
            for w in widgets:
                w.bind("<Enter>", lambda e, r=row, it=item, ws=widgets: self._on_enter(r, it, ws))
                w.bind("<Leave>", lambda e, r=row, it=item, ws=widgets: self._on_leave(r, it, ws))
                w.bind("<Button-1>", lambda e, it=item, r=row: self._on_click(it, r))

    def _on_enter(self, row, item, widgets):
        for w in widgets:
            w.configure(bg=self.HOVER_BG)
        if item.get("submenu"):
            if self.active_submenu and self.active_submenu_item != item["submenu"]:
                self.active_submenu.destroy()
                self.active_submenu = None
            if not self.active_submenu:
                self._open_submenu(row, item["submenu"])
        else:
            if self.active_submenu:
                self.active_submenu.destroy()
                self.active_submenu = None

    def _on_leave(self, row, item, widgets):
        if not (self.active_submenu and self.active_submenu_item == item.get("submenu")):
            for w in widgets:
                w.configure(bg=self.BG_COLOR)

    def _open_submenu(self, row, sub_items):
        self.active_submenu_item = sub_items
        sub = Win10LightContextMenu(self.master, sub_items, is_submenu=True, parent_menu=self)
        self.active_submenu = sub

        self.win.update_idletasks()
        sub.win.update_idletasks()

        parent_rx = self.win.winfo_rootx()
        parent_rw = self.win.winfo_width()
        row_ry = row.winfo_rooty()

        sub_w = sub.win.winfo_reqwidth()
        sub_h = sub.win.winfo_reqheight()
        area = nearest_work_area(work_areas(self.win), parent_rx, row_ry)

        # Place immediately adjacent to right edge
        if parent_rx + parent_rw + sub_w <= area.right - 8:
            sub_x = parent_rx + parent_rw - 2
        else:
            sub_x = parent_rx - sub_w + 2

        sub_y = row_ry - 2
        sub.show(*area.clamp(sub_x, sub_y, sub_w, sub_h))

    def _on_click(self, item, row):
        if item.get("submenu") and not self.active_submenu:
            self._open_submenu(row, item["submenu"])
        elif command := item.get("command"):
            self.dismiss_all()
            command()

    def show(self, x, y):
        self.win.update_idletasks()
        w = self.win.winfo_reqwidth()
        h = self.win.winfo_reqheight()
        area = nearest_work_area(work_areas(self.win), x, y)
        self.win.deiconify()
        self.win.update_idletasks()
        move_window(self.win, *area.clamp(x, y, w, h))
        self.win.lift()
        if not self.is_submenu:
            self.win.focus_set()

    def _on_master_click(self, event):
        if event.widget.winfo_toplevel() == self.master:
            self.dismiss_all()

    def _on_focus_out(self, event):
        if self.focus_check is None:
            self.focus_check = self.win.after(120, self._check_focus)

    def _check_focus(self):
        self.focus_check = None
        focused = self.win.focus_displayof()
        if focused is None or focused.winfo_toplevel() != self.win:
            self.dismiss_all()

    def dismiss_all(self):
        if self.active_submenu:
            self.active_submenu.destroy()
            self.active_submenu = None
        if self.parent_menu:
            self.parent_menu.dismiss_all()
        else:
            self.destroy()

    def destroy(self):
        if self.active_submenu:
            self.active_submenu.destroy()
            self.active_submenu = None
        if self.master_click_binding is not None:
            self.master.unbind("<Button-1>", self.master_click_binding)
            self.master_click_binding = None
        if self.focus_check is not None:
            self.win.after_cancel(self.focus_check)
            self.focus_check = None
        if self.win.winfo_exists():
            self.win.destroy()

# ══════════════════════════════════════════════════════════════════════
#  PROCEDURAL CUTE CAT RENDERER (Pure Vector Anatomy & Animations)
# ══════════════════════════════════════════════════════════════════════

class CuteCatRenderer:
    """
    Pure procedural 4x supersampled Cute Cat companion.
    No image files needed! Rendered with high precision vectors,
    calico fur patterns, expressive emerald anime eyes, twitching ears,
    chubby whisker pads, swinging tail, and soft pink paw pads.
    """
    AA = 4

    # Palette
    FUR_CREAM     = (255, 242, 230, 255)   # Base creamy soft kitten fur
    FUR_GINGER    = (238, 142, 65, 255)    # Calico ginger patches
    FUR_GINGER_DK = (195, 105, 40, 255)    # Ginger patch shadow
    FUR_SHADOW    = (225, 205, 190, 255)   # Body depth shadow
    FUR_WHITE     = (255, 255, 255, 255)   # Pure white chest & paws
    
    EAR_OUTER     = (238, 142, 65, 255)    # Pointy kitty ear
    EAR_INNER     = (255, 185, 195, 255)   # Soft pink inner ear fluff
    EAR_SHADOW    = (190, 100, 45, 255)

    EYE_EMERALD   = (38, 196, 130, 255)    # Brilliant emerald iris
    EYE_EMERALD_LT= (105, 240, 180, 255)   # Lower iris glow
    EYE_PUPIL     = (20, 22, 28, 255)      # Feline pupil
    EYE_WHITE     = (255, 255, 255, 255)   # High specular sparkle

    NOSE_PINK     = (255, 145, 165, 255)   # Dainty heart nose
    NOSE_SHADOW   = (215, 105, 125, 255)
    
    CHEEK_BLUSH   = (255, 155, 175, 130)   # Rosy cheeks
    PAW_PAD       = (255, 160, 175, 255)   # Cute pink toe beans
    
    COLLAR_RED    = (235, 45, 65, 255)     # Cute red bell collar
    BELL_GOLD     = (255, 218, 55, 255)    # Shiny golden bell
    BELL_SHINE    = (255, 248, 185, 255)
    
    WHISKER_COL   = (255, 255, 255, 220)   # White whiskers
    WHISKER_DK    = (120, 100, 95, 160)    # Shadow whisker

    def __init__(self, w=110, h=105, tcolor="#FF00FF"):
        self.w, self.h = w, h
        self.tcolor = tcolor
        self.aw, self.ah = w * self.AA, h * self.AA
        self.direction = 1
        # Design space: 160 x 150
        self.sx = self.w / 160.0
        self.sy = self.h / 150.0

    def set_size(self, w, h):
        self.w, self.h = w, h
        self.aw, self.ah = w * self.AA, h * self.AA
        self.sx = self.w / 160.0
        self.sy = self.h / 150.0

    def _new(self):
        return Image.new("RGBA", (self.aw, self.ah), (0, 0, 0, 0))

    def _s(self, v):
        return int(v * self.AA)

    def _mx(self, x):
        xm = x * self.sx
        if self.direction == -1:
            xm = self.w - xm
        return self._s(xm)

    def _my(self, y):
        return self._s(y * self.sy)

    def _ell(self, d, cx, cy, rx, ry, fill, outline=None, width=1):
        mcx, mcy = self._mx(cx), self._my(cy)
        mrx, mry = self._s(rx * self.sx), self._s(ry * self.sy)
        box = [mcx - mrx, mcy - mry, mcx + mrx, mcy + mry]
        if outline:
            d.ellipse(box, fill=fill, outline=outline, width=max(1, self._s(width * min(self.sx, self.sy))))
        else:
            d.ellipse(box, fill=fill)

    def _cir(self, d, cx, cy, r, fill, outline=None, width=1):
        self._ell(d, cx, cy, r, r, fill, outline, width)

    def _pol(self, d, pts, fill, outline=None, width=1):
        mapped = [(self._mx(x), self._my(y)) for x, y in pts]
        d.polygon(mapped, fill=fill)
        if outline:
            mapped_closed = mapped + [mapped[0]]
            d.line(mapped_closed, fill=outline, width=max(1, self._s(width * min(self.sx, self.sy))))

    def _line(self, d, pts, fill, width=1.5):
        mapped = [(self._mx(x), self._my(y)) for x, y in pts]
        d.line(mapped, fill=fill, width=max(1, self._s(width * min(self.sx, self.sy))))

    def _arc(self, d, cx, cy, rx, ry, start, end, fill, width=1.5):
        mcx, mcy = self._mx(cx), self._my(cy)
        mrx, mry = self._s(rx * self.sx), self._s(ry * self.sy)
        box = [mcx - mrx, mcy - mry, mcx + mrx, mcy + mry]
        s, e = start, end
        if self.direction == -1:
            s, e = 180 - end, 180 - start
        d.arc(box, s, e, fill=fill, width=max(1, self._s(width * min(self.sx, self.sy))))

    def _render(self, img):
        resized = img.resize((self.w, self.h), Image.LANCZOS)
        tc = self.tcolor.lstrip('#')
        rt, gt, bt = tuple(int(tc[i:i+2], 16) for i in (0, 2, 4))
        bg = Image.new("RGBA", (self.w, self.h), (rt, gt, bt, 255))
        alpha = resized.split()[-1]
        clean_mask = alpha.point(lambda p: 255 if p >= 70 else 0)
        final = Image.composite(resized.convert("RGB"), bg.convert("RGB"), clean_mask)
        return ImageTk.PhotoImage(final)

    def _ground_shadow(self, d, cx=80, cy=136, rx=42, ry=9):
        self._ell(d, cx, cy, rx, ry, (25, 20, 35, 45))
        self._ell(d, cx, cy, rx * 0.72, ry * 0.65, (20, 15, 30, 75))

    def _draw_pointy_ear(self, d, cx, cy, side=-1, twitch=0.0):
        """Cute triangular feline ear with soft pink inner fluff and tufts."""
        s = side
        ex = cx + s * 22
        ey = cy - 20 + twitch
        
        # Outer ear polygon
        ear_pts = [
            (ex - s * 14, ey + 10),
            (ex - s * 3, ey - 22 + twitch),
            (ex + s * 16, ey + 6),
        ]
        self._pol(d, ear_pts, self.EAR_OUTER, outline=self.EAR_SHADOW, width=1.2)

        # Calico patch on one ear
        if s == 1:
            patch_pts = [
                (ex - s * 2, ey - 21 + twitch),
                (ex + s * 15, ey + 5),
                (ex + s * 5, ey - 4)
            ]
            self._pol(d, patch_pts, (75, 45, 35, 255))

        # Inner ear fluff
        inner_pts = [
            (ex - s * 9, ey + 6),
            (ex - s * 2, ey - 14 + twitch),
            (ex + s * 10, ey + 3),
        ]
        self._pol(d, inner_pts, self.EAR_INNER)
        
        # Ear tuft hairs
        self._line(d, [(ex - s * 10, ey + 4), (ex - s * 3, ey - 4)], (255, 255, 255, 220), width=1.5)
        self._line(d, [(ex - s * 6, ey + 7), (ex, ey - 1)], (255, 255, 255, 200), width=1.2)

    def _draw_cat_eye(self, d, ex, ey, r=8.0, blink=0.0, happy=False):
        """Expressive emerald feline eye with crystal glints."""
        if happy or blink > 0.75:
            # Happy smiling arc
            self._arc(d, ex, ey + 1, r * 1.1, r * 0.7, 195, 345, (30, 20, 25, 255), width=2.4)
            self._arc(d, ex + (1 if self.direction == 1 else -1) * 3, ey + 2, r * 0.6, r * 0.4, 210, 330, (30, 20, 25, 255), width=1.8)
            return

        ry = max(1.5, r * (1.0 - blink))
        # Eye socket & dark liner
        self._ell(d, ex, ey, r + 0.8, ry + 0.8, (25, 18, 22, 255))
        # Emerald iris
        self._ell(d, ex, ey, r, ry, self.EYE_EMERALD)
        self._ell(d, ex, ey + 2, r * 0.75, max(1.0, ry * 0.5), self.EYE_EMERALD_LT)
        
        # Feline pupil (almond oval)
        pw = max(1.2, r * 0.45)
        ph = max(1.0, ry * 0.85)
        self._ell(d, ex, ey, pw, ph, self.EYE_PUPIL)
        
        # High-gloss sparkles
        if blink < 0.3:
            self._cir(d, ex - 2.8, ey - 2.5, 2.5, self.EYE_WHITE)
            self._cir(d, ex + 2.5, ey + 2.5, 1.4, (255, 255, 255, 210))
            self._cir(d, ex - 0.5, ey + 3.0, 0.9, (255, 255, 255, 170))

    def _draw_cat_muzzle(self, d, cx, cy):
        """Chubby white whisker pads, heart nose, and delicate whiskers."""
        # Whisker pads
        self._ell(d, cx - 7.5, cy + 4, 9.5, 7.5, self.FUR_WHITE, outline=(230, 215, 205, 255), width=1)
        self._ell(d, cx + 7.5, cy + 4, 9.5, 7.5, self.FUR_WHITE, outline=(230, 215, 205, 255), width=1)
        self._ell(d, cx, cy + 6.5, 5.5, 4.0, (255, 200, 210, 255))

        # Cheek blush
        self._cir(d, cx - 21, cy + 3, 6.0, self.CHEEK_BLUSH)
        self._cir(d, cx + 21, cy + 3, 6.0, self.CHEEK_BLUSH)

        # Sweet smile
        self._arc(d, cx - 5.0, cy + 5.5, 4.5, 3.8, 20, 160, (50, 30, 35, 255), width=1.6)
        self._arc(d, cx + 5.0, cy + 5.5, 4.5, 3.8, 20, 160, (50, 30, 35, 255), width=1.6)

        # Pink nose
        self._pol(d, [(cx - 4.5, cy - 1.0), (cx + 4.5, cy - 1.0), (cx, cy + 3.2)], self.NOSE_PINK, outline=self.NOSE_SHADOW, width=1.0)
        self._cir(d, cx - 1.2, cy - 0.2, 1.2, (255, 255, 255, 220))

        # Real Feline Whiskers (3 on each side)
        for side in (-1, 1):
            wx = cx + side * 14
            self._line(d, [(wx, cy + 2), (wx + side * 22, cy - 3)], self.WHISKER_COL, width=1.2)
            self._line(d, [(wx, cy + 5), (wx + side * 24, cy + 4)], self.WHISKER_COL, width=1.2)
            self._line(d, [(wx, cy + 7), (wx + side * 20, cy + 10)], self.WHISKER_COL, width=1.2)

    def _draw_cat_tail(self, d, bx, by, curl=0.0):
        """Graceful curved feline tail with dynamic waving."""
        rad = math.radians(curl)
        tip_x = bx + 28 + math.sin(rad) * 16
        tip_y = by - 24 - math.cos(rad) * 14
        mid_x = bx + 16 + math.sin(rad) * 6
        mid_y = by - 8

        tail_pts = [
            (bx - 3, by + 4),
            (mid_x - 5, mid_y),
            (tip_x - 3, tip_y - 2),
            (tip_x + 4, tip_y),
            (tip_x + 3, tip_y + 6),
            (mid_x + 5, mid_y + 4),
            (bx + 4, by - 2)
        ]
        self._pol(d, tail_pts, self.FUR_GINGER, outline=self.FUR_GINGER_DK, width=1.1)
        # White tip
        self._cir(d, tip_x, tip_y, 4.8, self.FUR_WHITE)

    def _draw_bell_collar(self, d, cx, cy, wag=0.0):
        """Ruby collar with shiny golden bell."""
        self._ell(d, cx, cy, 21, 6.0, self.COLLAR_RED, outline=(180, 20, 35, 255), width=1.1)
        # Bell
        bx = cx + wag * 0.3
        by = cy + 6.0
        self._cir(d, bx, by, 4.5, self.BELL_GOLD, outline=(180, 140, 20, 255), width=1.0)
        self._cir(d, bx - 1.2, by - 1.2, 1.4, self.BELL_SHINE)
        self._line(d, [(bx - 2.5, by + 1.2), (bx + 2.5, by + 1.2)], (140, 95, 15, 255), width=1.0)

    # ── POSE: SIT ───────────────────────────────────────────
    def draw_sit(self, frame, landing_squash=0.0):
        img = self._new(); d = ImageDraw.Draw(img); cx = 80
        breath = math.sin(frame * 0.22) * 1.5
        tail_wave = math.sin(frame * 0.35) * 14.0
        ear_twitch = math.sin(frame * 0.4) * 1.2 if (frame % 30 < 10) else 0.0

        sq_x = 1.0 + landing_squash * 0.35
        sq_y = 1.0 - landing_squash * 0.25

        self._ground_shadow(d, cx, 136, 44 * sq_x, 9 * sq_y)
        self._draw_cat_tail(d, cx + 22, 106 + breath, curl=tail_wave)

        # Hind legs / loaf base
        self._ell(d, cx - 26, 114, 14 * sq_x, 18 * sq_y, self.FUR_SHADOW)
        self._ell(d, cx + 26, 114, 14 * sq_x, 18 * sq_y, self.FUR_GINGER)

        # Main body
        by = 96 + breath + int(landing_squash * 5)
        self._ell(d, cx, by, 32 * sq_x, 26 * sq_y, self.FUR_CREAM, outline=self.FUR_SHADOW, width=1.1)
        # Calico ginger side patch
        self._ell(d, cx + 14, by - 4, 18, 20, self.FUR_GINGER)
        # White fluffy bib/chest
        self._ell(d, cx, by + 4, 18, 20, self.FUR_WHITE)

        # Front paws
        for lx in (cx - 10, cx + 10):
            self._ell(d, lx, 126, 7.5, 6.0, self.FUR_WHITE, outline=(225, 210, 200, 255), width=1)
            self._cir(d, lx - 2.5, 126.5, 1.2, (255, 175, 190, 255))
            self._cir(d, lx + 2.5, 126.5, 1.2, (255, 175, 190, 255))

        self._draw_bell_collar(d, cx, by - 14, wag=tail_wave * 0.2)

        # Head
        hy = 56 + breath * 0.6 + int(landing_squash * 3)
        self._draw_pointy_ear(d, cx, hy, side=-1, twitch=ear_twitch)
        self._draw_pointy_ear(d, cx, hy, side=1, twitch=-ear_twitch)

        self._ell(d, cx, hy, 29 * sq_x, 25 * sq_y, self.FUR_CREAM, outline=self.FUR_SHADOW, width=1.1)
        # Calico forehead patch
        self._ell(d, cx + 10, hy - 10, 16, 14, self.FUR_GINGER)
        self._ell(d, cx - 12, hy - 12, 11, 9, (80, 50, 40, 255)) # Dark calico spot

        # Eyes & blink
        blink_cycle = (frame % 42)
        blink = 1.0 if 38 <= blink_cycle <= 40 else 0.0
        self._draw_cat_eye(d, cx - 11, hy - 1, r=7.5, blink=blink)
        self._draw_cat_eye(d, cx + 11, hy - 1, r=7.5, blink=blink)

        self._draw_cat_muzzle(d, cx, hy + 9)

        return self._render(img)

    # ── POSE: WALK ──────────────────────────────────────────
    def draw_walk(self, frame, walk_cycle=0.0):
        img = self._new(); d = ImageDraw.Draw(img); cx = 80
        cycle = walk_cycle if walk_cycle != 0.0 else (frame * 0.45)
        step_bob = abs(math.sin(cycle)) * 4.2
        stride = math.sin(cycle) * 14.0
        tail_wave = math.sin(cycle) * 20.0

        self._ground_shadow(d, cx, 136, 45, 9)
        self._draw_cat_tail(d, cx + 22, 102 - step_bob, curl=tail_wave)

        # Back legs walking stride
        self._ell(d, cx - 22 + stride * 0.5, 116, 12, 16, self.FUR_SHADOW)
        self._ell(d, cx + 22 - stride * 0.5, 116, 12, 16, self.FUR_GINGER)

        # Body
        by = 92 - int(step_bob)
        self._ell(d, cx, by, 33, 25, self.FUR_CREAM, outline=self.FUR_SHADOW, width=1.1)
        self._ell(d, cx + 14, by - 4, 18, 20, self.FUR_GINGER)
        self._ell(d, cx, by + 4, 18, 20, self.FUR_WHITE)

        # Front stepping paws
        paw_l_y = 126 + int(stride * 0.4)
        paw_r_y = 126 - int(stride * 0.4)
        self._ell(d, cx - 12 - stride * 0.6, paw_l_y, 7.5, 6.0, self.FUR_WHITE, outline=(225, 210, 200, 255), width=1)
        self._ell(d, cx + 12 + stride * 0.6, paw_r_y, 7.5, 6.0, self.FUR_WHITE, outline=(225, 210, 200, 255), width=1)

        self._draw_bell_collar(d, cx, by - 14, wag=stride * 0.3)

        # Head alert
        hy = 52 - int(step_bob * 0.7)
        self._draw_pointy_ear(d, cx, hy, side=-1, twitch=stride * 0.1)
        self._draw_pointy_ear(d, cx, hy, side=1, twitch=-stride * 0.1)

        self._ell(d, cx, hy, 29, 25, self.FUR_CREAM, outline=self.FUR_SHADOW, width=1.1)
        self._ell(d, cx + 10, hy - 10, 16, 14, self.FUR_GINGER)
        self._ell(d, cx - 12, hy - 12, 11, 9, (80, 50, 40, 255))

        self._draw_cat_eye(d, cx - 11, hy - 1, r=7.5, blink=0.0)
        self._draw_cat_eye(d, cx + 11, hy - 1, r=7.5, blink=0.0)
        self._draw_cat_muzzle(d, cx, hy + 9)

        return self._render(img)

    # ── POSE: PURR ──────────────────────────────────────────
    def draw_purr(self, frame):
        img = self._new(); d = ImageDraw.Draw(img); cx = 80
        purr_rumble = math.sin(frame * 0.9) * 1.5
        tail_wave = math.sin(frame * 0.5) * 18.0

        self._ground_shadow(d, cx, 136, 44, 9)
        self._draw_cat_tail(d, cx + 22, 106 + purr_rumble, curl=tail_wave)

        by = 96 + purr_rumble
        self._ell(d, cx, by, 32, 26, self.FUR_CREAM, outline=self.FUR_SHADOW, width=1.1)
        self._ell(d, cx + 14, by - 4, 18, 20, self.FUR_GINGER)
        self._ell(d, cx, by + 4, 18, 20, self.FUR_WHITE)

        for lx in (cx - 10, cx + 10):
            self._ell(d, lx, 126, 7.5, 6.0, self.FUR_WHITE, outline=(225, 210, 200, 255), width=1)

        self._draw_bell_collar(d, cx, by - 14, wag=tail_wave * 0.3)

        hy = 56 + purr_rumble * 0.7
        self._draw_pointy_ear(d, cx, hy, side=-1, twitch=1.5)
        self._draw_pointy_ear(d, cx, hy, side=1, twitch=-1.5)

        self._ell(d, cx, hy, 29, 25, self.FUR_CREAM, outline=self.FUR_SHADOW, width=1.1)
        self._ell(d, cx + 10, hy - 10, 16, 14, self.FUR_GINGER)
        self._ell(d, cx - 12, hy - 12, 11, 9, (80, 50, 40, 255))

        # Blissful closed eyes
        self._draw_cat_eye(d, cx - 11, hy - 1, r=7.5, happy=True)
        self._draw_cat_eye(d, cx + 11, hy - 1, r=7.5, happy=True)
        self._draw_cat_muzzle(d, cx, hy + 9)

        # Floating heart particles
        for i, off in enumerate([-20, 20]):
            hy_p = (frame * 3 + i * 16) % 40
            alpha = int(max(0, 255 - hy_p * 6.0))
            hx = cx + off + int(math.sin((frame + i * 5) * 0.3) * 6)
            d.text((self._mx(hx), self._my(hy - 26 - hy_p)), "♡", fill=(255, 90, 150, alpha))

        return self._render(img)

    # ── POSE: SLEEP ─────────────────────────────────────────
    def draw_sleep(self, frame):
        img = self._new(); d = ImageDraw.Draw(img); cx = 80
        breath = math.sin(frame * 0.18) * 1.5
        self._ground_shadow(d, cx, 136, 42, 8)
        by = 100 + breath
        self._ell(d, cx, by, 32, 22, self.FUR_CREAM, outline=self.FUR_SHADOW, width=1.1)
        self._ell(d, cx + 12, by - 2, 16, 16, self.FUR_GINGER)
        self._arc(d, cx, by + 4, 30, 16, 10, 190, self.FUR_GINGER, width=4.5)
        self._cir(d, cx - 22, by + 10, 4.5, self.FUR_WHITE)
        hy = 82 + breath * 0.6
        self._draw_pointy_ear(d, cx - 12, hy, side=-1, twitch=0.0)
        self._draw_pointy_ear(d, cx + 12, hy, side=1, twitch=0.0)
        self._ell(d, cx, hy, 22, 18, self.FUR_CREAM, outline=self.FUR_SHADOW, width=1.1)
        self._arc(d, cx - 8, hy + 2, 5, 3, 20, 160, (50, 40, 45, 255), width=1.6)
        self._arc(d, cx + 8, hy + 2, 5, 3, 20, 160, (50, 40, 45, 255), width=1.6)
        self._draw_cat_muzzle(d, cx, hy + 7)
        for i, off in enumerate([-12, 12]):
            zy = (frame * 2 + i * 14) % 36
            alpha = int(max(0, 240 - zy * 6.5))
            zx = cx + off + int(math.sin((frame + i * 4) * 0.3) * 5)
            d.text((self._mx(zx), self._my(hy - 16 - zy)), "z", fill=(140, 180, 255, alpha))
        return self._render(img)


# ══════════════════════════════════════════════════════════════════════
#  PROCEDURAL SPIDER-MAN RENDERER (Pure Vector Marvel Hero Engine)
# ══════════════════════════════════════════════════════════════════════

class SpidermanRenderer:
    """
    Pure procedural 4x supersampled Spider-Man companion.
    No image files needed! Rendered with high precision vectors:
    classic Marvel red & blue suit, full web grid patterns, black chest spider,
    expressive comic eye lenses, Spider-Sense tingling aura, web-swinging,
    wall crawling, and Thwip web blasts.
    """
    AA = 4

    # Palette
    SUIT_RED      = (225, 30, 45, 255)     # Classic Spider-Man red
    SUIT_RED_LT   = (255, 65, 80, 255)     # Highlight red
    SUIT_RED_DK   = (175, 18, 30, 255)     # Shadow red
    
    SUIT_BLUE     = (25, 75, 195, 255)     # Comic royal blue
    SUIT_BLUE_LT  = (50, 115, 240, 255)    # Blue highlight
    SUIT_BLUE_DK  = (14, 42, 115, 255)     # Blue shadow

    LENS_WHITE    = (255, 255, 255, 255)   # Mask lens
    LENS_RIM      = (18, 18, 24, 255)      # Bold black lens frame
    LENS_GLINT    = (210, 245, 255, 210)   # Glass specular glint

    WEB_LINE      = (22, 22, 28, 235)      # Black web grid on suit
    SPIDER_BLACK  = (18, 18, 22, 255)      # Chest spider emblem
    WEB_SILK      = (255, 255, 255, 245)   # Shooting web silk
    WEB_AURA      = (180, 235, 255, 160)   # Web glow aura

    SHADOW_COL    = (20, 20, 35, 70)

    def __init__(self, w=110, h=105, tcolor="#FF00FF"):
        self.w, self.h = w, h
        self.tcolor = tcolor
        self.aw, self.ah = w * self.AA, h * self.AA
        self.direction = 1
        # Design space: 160 x 150
        self.sx = self.w / 160.0
        self.sy = self.h / 150.0

    def set_size(self, w, h):
        self.w, self.h = w, h
        self.aw, self.ah = w * self.AA, h * self.AA
        self.sx = self.w / 160.0
        self.sy = self.h / 150.0

    def _new(self):
        return Image.new("RGBA", (self.aw, self.ah), (0, 0, 0, 0))

    def _s(self, v):
        return int(v * self.AA)

    def _mx(self, x):
        xm = x * self.sx
        if self.direction == -1:
            xm = self.w - xm
        return self._s(xm)

    def _my(self, y):
        return self._s(y * self.sy)

    def _ell(self, d, cx, cy, rx, ry, fill, outline=None, width=1):
        mcx, mcy = self._mx(cx), self._my(cy)
        mrx, mry = self._s(rx * self.sx), self._s(ry * self.sy)
        box = [mcx - mrx, mcy - mry, mcx + mrx, mcy + mry]
        if outline:
            d.ellipse(box, fill=fill, outline=outline, width=max(1, self._s(width * min(self.sx, self.sy))))
        else:
            d.ellipse(box, fill=fill)

    def _cir(self, d, cx, cy, r, fill, outline=None, width=1):
        self._ell(d, cx, cy, r, r, fill, outline, width)

    def _pol(self, d, pts, fill, outline=None, width=1):
        mapped = [(self._mx(x), self._my(y)) for x, y in pts]
        d.polygon(mapped, fill=fill)
        if outline:
            mapped_closed = mapped + [mapped[0]]
            d.line(mapped_closed, fill=outline, width=max(1, self._s(width * min(self.sx, self.sy))))

    def _line(self, d, pts, fill, width=1.5):
        mapped = [(self._mx(x), self._my(y)) for x, y in pts]
        d.line(mapped, fill=fill, width=max(1, self._s(width * min(self.sx, self.sy))))

    def _arc(self, d, cx, cy, rx, ry, start, end, fill, width=1.5):
        mcx, mcy = self._mx(cx), self._my(cy)
        mrx, mry = self._s(rx * self.sx), self._s(ry * self.sy)
        box = [mcx - mrx, mcy - mry, mcx + mrx, mcy + mry]
        s, e = start, end
        if self.direction == -1:
            s, e = 180 - end, 180 - start
        d.arc(box, s, e, fill=fill, width=max(1, self._s(width * min(self.sx, self.sy))))

    def _render(self, img):
        resized = img.resize((self.w, self.h), Image.LANCZOS)
        tc = self.tcolor.lstrip('#')
        rt, gt, bt = tuple(int(tc[i:i+2], 16) for i in (0, 2, 4))
        bg = Image.new("RGBA", (self.w, self.h), (rt, gt, bt, 255))
        alpha = resized.split()[-1]
        clean_mask = alpha.point(lambda p: 255 if p >= 70 else 0)
        final = Image.composite(resized.convert("RGB"), bg.convert("RGB"), clean_mask)
        return ImageTk.PhotoImage(final)

    def _ground_shadow(self, d, cx=80, cy=136, rx=38, ry=8):
        self._ell(d, cx, cy, rx, ry, (20, 20, 35, 50))
        self._ell(d, cx, cy, rx * 0.7, ry * 0.6, (15, 15, 30, 80))

    def _draw_spider_emblem(self, d, cx, cy, scale=1.0):
        """Classic iconic black arachnid emblem on chest."""
        s = scale
        # Central spider body
        self._ell(d, cx, cy, 3.2 * s, 5.0 * s, self.SPIDER_BLACK)
        self._cir(d, cx, cy - 4.5 * s, 2.2 * s, self.SPIDER_BLACK)
        # 8 spider legs
        for side in (-1, 1):
            # Top legs reaching up
            self._line(d, [(cx + side * 1.5, cy - 2.5), (cx + side * 8 * s, cy - 9 * s), (cx + side * 11 * s, cy - 13 * s)], self.SPIDER_BLACK, width=1.4)
            self._line(d, [(cx + side * 2.0, cy - 1.0), (cx + side * 9 * s, cy - 5 * s), (cx + side * 13 * s, cy - 7 * s)], self.SPIDER_BLACK, width=1.4)
            # Bottom legs reaching down
            self._line(d, [(cx + side * 2.0, cy + 1.0), (cx + side * 9 * s, cy + 5 * s), (cx + side * 12 * s, cy + 10 * s)], self.SPIDER_BLACK, width=1.4)
            self._line(d, [(cx + side * 1.5, cy + 2.5), (cx + side * 7 * s, cy + 8 * s), (cx + side * 9 * s, cy + 14 * s)], self.SPIDER_BLACK, width=1.4)

    def _draw_mask_lens(self, d, ex, ey, side=-1, squint=0.0):
        """Iconic comic-book Spider-Man white eye lens with bold black border."""
        s = side
        sq = squint * 3.0
        # Lens outer polygon
        pts_rim = [
            (ex - s * 14, ey - 7 + sq),
            (ex + s * 11, ey - 4 + sq * 0.5),
            (ex + s * 3, ey + 11 - sq),
            (ex - s * 12, ey + 4),
        ]
        self._pol(d, pts_rim, self.LENS_RIM)

        # White reflective interior
        pts_in = [
            (ex - s * 11, ey - 5 + sq),
            (ex + s * 9, ey - 3 + sq * 0.5),
            (ex + s * 2, ey + 8 - sq),
            (ex - s * 9, ey + 3),
        ]
        self._pol(d, pts_in, self.LENS_WHITE)

        # Lens glint specular highlight
        self._line(d, [(ex - s * 8, ey - 2 + sq), (ex + s * 5, ey - 1 + sq * 0.5)], self.LENS_GLINT, width=1.6)

    def _draw_web_grid(self, d, cx, cy, rx, ry):
        """Web grid lines radiating from nose bridge across red mask."""
        # Radiating web lines
        for ang in [-50, -25, 0, 25, 50]:
            rad = math.radians(ang)
            wx = cx + math.sin(rad) * rx * 0.95
            wy = cy - math.cos(rad) * ry * 0.95
            self._line(d, [(cx, cy + 3), (wx, wy)], self.WEB_LINE, width=1.1)
        # Concentric curved web arcs
        for r_scale in [0.35, 0.65, 0.90]:
            self._arc(d, cx, cy + 2, rx * r_scale, ry * r_scale, 200, 340, self.WEB_LINE, width=1.1)

    def _draw_spidey_sense(self, d, cx, cy, frame):
        """Electric comic-book Spider-Sense tingling arcs around head."""
        arc_phase = frame % 30
        if arc_phase < 18:
            alpha = int(255 - (arc_phase / 18.0) * 120)
            col_gold = (255, 225, 30, alpha)
            col_red = (255, 50, 40, alpha)
            for side in (-1, 1):
                ax = cx + side * 22
                ay = cy - 24
                # Zig-zag electric tingling lines
                self._line(d, [(ax, ay), (ax + side * 7, ay - 9)], col_gold, width=2.0)
                self._line(d, [(ax + side * 7, ay - 9), (ax + side * 14, ay - 5)], col_red, width=2.0)
                self._line(d, [(ax + side * 14, ay - 5), (ax + side * 21, ay - 14)], col_gold, width=2.0)

    # ── POSE: IDLE ──────────────────────────────────────────
    def draw_idle(self, frame, landing_squash=0.0):
        img = self._new(); d = ImageDraw.Draw(img); cx = 80
        breath = math.sin(frame * 0.25) * 1.5
        sq_x = 1.0 + landing_squash * 0.35
        sq_y = 1.0 - landing_squash * 0.25

        self._ground_shadow(d, cx, 136, 40 * sq_x, 9 * sq_y)

        # Legs in athletic ready stance
        # Left leg (blue thigh, red boot)
        self._ell(d, cx - 18 * sq_x, 108, 7, 18, self.SUIT_BLUE, outline=self.SUIT_BLUE_DK, width=1)
        self._ell(d, cx - 19 * sq_x, 126, 8, 10, self.SUIT_RED, outline=self.SUIT_RED_DK, width=1)
        # Right leg
        self._ell(d, cx + 18 * sq_x, 108, 7, 18, self.SUIT_BLUE, outline=self.SUIT_BLUE_DK, width=1)
        self._ell(d, cx + 19 * sq_x, 126, 8, 10, self.SUIT_RED, outline=self.SUIT_RED_DK, width=1)

        # Torso
        by = 82 + breath + int(landing_squash * 5)
        # Blue waist & ribs
        self._ell(d, cx, by + 6, 22 * sq_x, 18 * sq_y, self.SUIT_BLUE, outline=self.SUIT_BLUE_DK, width=1)
        # Red chest shield
        self._pol(d, [
            (cx - 16 * sq_x, by - 12),
            (cx + 16 * sq_x, by - 12),
            (cx + 12 * sq_x, by + 12),
            (cx - 12 * sq_x, by + 12)
        ], self.SUIT_RED, outline=self.SUIT_RED_DK, width=1.1)

        # Web grid on chest
        for ang in [-30, 0, 30]:
            rad = math.radians(ang)
            self._line(d, [(cx, by - 12), (cx + math.sin(rad) * 14, by + 10)], self.WEB_LINE, width=1.0)
        self._arc(d, cx, by - 2, 12, 8, 20, 160, self.WEB_LINE, width=1.0)

        # Chest spider emblem
        self._draw_spider_emblem(d, cx, by, scale=1.0)

        # Arms (heroic fists)
        # Left arm
        self._ell(d, cx - 24 * sq_x, by - 2, 6, 12, self.SUIT_BLUE)
        self._ell(d, cx - 25 * sq_x, by + 12, 7, 8, self.SUIT_RED, outline=self.SUIT_RED_DK, width=1)
        # Right arm
        self._ell(d, cx + 24 * sq_x, by - 2, 6, 12, self.SUIT_BLUE)
        self._ell(d, cx + 25 * sq_x, by + 12, 7, 8, self.SUIT_RED, outline=self.SUIT_RED_DK, width=1)

        # Mask / Head
        hy = 48 + breath * 0.7 + int(landing_squash * 3)
        self._ell(d, cx, hy, 23 * sq_x, 26 * sq_y, self.SUIT_RED, outline=self.SUIT_RED_DK, width=1.2)
        self._draw_web_grid(d, cx, hy, 23 * sq_x, 26 * sq_y)

        # Expressive eye lenses (squint when breathing or thinking)
        squint_val = math.sin(frame * 0.15) * 0.25 if frame % 40 < 20 else 0.0
        self._draw_mask_lens(d, cx - 10, hy, side=-1, squint=squint_val)
        self._draw_mask_lens(d, cx + 10, hy, side=1, squint=squint_val)

        # Spider-Sense tingling aura
        self._draw_spidey_sense(d, cx, hy, frame)

        return self._render(img)

    # ── POSE: ATHLETIC DASH ─────────────────────────────────
    def draw_dash(self, frame, walk_cycle=0.0):
        img = self._new(); d = ImageDraw.Draw(img); cx = 80
        cycle = walk_cycle if walk_cycle != 0.0 else (frame * 0.5)
        step_bob = abs(math.sin(cycle)) * 4.0
        stride = math.sin(cycle) * 16.0

        # Motion speed streak trails trailing behind Spider-Man
        trail_dir = -self.direction
        for i in range(5):
            st_x = cx + trail_dir * (22 + i * 12)
            st_y = 65 + i * 12 + int(math.sin(frame * 0.4 + i) * 3)
            st_len = random.randint(18, 30)
            col = (255, 45, 60, max(30, 160 - i * 30)) if i % 2 == 0 else (45, 120, 255, max(30, 160 - i * 30))
            self._line(d, [(st_x, st_y), (st_x + trail_dir * st_len, st_y)], col, width=2.0)

        # Stretched shadow
        self._ground_shadow(d, cx, 136, 46, 8)

        # Low crouch forward athletic lean
        lean_x = 8.0

        # Running legs
        # Front leg lunging
        self._ell(d, cx + stride * 0.7 + lean_x, 112, 7, 16, self.SUIT_BLUE)
        self._ell(d, cx + stride * 0.7 + lean_x + 4, 128, 8, 9, self.SUIT_RED, outline=self.SUIT_RED_DK, width=1)
        # Back leg trailing
        self._ell(d, cx - stride * 0.7 + lean_x, 114, 7, 16, self.SUIT_BLUE)
        self._ell(d, cx - stride * 0.7 + lean_x - 6, 128, 8, 9, self.SUIT_RED, outline=self.SUIT_RED_DK, width=1)

        # Torso angled forward
        by = 80 - int(step_bob)
        self._ell(d, cx + lean_x, by + 4, 21, 16, self.SUIT_BLUE)
        self._pol(d, [
            (cx - 14 + lean_x, by - 12),
            (cx + 18 + lean_x, by - 10),
            (cx + 14 + lean_x, by + 12),
            (cx - 10 + lean_x, by + 12)
        ], self.SUIT_RED, outline=self.SUIT_RED_DK, width=1.1)

        self._draw_spider_emblem(d, cx + lean_x, by, scale=0.95)

        # Pumping arms
        # Back arm reaching back
        self._ell(d, cx - 22 - stride * 0.4 + lean_x, by + 2, 6, 14, self.SUIT_BLUE)
        self._ell(d, cx - 26 - stride * 0.4 + lean_x, by + 14, 7, 8, self.SUIT_RED)
        # Front arm reaching forward
        self._ell(d, cx + 24 + stride * 0.4 + lean_x, by - 2, 6, 14, self.SUIT_BLUE)
        self._ell(d, cx + 28 + stride * 0.4 + lean_x, by + 8, 7, 8, self.SUIT_RED)

        # Head angled low
        hy = 46 - int(step_bob * 0.7)
        self._ell(d, cx + lean_x + 4, hy, 23, 24, self.SUIT_RED, outline=self.SUIT_RED_DK, width=1.2)
        self._draw_web_grid(d, cx + lean_x + 4, hy, 23, 24)

        # Focused squinting lenses
        self._draw_mask_lens(d, cx + lean_x - 6, hy, side=-1, squint=0.35)
        self._draw_mask_lens(d, cx + lean_x + 14, hy, side=1, squint=0.35)

        return self._render(img)

    # ── POSE: WEB SWING ─────────────────────────────────────
    def draw_web_swing(self, frame, flight_tilt=0.0):
        img = self._new(); d = ImageDraw.Draw(img); cx = 80
        swing_angle = math.sin(frame * 0.35) * 22.0 + flight_tilt * 0.8

        # Web anchor at screen ceiling (y = 0)
        hand_x = cx + 18
        hand_y = 36
        anchor_x = cx - int(swing_angle * 1.6)

        # Braided glowing web line
        self._line(d, [(anchor_x, 0), (hand_x, hand_y)], self.WEB_AURA, width=3.5)
        self._line(d, [(anchor_x, 0), (hand_x, hand_y)], self.WEB_SILK, width=1.6)
        # Ceiling spark
        self._cir(d, anchor_x, 2, 4.0, (255, 255, 255, 240))

        # Dynamic tucked swinging legs
        by = 82
        self._ell(d, cx - 12, by + 22, 8, 16, self.SUIT_BLUE)
        self._ell(d, cx - 8, by + 34, 8, 10, self.SUIT_RED)
        self._ell(d, cx + 14, by + 18, 8, 18, self.SUIT_BLUE)
        self._ell(d, cx + 18, by + 30, 8, 10, self.SUIT_RED)

        # Torso in mid-air arch
        self._ell(d, cx, by, 22, 18, self.SUIT_BLUE)
        self._pol(d, [
            (cx - 15, by - 12),
            (cx + 15, by - 12),
            (cx + 12, by + 12),
            (cx - 12, by + 12)
        ], self.SUIT_RED, outline=self.SUIT_RED_DK, width=1.1)
        self._draw_spider_emblem(d, cx, by, scale=1.0)

        # Web clutch arm reaching straight up to hand_x, hand_y
        self._line(d, [(cx + 10, by - 10), (hand_x, hand_y)], self.SUIT_RED, width=4.5)
        self._cir(d, hand_x, hand_y, 4.8, self.SUIT_RED, outline=self.SUIT_RED_DK, width=1)

        # Free arm extended forward
        self._line(d, [(cx - 12, by - 8), (cx - 28, by - 2)], self.SUIT_RED, width=4.0)
        self._cir(d, cx - 28, by - 2, 4.2, self.SUIT_RED)

        # Head tilted into the wind
        hy = 48
        self._ell(d, cx, hy, 23, 25, self.SUIT_RED, outline=self.SUIT_RED_DK, width=1.2)
        self._draw_web_grid(d, cx, hy, 23, 25)

        self._draw_mask_lens(d, cx - 10, hy, side=-1, squint=0.2)
        self._draw_mask_lens(d, cx + 10, hy, side=1, squint=0.2)

        return self._render(img)

    # ── POSE: WALL CRAWL ────────────────────────────────────
    def draw_wall_crawl(self, frame):
        img = self._new(); d = ImageDraw.Draw(img); cx = 80
        crawl_bob = math.sin(frame * 0.45) * 3.5

        # Wall edge line
        wall_x = 14 if self.direction == -1 else 146
        self._line(d, [(wall_x, 10), (wall_x, 140)], (255, 255, 255, 180), width=2.0)

        # Wall suction sticky points
        for wy in [35, 65, 95, 125]:
            self._cir(d, wall_x, wy, 3.8, (255, 255, 255, 220))

        # Splayed limbs clinging to wall
        by = 78 + crawl_bob
        self._ell(d, cx, by, 22, 20, self.SUIT_BLUE)
        self._pol(d, [(cx - 14, by - 12), (cx + 14, by - 12), (cx + 10, by + 12), (cx - 10, by + 12)], self.SUIT_RED)
        self._draw_spider_emblem(d, cx, by, scale=0.95)

        # Splayed arms reaching for wall
        reach_x = wall_x
        self._line(d, [(cx, by - 8), (reach_x, by - 26)], self.SUIT_RED, width=3.8)
        self._line(d, [(cx, by + 6), (reach_x, by + 26)], self.SUIT_RED, width=3.8)

        # Mask rotated against wall
        hy = 46 + crawl_bob
        self._ell(d, cx, hy, 23, 24, self.SUIT_RED, outline=self.SUIT_RED_DK, width=1.2)
        self._draw_web_grid(d, cx, hy, 23, 24)
        self._draw_mask_lens(d, cx - 9, hy, side=-1, squint=0.3)
        self._draw_mask_lens(d, cx + 9, hy, side=1, squint=0.3)

        return self._render(img)

    # ── POSE: THWIP WEB BLAST ───────────────────────────────
    def draw_thwip(self, frame):
        img = self._new(); d = ImageDraw.Draw(img); cx = 72
        by = 82
        self._ground_shadow(d, cx, 136, 40, 8)

        # Lower body
        self._ell(d, cx - 18, 110, 7, 18, self.SUIT_BLUE)
        self._ell(d, cx - 19, 126, 8, 10, self.SUIT_RED)
        self._ell(d, cx + 18, 110, 7, 18, self.SUIT_BLUE)
        self._ell(d, cx + 19, 126, 8, 10, self.SUIT_RED)

        # Torso
        self._ell(d, cx, by + 4, 22, 18, self.SUIT_BLUE)
        self._pol(d, [(cx - 16, by - 12), (cx + 16, by - 12), (cx + 12, by + 12), (cx - 12, by + 12)], self.SUIT_RED)
        self._draw_spider_emblem(d, cx, by, scale=1.0)

        # Head
        hy = 48
        self._ell(d, cx, hy, 23, 26, self.SUIT_RED, outline=self.SUIT_RED_DK, width=1.2)
        self._draw_web_grid(d, cx, hy, 23, 26)
        self._draw_mask_lens(d, cx - 10, hy, side=-1, squint=0.45)
        self._draw_mask_lens(d, cx + 10, hy, side=1, squint=0.45)

        # Extended firing arm
        wrist_x = cx + 32
        wrist_y = by - 2
        self._line(d, [(cx + 12, by - 4), (wrist_x, wrist_y)], self.SUIT_RED, width=4.5)
        # Web shooter wrist gauntlet
        self._cir(d, wrist_x, wrist_y, 4.2, (190, 195, 205, 255))

        # Thwip Web projectile lines shooting out
        tip_x = wrist_x + 48
        tip_y = wrist_y - 6
        self._line(d, [(wrist_x, wrist_y), (tip_x, tip_y)], self.WEB_SILK, width=2.4)
        self._line(d, [(wrist_x, wrist_y), (tip_x, tip_y + 14)], self.WEB_SILK, width=1.6)
        self._line(d, [(wrist_x, wrist_y), (tip_x - 10, tip_y - 14)], self.WEB_SILK, width=1.6)

        # Expanding web net rings
        self._arc(d, tip_x, tip_y, 16, 16, 0, 360, self.WEB_SILK, width=2.0)
        self._arc(d, tip_x, tip_y, 24, 24, 0, 360, self.WEB_AURA, width=1.4)

        # Comic THWIP! text burst
        d.text((self._mx(tip_x - 14), self._my(tip_y - 24)), "THWIP!", fill=(255, 235, 50, 255))

        return self._render(img)

# ══════════════════════════════════════════════════════════════════════
#  SHADOW SOLDIER RENDERER (Beru & Igris + Real Particle Engine)
# ══════════════════════════════════════════════════════════════════════

class UniversalCompanionRenderer:
    """
    Renders the companions with their respective art styles & physics:
    - Beru: Ant Carapace, Translucent Fluttering Wings, Cyan Soulfire, Shadow Smoke
    - Igris: Crimson Plate Armor, Flowing Red Plume, Crimson Soulfire, Greatsword
    - Cat: Pointy Ears, Whiskers, Emerald Eyes, Purring Hearts
    - Spiderman: Red & Blue suit, Web Swinging, Screen Wall Crawl, Thwip!
    - Puppy: 4x Supersampled cute golden pup from desktop_puppy.pyw
    - Pip: Spring-animated hover robot
    """
    def __init__(self, char_name="Beru", w=110, h=105, tcolor="#FF00FF"):
        self.char_name = char_name
        self.w, self.h = w, h
        self.tcolor = tcolor
        self.direction = 1
        self.base_dir = os.path.join(os.path.dirname(__file__), "assets", "shadow_soldiers")
        self.puppy_renderer = PuppyRenderer(w, h, tcolor) if PuppyRenderer else None
        self.cat_renderer = CuteCatRenderer(w, h, tcolor)
        self.spidey_renderer = SpidermanRenderer(w, h, tcolor)
        self.bg_particles = []
        self.fg_embers = []
        self._load_sprites()

    def _load_sprites(self):
        self.sprites = {}
        for cname, fname in [("Beru", "beru_hq.png"), ("Igris", "igris_hq.png")]:
            p = os.path.join(self.base_dir, fname)
            if os.path.exists(p):
                try: self.sprites[cname] = Image.open(p).convert("RGBA")
                except Exception: pass

    def set_character(self, char_name):
        self.char_name = char_name
        self.bg_particles.clear()
        self.fg_embers.clear()
        if self.puppy_renderer: self.puppy_renderer.direction = self.direction
        self.cat_renderer.direction = self.direction
        self.spidey_renderer.direction = self.direction

    def set_size(self, w, h):
        self.w, self.h = w, h
        if self.puppy_renderer: self.puppy_renderer.set_size(w, h)
        self.cat_renderer.set_size(w, h)
        self.spidey_renderer.set_size(w, h)

    def render(self, frame=0, emotion="idle", flight_tilt=0.0, is_active=False, is_moving=False, is_wall_crawling=False, walk_cycle=0.0, is_grounded=True, landing_squash=0.0, animate=True, robot_age=0, robot_finish=DEFAULT_FINISH):
        if self.char_name == "Pip":
            image = render_pip((self.w, self.h), frame=frame, age=robot_age, pose=emotion,
                               tilt=flight_tilt, moving=is_moving, active=is_active,
                               animate=animate, finish=robot_finish)
            return self._composite_chroma(image)

        # 1. Puppy
        if self.char_name == "Puppy" and self.puppy_renderer:
            self.puppy_renderer.direction = self.direction
            if emotion in ("happy", "praise"):
                return self.puppy_renderer.draw_wag(frame)
            elif is_moving:
                return self.puppy_renderer.draw_walk(frame)
            elif emotion == "sleeping":
                return self.puppy_renderer.draw_sleep(frame)
            else:
                return self.puppy_renderer.draw_sit(frame)

        # 2. Cute Cat
        if self.char_name == "Cat":
            self.cat_renderer.direction = self.direction
            if emotion in ("happy", "praise"):
                return self.cat_renderer.draw_purr(frame)
            elif is_moving:
                return self.cat_renderer.draw_walk(frame, walk_cycle=walk_cycle)
            else:
                return self.cat_renderer.draw_sit(frame, landing_squash=landing_squash)

        # 3. Spider-Man
        if self.char_name == "Spiderman":
            self.spidey_renderer.direction = self.direction
            if emotion in ("happy", "praise", "thwip"):
                return self.spidey_renderer.draw_thwip(frame)
            elif is_wall_crawling:
                return self.spidey_renderer.draw_wall_crawl(frame)
            elif is_moving:
                if is_grounded:
                    return self.spidey_renderer.draw_dash(frame, walk_cycle=walk_cycle)
                else:
                    return self.spidey_renderer.draw_web_swing(frame, flight_tilt)
            else:
                return self.spidey_renderer.draw_idle(frame, landing_squash=landing_squash)

        # 4. Beru & Igris (Solo Leveling Shadow Soldiers with Particle Smoke)
        canvas = Image.new("RGBA", (self.w, self.h), (0, 0, 0, 0))
        d = ImageDraw.Draw(canvas)
        cx = self.w // 2
        cy = self.h // 2 + 4

        if self.char_name == "Beru":
            hover_y = (math.sin(frame * 0.28) * 3.5 + math.sin(frame * 0.52) * 1.5) if emotion in ("idle", "fly") else 0.0
        else:
            hover_y = math.sin(frame * 0.38) * 2.0 if emotion in ("idle", "fly") else 0.0

        # Background Shadow Smoke Wisps
        spawn_rate = (2 if is_active else 1) if animate else 0
        for _ in range(spawn_rate):
            if len(self.bg_particles) < 24:
                self.bg_particles.append({
                    'x': cx + random.uniform(-22, 22),
                    'y': cy + 24 + random.uniform(-4, 8),
                    'vx': random.uniform(-0.5, 0.5),
                    'vy': random.uniform(-2.2, -1.0) * (1.3 if is_active else 1.0),
                    'size': random.uniform(4.5, 8.0),
                    'life': 1.0,
                    'decay': random.uniform(0.04, 0.07)
                })

        for p in self.bg_particles[:] if animate else ():
            p['x'] += p['vx']
            p['y'] += p['vy']
            p['size'] += 0.35
            p['life'] -= p['decay']
            if p['life'] <= 0:
                self.bg_particles.remove(p)
                continue
            alpha = int(p['life'] * (140 if is_active else 85))
            r = int(p['size'])
            smoke_color = (18, 8, 30, alpha) if self.char_name == "Beru" else (30, 8, 16, alpha)
            d.ellipse([p['x'] - r, p['y'] - r, p['x'] + r, p['y'] + r], fill=smoke_color)

        # Base Sprite
        base = self.sprites.get(self.char_name)
        if base:
            sq_x = 1.0 + landing_squash * 0.30
            sq_y = 1.0 - landing_squash * 0.22
            target_w = int(self.w * 0.84 * sq_x)
            target_h = int(self.h * 0.88 * sq_y)
            sprite_scaled = base.resize((target_w, target_h), Image.LANCZOS)
            if self.direction == -1:
                sprite_scaled = sprite_scaled.transpose(Image.FLIP_LEFT_RIGHT)
            if abs(flight_tilt) > 0.01:
                sprite_scaled = sprite_scaled.rotate(flight_tilt, resample=Image.BICUBIC, expand=False)
            sx = (self.w - target_w) // 2
            sy = int((self.h - target_h) // 2 + hover_y + int(landing_squash * 4))
            canvas.alpha_composite(sprite_scaled, (sx, sy))

        # Foreground Soulfire Embers
        if animate and len(self.fg_embers) < 18:
            self.fg_embers.append({
                'x': cx + random.uniform(-20, 20),
                'y': cy + 18 + random.uniform(-5, 5),
                'vx': random.uniform(-0.4, 0.4),
                'vy': random.uniform(-2.8, -1.2) * (1.4 if is_active else 1.0),
                'size': random.uniform(1.6, 3.2),
                'life': 1.0,
                'decay': random.uniform(0.04, 0.08)
            })

        for em in self.fg_embers[:] if animate else ():
            em['x'] += em['vx']
            em['y'] += em['vy']
            em['life'] -= em['decay']
            if em['life'] <= 0:
                self.fg_embers.remove(em)
                continue
            alpha = int(em['life'] * (240 if is_active else 170))
            er = em['size']
            ec = (0, 240, 255, alpha) if self.char_name == "Beru" else (255, 45, 75, alpha)
            d.ellipse([em['x'] - er, em['y'] - er, em['x'] + er, em['y'] + er], fill=ec)

        # Emotional Overlays
        if emotion == "crying":  # Tears of Devotion
            tear_y = (frame * 3) % 20
            d.line([cx - 10, cy - 6 + tear_y, cx - 10, cy + 4 + tear_y], fill=(0, 240, 255, 230), width=2)
            d.line([cx + 10, cy - 6 + tear_y, cx + 10, cy + 4 + tear_y], fill=(0, 240, 255, 230), width=2)
            d.text((cx - 16, cy - 32), "♡", fill=(255, 105, 180, 255), font=None)
        elif emotion == "bow":  # Royal Fealty Crown
            d.polygon([(cx - 12, cy - 32), (cx - 16, cy - 42), (cx - 6, cy - 36),
                       (cx, cy - 44), (cx + 6, cy - 36), (cx + 16, cy - 42),
                       (cx + 12, cy - 32)], fill=(255, 215, 0, 240))

        return self._composite_chroma(canvas)

    def _composite_chroma(self, img_rgba):
        tc = self.tcolor.lstrip('#')
        rt, gt, bt = tuple(int(tc[i:i+2], 16) for i in (0, 2, 4))
        bg = Image.new("RGBA", (self.w, self.h), (rt, gt, bt, 255))
        alpha = img_rgba.split()[-1]
        clean_mask = alpha.point(lambda p: 255 if p >= 50 else 0)
        final = Image.composite(img_rgba.convert("RGB"), bg.convert("RGB"), clean_mask)
        return ImageTk.PhotoImage(final)

# ══════════════════════════════════════════════════════════════════════
#  MAIN DESKTOP COMPANION APPLICATION
# ══════════════════════════════════════════════════════════════════════

class DesktopCompanionApp:
    SIZES = {
        "Tiny":   (80, 74),
        "Small":  (96, 90),
        "Medium": (118, 110),
        "Large":  (142, 132),
    }

    CHARACTER_MENU = {
        "Beru": ("🐜", "Shadow Marshal Beru"),
        "Igris": ("🗡️", "Blood-Red Commander Igris"),
        "Cat": ("🐱", "Cute Calico Cat"),
        "Spiderman": ("🕷️", "The Amazing Spider-Man"),
        "Puppy": ("🐶", "Cute Golden Puppy"),
        "Pip": ("🤖", "Pip the Hover Robot"),
    }

    QUOTES = {
        "Beru": [
            "My king! 👑",
            "You are the best! ✨",
            "Nothing can stop you, My King! ⚡",
            "You will conquer today, Sovereign! ⚔️",
            "Your code is magnificent, My King! 💎",
            "Shall I eliminate this bug, My King?! 🩸"
        ],
        "Igris": [
            "For the Sovereign! 🗡️",
            "My blade is yours, My King! 👑",
            "A Knight's honor for the Monarch! 🛡️",
            "Victory awaits you, Sovereign! ⚡",
            "Stay strong, My King! ⚔️",
            "I shall stand guard, My King! 🛡️"
        ],
        "Cat": [
            "Meow! Love you, human! 🐾♡",
            "Purrrrr... you're doing awesome! 🧶✨",
            "*rubs against your screen* ♡🐱",
            "*bats paw at your cursor* 🐾",
            "You are purr-fect! 🐾⭐"
        ],
        "Spiderman": [
            "Your friendly neighborhood Spider-Man! 🕷️✨",
            "With great power comes great responsibility! 🕸️",
            "Thwip! Webbed up your bugs, boss! 🕸️💻",
            "Hang in there, champion! You've got this! 🕷️💪",
            "Just swinging by to see greatness in action! 🕸️⚡"
        ],
        "Puppy": [
            "*wags happily* ♡🐾",
            "Woof! Love you! 🐶✨",
            "You're the best human! 💖",
            "Good boy loves you! 🦴",
            "You're doing awesome! 🌟"
        ],
        "Pip": [
            "Beep! Ready when you are.",
            "Hovering nearby if you need me.",
            "Tiny robot. Big morale boost.",
        ],
    }

    REMINDERS = {
        "water": {
            "Beru": "Drink water, My King! Your mortal vessel must be replenished! 💧👑",
            "Igris": "Replenish your mana, Sovereign! A Knight must stay hydrated! 💧🛡️",
            "Cat": "Meow! Time for fresh water, human! Stay hydrated! 💧🐾",
            "Spiderman": "Hydrate that super-hero vessel, web-head! Drink water! 💧🕷️",
            "Puppy": "*brings a water bowl* Woof! Drink some water, human! 💧🐾",
            "Pip": "Hydration check. Time for a glass of water.",
        },
        "posture": {
            "Beru": "Straighten your back, My King! A Monarch bows to no one! 🧘👑",
            "Igris": "Upright posture, Sovereign! Maintain the battle stance! ⚔️🛡️",
            "Cat": "Arch your back and stretch like a kitty, meow! 🧘🐱",
            "Spiderman": "Straighten that spine! Even Spidey needs good posture! 🧘🕸️",
            "Puppy": "*does a cute play-bow* Woof! Time to stretch our paws! 🧘🐕",
            "Pip": "Maintenance break. Roll your shoulders and stretch.",
        },
        "eye": {
            "Beru": "Rest your supreme eyes, Sovereign! Look into the distance! 👀⚡",
            "Igris": "Shield your vision, My King! Rest your eyes for 20 seconds! 🛡️👀",
            "Cat": "Slow blink at the distance! Rest your eyes, meow! 👀✨",
            "Spiderman": "Rest those peepers for 20 seconds! Spider-Sense tingling! 👀✨",
            "Puppy": "*blinks gently* Look far away and rest your eyes! 👀✨",
            "Pip": "Look away from the screen and give your eyes a rest.",
        },
        "walk": {
            "Beru": "Take a short walk, My King! Survey your domain! 🚶👑",
            "Igris": "Patrol the perimeter, Sovereign! Stretch your legs! 🚶🛡️",
            "Cat": "Let's take a graceful prowl around the room, meow! 🐾🐱",
            "Spiderman": "Stretch those legs! Even Spidey takes a roof stroll! 🚶🕷️",
            "Puppy": "*spins in happy circles* Let's take a quick walk! 🐾🐕",
            "Pip": "Time for a short walk. I’ll hold this spot.",
        },
        "coffee": {
            "Beru": "Allow yourself a moment of rest, My King! ☕👑",
            "Igris": "A tactical breather for the Sovereign! ☕🛡️",
            "Cat": "Curled up break time! Purrrrr... ☕🧶",
            "Spiderman": "Take five, champ! Grab a snack or coffee! ☕🍕",
            "Puppy": "*nuzzles your hand gently* Time for a quick break! ☕🐾",
            "Pip": "Recharge break. Step away for a minute.",
        }
    }

    def __init__(self, default_char=None, state_file=None):
        state_dir = Path(__file__).resolve().parent
        if getattr(sys, "frozen", False):
            state_dir = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Desktop Companion"
        self.state_file = Path(state_file) if state_file is not None else state_dir / "deskpet_state.json"
        self.saved_state = self._load_state()

        saved_char = self.saved_state.get("character")
        character = default_char or saved_char
        self.current_char = character if isinstance(character, str) and character in self.CHARACTER_MENU else "Beru"
        finish = self.saved_state.get("robot_finish")
        self.robot_finish = finish if isinstance(finish, str) and finish in ROBOT_FINISHES else DEFAULT_FINISH
        self.robot_pose_started = 0
        saved_size = self.saved_state.get("size_name")
        self.size_name = saved_size if isinstance(saved_size, str) and saved_size in self.SIZES else "Small"
        self.pet_w, self.pet_h = self.SIZES[self.size_name]
        self.show_bubbles = self.saved_state.get("show_bubbles", True)
        self.reminders_enabled = self.saved_state.get("reminders_enabled", True)
        intervals, actions = read_care_preferences(self.saved_state)
        self.care = CareSchedule(intervals, self.reminders_enabled, actions=actions)
        self.active_reminder = None
        self.pending_reminders = deque()
        self.reminder_dialog = None
        self.care_resume_at = 0.0

        self.gravity_enabled = self.saved_state.get("gravity_enabled", True)
        self.sit_silently = self.saved_state.get("sit_silently", False)
        self.reduced_motion = self.saved_state.get("reduced_motion", False)
        self.settings = None
        self.focus_deadline = None
        saved_focus = self.saved_state.get("focus_minutes")
        self.focus_minutes = saved_focus if type(saved_focus) is int and 1 <= saved_focus <= 180 else 25
        self.focus_status = "Ready to focus."

        # Tkinter Setup
        self.root = tk.Tk()
        self.root.withdraw()
        self.root.title("Desktop Companion")
        self.root.protocol("WM_DELETE_WINDOW", self.quit_app)
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.tcolor = "#FF00FF"
        self.root.attributes("-transparentcolor", self.tcolor)
        self.root.configure(bg=self.tcolor)

        self.bubble_space = 56
        self.win_w = max(280, self.pet_w + 140)
        self.win_h = self.pet_h + self.bubble_space

        self.areas = work_areas(self.root)
        self.area = self._restore_work_area()
        self.refresh_displays_at = 0.0
        self.x, self.y = self._restore_position()
        self.pos_x = float(self.x)
        self.pos_y = float(self.y)
        self.root.geometry(f"{self.win_w}x{self.win_h}")

        self.canvas = tk.Canvas(self.root, width=self.win_w, height=self.win_h,
                                bg=self.tcolor, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)

        # Physics & Animation State
        self.frame = 0
        self.emotion = "idle"
        self.state_timer = 0
        self.target_x = float(self.x)
        self.target_y = float(self.y)
        self.vx = 0.0
        self.vy = 0.0
        self.walk_cycle = 0.0
        self.landing_squash = 0.0
        self.is_grounded = False
        self.flight_tilt = 0.0
        self.bubble_text = None
        self.bubble_timer = 0
        self.visible = True
        self.is_wall_crawling = False
        self.dust_particles = []
        self.still_frame_key = None
        self.still_frame = None

        # Mouse Dragging
        self.drag_start_x = 0
        self.drag_start_y = 0
        self.is_dragging = False
        self.canvas.bind("<Button-1>", self._on_left_click)
        self.canvas.bind("<B1-Motion>", self._on_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_drag_release)
        self.canvas.bind("<Double-Button-1>", self._on_double_click)
        self.canvas.bind("<Button-3>", self._on_right_click)

        # Renderer and Awake mode
        self.renderer = UniversalCompanionRenderer(self.current_char, self.pet_w, self.pet_h, self.tcolor)
        self.jiggler = AwakeMode()
        self.awake_input_enabled = self.saved_state.get("awake_input_enabled", True) is not False

        self.context_menu = None

        # Load Application Icons (PNG & ICO)
        self.icon_path_ico = os.path.join(os.path.dirname(__file__), "assets", "app_icon.ico")
        self.icon_path_png = os.path.join(os.path.dirname(__file__), "assets", "app_icon.png")
        self.menu_header_icon = None
        if os.path.exists(self.icon_path_ico):
            try:
                self.root.iconbitmap(self.icon_path_ico)
            except Exception:
                pass
        if os.path.exists(self.icon_path_png):
            try:
                self._app_icon_photo = ImageTk.PhotoImage(Image.open(self.icon_path_png).resize((64, 64), Image.LANCZOS))
                self.root.iconphoto(True, self._app_icon_photo)
                self.menu_header_icon = ImageTk.PhotoImage(Image.open(self.icon_path_png).resize((22, 22), Image.LANCZOS))
            except Exception:
                pass

        self._setup_hotkeys()
        self._setup_tray()
        self.root.deiconify()
        self.root.update_idletasks()
        move_window(self.root, self.x, self.y)
        
        self.greet()
        self.root.after(40, self._tick)
        self.root.after(100, self._check_controls)

    def _load_state(self):
        try:
            state = json.loads(self.state_file.read_text(encoding="utf-8"))
            return state if isinstance(state, dict) else {}
        except (OSError, ValueError):
            pass
        return {}

    def _save_state(self):
        self.saved_state.update({
            "character": self.current_char,
            "robot_finish": self.robot_finish,
            "size_name": self.size_name,
            "show_bubbles": self.show_bubbles,
            "awake_input_enabled": self.awake_input_enabled,
            "reminders_enabled": self.reminders_enabled,
            "reminder_intervals": self.care.intervals,
            "reminder_actions": sorted(self.care.actions),
            "gravity_enabled": self.gravity_enabled,
            "sit_silently": self.sit_silently,
            "reduced_motion": self.reduced_motion,
            "shortcuts": self.shortcuts,
            "focus_minutes": self.focus_minutes,
            "monitor": self.area.name,
            "monitor_offset": [self.x - self.area.left, self.y - self.area.top],
            "x": self.x,
            "y": self.y
        })
        temporary = self.state_file.with_suffix(".tmp")
        try:
            self.state_file.parent.mkdir(parents=True, exist_ok=True)
            temporary.write_text(json.dumps(self.saved_state, indent=2) + "\n", encoding="utf-8")
            temporary.replace(self.state_file)
            return True
        except OSError:
            return False

    def _restore_work_area(self):
        primary = next((area for area in self.areas if area.primary), self.areas[0])
        name = self.saved_state.get("monitor")
        if name:
            return next((area for area in self.areas if area.name == name), primary)
        x, y = (self.saved_state.get(axis) for axis in ("x", "y"))
        if type(x) is int and type(y) is int:
            return nearest_work_area(self.areas, x + self.win_w // 2, y + self.win_h // 2)
        return primary

    def _restore_position(self):
        offset = self.saved_state.get("monitor_offset")
        if isinstance(offset, list) and len(offset) == 2 and all(type(value) is int for value in offset):
            x, y = self.area.left + offset[0], self.area.top + offset[1]
        else:
            x = self.saved_state.get("x")
            y = self.saved_state.get("y")
        if type(x) is not int or type(y) is not int:
            x = self.area.right - self.win_w - 50
            y = self.area.bottom - self.win_h - (0 if self.gravity_enabled else 65)
        return self.area.clamp(x, y, self.win_w, self.win_h)

    def _place_companion(self, x, y):
        self.x, self.y = int(x), int(y)
        self.pos_x, self.pos_y = float(self.x), float(self.y)
        self.target_x, self.target_y = self.pos_x, self.pos_y
        self.vx = self.vy = 0.0
        move_window(self.root, self.x, self.y)

    def _refresh_work_areas(self):
        new_areas = work_areas(self.root)
        if new_areas == self.areas or self.is_dragging:
            return
        self.areas = new_areas
        previous = self.area
        matching = next((area for area in self.areas if area.name == previous.name), None)
        if matching == previous:
            return
        self.area = matching or next((area for area in self.areas if area.primary), self.areas[0])
        x = self.area.left + self.x - previous.left
        y = self.area.top + self.y - previous.top
        self._place_companion(*self.area.clamp(x, y, self.win_w, self.win_h))
        self._save_state()
        if self.settings:
            self.position_dialog(self.settings.window)
        if self.reminder_dialog:
            self.position_dialog(self.reminder_dialog)

    def position_dialog(self, dialog):
        dialog.update_idletasks()
        width, height = dialog.winfo_reqwidth(), dialog.winfo_reqheight()
        x = self.x + (self.win_w - width) // 2
        y = self.y - height - 24
        if y < self.area.top:
            y = self.y + self.win_h + 12
        move_window(dialog, *self.area.clamp(x, y, width + 18, height + 45))

    def switch_character(self, char_name, *, save=True):
        if char_name not in self.CHARACTER_MENU or char_name == self.current_char:
            return
        self.current_char = char_name
        self.renderer.set_character(char_name)
        self.emotion = "idle"
        self.state_timer = 0
        self.is_wall_crawling = False
        if save:
            self._save_state()
            self._update_tray()

        if char_name == "Beru":
            self.say("I am at your command, My King! 🐜👑", 45)
        elif char_name == "Igris":
            self.say("My blade is sworn to you, Sovereign! 🗡️👑", 45)
        elif char_name == "Cat":
            self.say("Meow! Ready to purr by your side! 🐾🐱", 45)
        elif char_name == "Spiderman":
            self.say("Thwip! Spider-Man swinging into action! 🕷️🕸️", 45)
        elif char_name == "Puppy":
            self.say("Woof! Happy to see you! 🐶🐾", 45)
        elif char_name == "Pip":
            self.play_robot_action("Hop")
            self.say("Pip checking in!", 45)

    def play_robot_action(self, action):
        self.emotion = action
        self.state_timer = ROBOT_ACTIONS[action]
        self.robot_pose_started = self.frame

    def set_robot_finish(self, finish):
        self.robot_finish = finish
        self._save_state()

    def set_size_mode(self, size_name, *, save=True):
        if size_name not in self.SIZES:
            return
        self.size_name = size_name
        self.pet_w, self.pet_h = self.SIZES[size_name]
        self.win_w = max(280, self.pet_w + 140)
        self.win_h = self.pet_h + self.bubble_space
        self.renderer.set_size(self.pet_w, self.pet_h)
        self.canvas.config(width=self.win_w, height=self.win_h)
        self.root.geometry(f"{self.win_w}x{self.win_h}")
        self.root.update_idletasks()
        self._place_companion(*self.area.clamp(self.x, self.y, self.win_w, self.win_h))
        if save:
            self._save_state()
            self.say(f"Size: {size_name} 📏", 30)

    def set_reminder_interval(self, mins):
        if not self.care.actions:
            self.say("Select reminders in Settings first.", 35)
            return
        intervals = self.care.intervals | dict.fromkeys(self.care.actions, mins)
        self.set_care_schedule(intervals, self.reminders_enabled)
        self.say(f"Reminders: Every {mins}m ⏱️", 35)

    def set_care_schedule(self, intervals, enabled, *, actions=None):
        previous = self.care.intervals
        selected = self.care.actions if actions is None else actions
        self.care.configure(intervals, enabled, actions=selected)
        self.reminders_enabled = enabled
        if self.active_reminder:
            key, manual = self.active_reminder
            if not manual and (key not in self.care.due or intervals[key] != previous.get(key)):
                self._close_reminder()
        self._update_tray()
        return self._save_state()

    def apply_companion_settings(self, character, size, movement, bubbles, reduced):
        self.show_bubbles = bubbles
        self.reduced_motion = reduced
        self.sit_silently = movement == "Stay in place"
        if not self.sit_silently:
            self.gravity_enabled = movement == "Bottom roam"
        if not bubbles:
            self.bubble_text = None
            self.bubble_timer = 0
        self.switch_character(character, save=False)
        if size != self.size_name:
            self.set_size_mode(size, save=False)

    def open_settings(self, tab=None):
        if self.settings is None:
            self.settings = SettingsWindow(self)
        self.settings.show(tab)

    def toggle_gravity(self):
        self.gravity_enabled = not self.gravity_enabled
        self._save_state()
        self._update_tray()
        if self.gravity_enabled:
            self.say("Floor Gravity ON! 🌍 Roaming bottom", 40)
        else:
            self.say("Floor Gravity OFF! 🕊️ Free Roam", 40)

    def toggle_sit_silently(self):
        self.sit_silently = not self.sit_silently
        if self.sit_silently:
            self.target_x = self.pos_x
            self.target_y = self.pos_y
            self.vx = 0.0
            self.vy = 0.0
            self.say("Sitting silently! 🪑 Staying right here", 45)
        else:
            self.say("Roaming active! 🐾", 35)
        self._save_state()
        self._update_tray()

    def toggle_jiggler(self):
        self.set_awake_mode(not self.jiggler.active)

    def set_awake_mode(self, enabled):
        state = self.jiggler.set_active(enabled)
        self._update_tray()
        if self.settings:
            self.settings.awake.set(state)
        if enabled != state:
            action = "turn on" if enabled else "turn off"
            error = f"Windows could not {action} Awake mode. Try again."
            if self.settings:
                self.settings.status.set(error)
            else:
                messagebox.showwarning("Awake mode", error, parent=self.root)
            return
        if self.settings:
            self.settings.status.set(f"Awake mode is {'on' if state else 'off'}.")
        msg = ("Domain Active! ⚡" if self.current_char in ("Beru", "Igris") else \
               ("Spidey Vigilance Active! 🕷️" if self.current_char == "Spiderman" else "Awake Mode ON! ⚡")) if state else "Resting ~ 💤"
        self.say(msg, 35)

    def toggle_visibility(self):
        if self.visible:
            self.visible = False
            self.root.withdraw()
            self._update_tray()
        else:
            self.show_companion()

    def show_companion(self):
        self.visible = True
        self.root.deiconify()
        self.root.update_idletasks()
        move_window(self.root, self.x, self.y)
        self.root.lift()
        self._update_tray()

    def say(self, text, duration=45):
        if not self.show_bubbles:
            return
        self.bubble_text = text
        self.bubble_timer = duration

    def trigger_reminder(self, key):
        if self.active_reminder:
            if key == self.active_reminder[0]:
                self.active_reminder = (key, True)
                self.reminder_dialog.lift()
            elif key not in self.pending_reminders:
                self.pending_reminders.append(key)
            return
        if key in self.pending_reminders:
            self.pending_reminders.remove(key)
        self._show_reminder(key, manual=True)

    def _show_reminder(self, key, *, manual=False):
        msg = self.REMINDERS[key][self.current_char]
        if self.current_char == "Beru":
            self.emotion = "fly"
        elif self.current_char == "Igris":
            self.emotion = "bow"
        elif self.current_char == "Cat":
            self.emotion = "happy"
        elif self.current_char == "Spiderman":
            self.emotion = "thwip"
        else:
            self.emotion = "happy"
        self.state_timer = 55
        self.robot_pose_started = self.frame
        self.say(msg, duration=60)

        self.active_reminder = (key, manual)
        dialog = self.reminder_dialog = tk.Toplevel(self.root)
        dialog.withdraw()
        dialog.title(CARE_LABELS[key])
        dialog.resizable(False, False)
        dialog.attributes("-topmost", True)
        dialog.protocol("WM_DELETE_WINDOW", lambda: self._resolve_reminder("skip"))
        dialog.bind("<Escape>", lambda event: self._resolve_reminder("skip"))
        card = ttk.Frame(dialog, padding=16)
        card.pack(fill="both", expand=True)
        ttk.Label(card, text=msg, wraplength=320).pack(anchor="w", pady=(0, 12))
        buttons = ttk.Frame(card)
        buttons.pack(anchor="e")
        for action, label in (("done", "Done"), ("snooze", f"Snooze {SNOOZE_MINUTES} min"), ("skip", "Skip")):
            ttk.Button(buttons, text=label, command=lambda value=action: self._resolve_reminder(value)).pack(
                side="left", padx=(5, 0))
        dialog.deiconify()
        self.position_dialog(dialog)

    def _close_reminder(self):
        self.reminder_dialog.destroy()
        self.reminder_dialog = None
        self.active_reminder = None

    def _resolve_reminder(self, action):
        key, manual = self.active_reminder
        self.care.resolve(key, action, manual=manual)
        self._close_reminder()

    def toggle_reminders(self):
        self.set_care_schedule(self.care.intervals, not self.reminders_enabled)
        status_msg = "Reminders ON! ⏰" if self.reminders_enabled else "Reminders Muted 🔕"
        self.say(status_msg, 35)

    def greet(self):
        messages = {
            "Beru": "Ready to serve, My King! 👑",
            "Igris": "Ready to stand guard, Sovereign! 🛡️",
            "Cat": "Meow! Glad you're here. 🐾",
            "Spiderman": "Your friendly neighborhood Spider-Man is here! 🕷️",
            "Puppy": "Woof! Glad you're back! 🐾",
            "Pip": "Hello! Pip reporting for hover duty.",
        }
        self._praise(messages[self.current_char])

    def start_focus(self, minutes):
        self.focus_minutes = minutes
        self.focus_deadline = time.monotonic() + minutes * 60
        self.focus_status = "Focus in progress."
        if self.active_reminder and not self.active_reminder[1]:
            self._close_reminder()
        self.state_timer = 0
        self.emotion = "idle"
        self.dust_particles.clear()
        self.say("I'll stay here while you focus.", 70)
        self._save_state()
        self._update_tray()

    def focus_remaining(self):
        if self.focus_deadline is not None:
            return max(0, math.ceil(self.focus_deadline - time.monotonic()))
        return None

    def end_focus(self, completed=False):
        self.focus_deadline = None
        self.focus_status = "Focus complete!" if completed else "Focus ended."
        if completed:
            messages = {
                "Beru": "Victory is yours, My King! 👑",
                "Igris": "A fine effort, Sovereign! ⚔️",
                "Cat": "Purr-fect focus, human! 🐾",
                "Spiderman": "Focus mission complete, champ! 🕸️",
                "Puppy": "You did it! Happy tail wags! 🐶",
                "Pip": "Focus session complete. Nice work!",
            }
            self._praise(messages[self.current_char])
            self.care_resume_at = time.monotonic() + 3
        else:
            self.say("Focus ended.", 45)
        self._update_tray()

    def _check_controls(self):
        for action in self.hotkeys.drain():
            self.hotkey_actions[action]()
        now = time.monotonic()
        if (self.jiggler.active and self.awake_input_enabled and self.focus_deadline is None
                and not self.is_dragging and not (self.context_menu and self.context_menu.win.winfo_exists())):
            if self.jiggler.nudge_if_idle(now):
                focused = self.root.focus_displayof()
                if focused is not None:
                    focused.event_generate("<KeyPress-Control_L>")
                    focused.event_generate("<KeyRelease-Control_L>")
        if now >= self.refresh_displays_at:
            self._refresh_work_areas()
            self.refresh_displays_at = now + 1
        if self.focus_deadline is not None and now >= self.focus_deadline:
            self.end_focus(completed=True)
        if self.settings:
            self.settings.refresh_focus()
        if not self.active_reminder:
            if self.pending_reminders:
                self._show_reminder(self.pending_reminders.popleft(), manual=True)
            else:
                hold_automatic = self.focus_deadline is not None or now < self.care_resume_at
                reminder = self.care.next_due(manual_only=hold_automatic)
                if reminder is not None:
                    key, manual = reminder
                    self._show_reminder(key, manual=manual)
        self.root.after(100, self._check_controls)

    def _praise(self, message=None):
        if self.current_char == "Beru":
            self.emotion = "crying"
            quotes = [
                "MY KING HAS TOUCHED ME!! 😭👑",
                "TEARS OF DEVOTION, SOVEREIGN! 😭✨",
                "MY LIFE IS YOURS, MY KING! 🐜👑",
                "THE GREATEST MONARCH OF ALL! 👑💎"
            ]
        elif self.current_char == "Igris":
            self.emotion = "bow"
            quotes = [
                "My blade is sworn to you, My King! 🗡️👑",
                "A Knight's honor for the Sovereign! 🛡️✨",
                "I shall conquer your enemies, My King! ⚡",
                "Always by your side, Sovereign! 👑"
            ]
        elif self.current_char == "Cat":
            self.emotion = "happy"
            quotes = [
                "Purrrrrr... *happy cat cheek rubs* 🐾♡",
                "Meow! You are my favorite human! 🐱✨",
                "*slow blinks with love* Purrr... 🧶💖",
                "*bats paw affectionately* Meow! 🐾"
            ]
        elif self.current_char == "Spiderman":
            self.emotion = "thwip"
            quotes = [
                "Thwip! Thanks, buddy! Spidey's got your back! 🕷️✨",
                "Hey, with great power comes great teamwork! 🕸️👊",
                "Thwip! Web high-five! 🕸️✋",
                "Your friendly neighborhood superhero! 🕷️🌟"
            ]
        elif self.current_char == "Pip":
            self.emotion = "happy"
            self.robot_pose_started = self.frame
            quotes = self.QUOTES["Pip"]
        else:
            self.emotion = "happy"
            quotes = [
                "*wags tail happily* ♡🐾",
                "Woof! Love you so much! 🐶✨",
                "You're the best human ever! 🦴💖",
                "*happy puppy barks* 🐶🎵"
            ]
        self.state_timer = 50
        self.say(message or random.choice(quotes), duration=60)

    def _on_left_click(self, e):
        self.drag_start_x = e.x_root - self.x
        self.drag_start_y = e.y_root - self.y
        self.is_dragging = False
        self._praise()

    def _on_drag(self, e):
        self.is_dragging = True
        self.x = e.x_root - self.drag_start_x
        self.y = e.y_root - self.drag_start_y
        self.pos_x = float(self.x)
        self.pos_y = float(self.y)
        self.target_x = float(self.x)
        self.target_y = float(self.y)
        self.vx = 0.0
        self.vy = 0.0
        move_window(self.root, self.x, self.y)

    def _on_drag_release(self, e):
        if self.is_dragging:
            self.areas = work_areas(self.root)
            self.area = nearest_work_area(self.areas, e.x_root, e.y_root)
            self._place_companion(*self.area.clamp(self.x, self.y, self.win_w, self.win_h))
            self.is_dragging = False
            self._save_state()
            if self.sit_silently:
                self.say("Sitting here! 🪑", 30)

    def _on_double_click(self, e):
        self.target_x = float(e.x_root - self.win_w // 2)
        self.target_y = float(e.y_root - self.win_h // 2)
        call_msg = "Coming, My King! ⚡" if self.current_char in ("Beru", "Igris") else \
                   ("Thwip! Swinging over! 🕸️" if self.current_char == "Spiderman" else \
                   ("Prowling over, meow! 🐾" if self.current_char == "Cat" else
                    "On my way!" if self.current_char == "Pip" else "Coming! 🐾"))
        if self.current_char == "Pip":
            self.play_robot_action("Hop")
        self.say(call_msg, 35)

    # ══════════════════════════════════════════════════════════════════
    #  WINDOWS 10 LIGHT CONTEXT MENU BUILDER
    # ══════════════════════════════════════════════════════════════════

    def _on_right_click(self, e):
        if self.context_menu:
            self.context_menu.dismiss_all()
            self.context_menu = None

        is_awake = self.jiggler.active
        awake_lbl = "Deactivate Domain" if (is_awake and self.current_char in ("Beru", "Igris")) else \
                    "Activate Domain" if self.current_char in ("Beru", "Igris") else \
                    "Turn Off Vigilance" if (is_awake and self.current_char == "Spiderman") else \
                    "Activate Vigilance" if self.current_char == "Spiderman" else \
                    "Turn Off Awake" if is_awake else "Turn On Awake"

        menu_items = [
            {
                "type": "header",
                "title": "👑 DESKTOP COMPANION",
                "subtitle": f"{self.current_char} • Awake mode {'on' if is_awake else 'off'}",
                "icon_img": self.menu_header_icon
            },
            {
                "icon": "⚡",
                "label": awake_lbl,
                "shortcut": self.shortcut_for("awake"),
                "command": self.toggle_jiggler
            },
            {"icon": "⚙️", "label": "Settings", "command": self.open_settings},
            {"icon": "⏳", "label": "Focus Session", "command": lambda: self.open_settings("focus")},
            {
                "icon": "👑" if self.current_char in ("Beru", "Igris") else ("🕷️" if self.current_char == "Spiderman" else "🐾"),
                "label": "Praise Companion" if self.current_char in ("Beru", "Igris") else ("High-Five Spidey" if self.current_char == "Spiderman" else "Pet Companion"),
                "command": self._praise
            },
            {"type": "separator"},
            {
                "icon": "🌍",
                "label": "Floor Gravity (Bottom Roam)",
                "shortcut": self.shortcut_for("gravity"),
                "checked": self.gravity_enabled,
                "command": self.toggle_gravity
            },
            {
                "icon": "🪑",
                "label": "Sit Silently (Stay in Place)",
                "shortcut": self.shortcut_for("sit"),
                "checked": self.sit_silently,
                "command": self.toggle_sit_silently
            },
            {"type": "separator"},
            {
                "icon": "⏰",
                "label": "Remind Me / Care",
                "submenu": [
                    {"icon": "⚙️", "label": "Reminder Settings", "command": lambda: self.open_settings("reminders")},
                    {
                        "icon": "⏱️",
                        "label": "Reminder Timing",
                        "submenu": [
                            {
                                "icon": "⚡",
                                "label": "Every 15 Minutes",
                                "checked": self.uniform_interval() == 15,
                                "command": lambda: self.set_reminder_interval(15)
                            },
                            {
                                "icon": "⏱️",
                                "label": "Every 30 Minutes",
                                "checked": self.uniform_interval() == 30,
                                "command": lambda: self.set_reminder_interval(30)
                            },
                            {
                                "icon": "⏳",
                                "label": "Every 45 Minutes",
                                "checked": self.uniform_interval() == 45,
                                "command": lambda: self.set_reminder_interval(45)
                            },
                            {
                                "icon": "🕐",
                                "label": "Every 60 Minutes",
                                "checked": self.uniform_interval() == 60,
                                "command": lambda: self.set_reminder_interval(60)
                            }
                        ]
                    },
                    {"type": "separator"},
                    {
                        "icon": "💧",
                        "label": "Drink Water Break",
                        "command": lambda: self.trigger_reminder("water")
                    },
                    {
                        "icon": "🧘",
                        "label": "Posture & Stretch Check",
                        "command": lambda: self.trigger_reminder("posture")
                    },
                    {
                        "icon": "👀",
                        "label": "20-20-20 Eye Relief",
                        "command": lambda: self.trigger_reminder("eye")
                    },
                    {
                        "icon": "🚶",
                        "label": "Stand Up & Walk",
                        "command": lambda: self.trigger_reminder("walk")
                    },
                    {
                        "icon": "☕",
                        "label": "Quick Rest / Coffee Break",
                        "command": lambda: self.trigger_reminder("coffee")
                    },
                    {"type": "separator"},
                    {
                        "icon": "🔔",
                        "label": "Auto-Reminders Active",
                        "checked": self.reminders_enabled,
                        "command": self.toggle_reminders
                    }
                ]
            },
            {
                "icon": "👤",
                "label": "Switch Companion",
                "submenu": [
                    {"icon": icon, "label": label, "checked": self.current_char == character,
                     "command": lambda name=character: self.switch_character(name)}
                    for character, (icon, label) in self.CHARACTER_MENU.items()
                ]
            },
            {
                "icon": "📏",
                "label": "Companion Size",
                "submenu": [
                    {
                        "icon": "▫️",
                        "label": "Tiny",
                        "checked": (self.size_name == "Tiny"),
                        "command": lambda: self.set_size_mode("Tiny")
                    },
                    {
                        "icon": "▪️",
                        "label": "Small (Default)",
                        "checked": (self.size_name == "Small"),
                        "command": lambda: self.set_size_mode("Small")
                    },
                    {
                        "icon": "◽",
                        "label": "Medium",
                        "checked": (self.size_name == "Medium"),
                        "command": lambda: self.set_size_mode("Medium")
                    },
                    {
                        "icon": "◻️",
                        "label": "Large",
                        "checked": (self.size_name == "Large"),
                        "command": lambda: self.set_size_mode("Large")
                    },
                ]
            },
            {
                "icon": "💬",
                "label": "Speech Bubbles",
                "checked": self.show_bubbles,
                "command": self._toggle_bubbles
            },
            {"type": "separator"},
            {
                "icon": "👁️",
                "label": "Hide Companion",
                "shortcut": self.shortcut_for("visibility"),
                "command": self.toggle_visibility
            },
            {
                "icon": "❌",
                "label": "Dismiss Application",
                "command": self.quit_app
            }
        ]

        if self.current_char == "Pip":
            menu_items[5:5] = [
                {"icon": "🤖", "label": "Pip Actions", "submenu": [
                    {"label": action, "command": lambda name=action: self.play_robot_action(name)}
                    for action in ROBOT_ACTIONS
                ]},
                {"icon": "🎨", "label": "Pip Finish", "submenu": [
                    {"label": finish, "checked": finish == self.robot_finish,
                     "command": lambda name=finish: self.set_robot_finish(name)}
                    for finish in ROBOT_FINISHES
                ]},
            ]
        self.context_menu = Win10LightContextMenu(self.root, menu_items)
        self.context_menu.show(e.x_root, e.y_root)

    def _toggle_bubbles(self):
        self.show_bubbles = not self.show_bubbles
        self._save_state()
        if self.show_bubbles:
            self.say("Comments ON! 💬", 30)
        else:
            self.bubble_text = None

    # ══════════════════════════════════════════════════════════════════
    #  PHYSICS & MAIN LOOP (Real Object Motion, Gravity & Sit Silently)
    # ══════════════════════════════════════════════════════════════════

    def _tick(self):
        self.frame += 1

        if self.state_timer > 0:
            self.state_timer -= 1
            if self.state_timer == 0:
                self.emotion = "idle"

        left, top = self.area.left, self.area.top
        max_x = max(left, self.area.right - self.win_w)
        ground_y = max(top, self.area.bottom - self.win_h)
        still = self.reduced_motion or self.focus_deadline is not None

        # Update dust puff particles
        for p in self.dust_particles[:]:
            p['x'] += p['vx']
            p['y'] += p['vy']
            p['size'] += 0.18
            p['life'] -= p['decay']
            if p['life'] <= 0:
                self.dust_particles.remove(p)

        # -------------------------------------------------------------
        # 1. Sit Silently Mode (Stationary in place, zero wandering)
        # -------------------------------------------------------------
        if self.sit_silently or still or self.is_dragging or not self.visible:
            self.vx *= 0.3
            self.vy *= 0.3
            if abs(self.vx) < 0.05: self.vx = 0.0
            if abs(self.vy) < 0.05: self.vy = 0.0
            self.flight_tilt *= 0.8
            self.target_x = self.pos_x
            self.target_y = self.pos_y

        # -------------------------------------------------------------
        # 2. Floor Gravity & Real Movement Physics
        # -------------------------------------------------------------
        else:
            # Spider-Man Edge Crawl Physics Check (if gravity is off and near edge)
            self.is_wall_crawling = False
            if self.current_char == "Spiderman" and not self.gravity_enabled:
                if self.pos_x <= left + 35:
                    self.is_wall_crawling = True
                    self.target_x = min(max_x, left + 22)
                    if random.random() < 0.015 and self.state_timer == 0:
                        self.target_y = random.randint(top, ground_y)
                elif self.pos_x >= max_x - 35:
                    self.is_wall_crawling = True
                    self.target_x = max(left, max_x - 22)
                    if random.random() < 0.015 and self.state_timer == 0:
                        self.target_y = random.randint(top, ground_y)

            # Gravity pull down towards ground floor
            if self.gravity_enabled:
                if self.pos_y < ground_y - 2:
                    self.vy += 1.4  # Gravitational acceleration
                    self.vy = min(18.0, self.vy)  # Terminal falling velocity
                    self.is_grounded = False
                else:
                    # Ground contact!
                    if not self.is_grounded and self.vy > 2.5:
                        # Impact landing squash and dust burst
                        self.landing_squash = min(0.35, self.vy * 0.035)
                        for _ in range(6):
                            self.dust_particles.append({
                                'x': (self.win_w // 2) + random.uniform(-16, 16),
                                'y': self.win_h - 10 + random.uniform(-2, 2),
                                'vx': random.uniform(-1.8, 1.8),
                                'vy': random.uniform(-1.2, -0.2),
                                'size': random.uniform(3.0, 5.0),
                                'life': 1.0,
                                'decay': random.uniform(0.08, 0.14)
                            })
                    self.pos_y = float(ground_y)
                    self.target_y = float(ground_y)
                    self.vy = 0.0
                    self.is_grounded = True

                # Autonomous wander strictly on bottom floor horizontally
                if random.random() < 0.008 and self.state_timer == 0:
                    wander_range = 280
                    new_tx = self.pos_x + random.randint(-wander_range, wander_range)
                    self.target_x = max(left, min(max_x, new_tx))
                    self.target_y = float(ground_y)

            else:
                # Gravity OFF (Free Roam)
                self.is_grounded = False
                if random.random() < 0.007 and self.state_timer == 0:
                    self.target_x, self.target_y = self.area.clamp(
                        self.pos_x + random.randint(-220, 220), self.pos_y + random.randint(-140, 140),
                        self.win_w, self.win_h,
                    )

            # Realistic Inertia & Velocity Easing
            # Horizontal motion
            dx = self.target_x - self.pos_x
            if abs(dx) > 3.0:
                max_spd_x = 6.8 if self.current_char in ("Beru", "Spiderman") else 4.2
                desired_vx = max(-max_spd_x, min(max_spd_x, dx * 0.14))
                self.vx += (desired_vx - self.vx) * 0.22
            else:
                self.vx *= 0.65
                if abs(self.vx) < 0.08:
                    self.vx = 0.0

            # Vertical motion (if not grounded in gravity mode)
            if not (self.gravity_enabled and self.is_grounded):
                dy = self.target_y - self.pos_y
                if abs(dy) > 3.0:
                    max_spd_y = 6.0 if self.current_char in ("Beru", "Spiderman") else 3.8
                    desired_vy = max(-max_spd_y, min(max_spd_y, dy * 0.14))
                    self.vy += (desired_vy - self.vy) * 0.20
                else:
                    self.vy *= 0.65
                    if abs(self.vy) < 0.08:
                        self.vy = 0.0

            # Integrate position
            self.pos_x += self.vx
            self.pos_y += self.vy

            # Clamp boundaries
            self.pos_x = max(left, min(max_x, self.pos_x))
            if self.gravity_enabled:
                if self.pos_y >= ground_y:
                    self.pos_y = float(ground_y)
                    self.vy = 0.0
                    self.is_grounded = True
            else:
                self.pos_y = max(top, min(ground_y, self.pos_y))

            position = (int(self.pos_x), int(self.pos_y))
            if position != (self.x, self.y):
                self.x, self.y = position
                move_window(self.root, *position)

            # Direction & Flight Tilt
            if abs(self.vx) > 0.35:
                self.renderer.direction = 1 if self.vx > 0 else -1
            if self.current_char in ("Beru", "Spiderman", "Pip"):
                self.flight_tilt = max(-18.0, min(18.0, self.vx * -2.4))
            else:
                self.flight_tilt *= 0.8

            # Stride accumulation for realistic walk cycle
            speed = math.hypot(self.vx, self.vy)
            if speed > 0.3:
                self.walk_cycle += speed * 0.15
                # Spawn running dust puffs on floor
                if self.is_grounded and abs(self.vx) > 1.2 and random.random() < 0.35:
                    paw_dir = -1 if self.vx > 0 else 1
                    self.dust_particles.append({
                        'x': (self.win_w // 2) + paw_dir * 14 + random.uniform(-4, 4),
                        'y': self.win_h - 10 + random.uniform(-2, 2),
                        'vx': paw_dir * random.uniform(0.6, 1.4),
                        'vy': random.uniform(-0.8, -0.2),
                        'size': random.uniform(2.5, 4.2),
                        'life': 1.0,
                        'decay': random.uniform(0.09, 0.15)
                    })

        # Elastic recovery from landing squash
        self.landing_squash *= 0.82

        if not still and self.visible and not self.active_reminder and not self.bubble_timer and random.random() < 0.003:
            self.say(random.choice(self.QUOTES[self.current_char]), duration=50)

        if self.bubble_timer > 0:
            self.bubble_timer -= 1
            if self.bubble_timer == 0:
                self.bubble_text = None

        if self.visible:
            self._draw_scene(still)
        self.root.after(90 if still or not self.visible else 35, self._tick)

    def _draw_scene(self, still=False):
        self.canvas.delete("all")

        # Ground dust puff particles
        for p in self.dust_particles if not still else ():
            r = p['size']
            alpha_ratio = p['life']
            dust_col = "#D4CDBC" if alpha_ratio > 0.5 else "#E2DDD2"
            self.canvas.create_oval(p['x'] - r, p['y'] - r, p['x'] + r, p['y'] + r,
                                    fill=dust_col, outline="")

        # Full Display Speech Bubble
        if self.bubble_text and self.show_bubbles:
            bx = self.win_w // 2
            by = 22
            max_txt_w = 230

            tmp_id = self.canvas.create_text(bx, by, text=self.bubble_text,
                                             fill="#FFFFFF", font=("Segoe UI", 8, "bold"),
                                             width=max_txt_w, justify="center")
            bbox = self.canvas.bbox(tmp_id)
            self.canvas.delete(tmp_id)

            if bbox:
                tx1, ty1, tx2, ty2 = bbox
                pad_x = 12
                pad_y = 6
                x1, y1, x2, y2 = tx1 - pad_x, ty1 - pad_y, tx2 + pad_x, ty2 + pad_y

                bubble_fill = "#141124" if self.current_char in ("Beru", "Igris") else \
                              ("#1A0C14" if self.current_char == "Spiderman" else "#211A14")
                border_accent = "#00F0FF" if self.current_char == "Beru" else \
                                ("#FF2A4D" if self.current_char == "Igris" else \
                                ("#FF2233" if self.current_char == "Spiderman" else \
                                ("#40C070" if self.current_char == "Cat" else "#FFAA33")))

                self.canvas.create_rectangle(x1, y1, x2, y2, fill=bubble_fill, outline=border_accent, width=1.5)
                self.canvas.create_polygon([bx - 5, y2, bx + 5, y2, bx, y2 + 6], fill=bubble_fill, outline=border_accent)

                self.canvas.create_text(bx, (y1 + y2) // 2, text=self.bubble_text,
                                        fill="#FFFFFF", font=("Segoe UI", 8, "bold"),
                                        width=max_txt_w, justify="center")

        # Render Character Sprite with dynamic physical attributes
        if still:
            pose = "idle"
            if self.current_char == "Pip":
                pose = "focus" if self.focus_deadline is not None else self.emotion
            key = (self.current_char, self.size_name, self.renderer.direction, pose, self.robot_finish)
            if key != self.still_frame_key:
                self.still_frame = self.renderer.render(emotion=pose, animate=False, robot_finish=self.robot_finish)
                self.still_frame_key = key
            photo = self.still_frame
        else:
            photo = self.renderer.render(
                frame=self.frame,
                emotion=self.emotion,
                flight_tilt=self.flight_tilt,
                is_active=self.jiggler.active,
                is_moving=(abs(self.vx) > 0.4 or abs(self.vy) > 0.4) and not self.sit_silently,
                is_wall_crawling=self.is_wall_crawling and not self.sit_silently,
                walk_cycle=self.walk_cycle,
                is_grounded=self.is_grounded,
                landing_squash=self.landing_squash,
                robot_age=self.frame - self.robot_pose_started,
                robot_finish=self.robot_finish,
            )
        self._current_photo = photo
        px = (self.win_w - self.pet_w) // 2
        py = self.bubble_space + (self.win_h - self.bubble_space - self.pet_h) // 2
        self.canvas.create_image(px, py, anchor="nw", image=photo)

    # ══════════════════════════════════════════════════════════════════
    #  HOTKEYS & SYSTEM TRAY
    # ══════════════════════════════════════════════════════════════════

    def _setup_hotkeys(self):
        self.hotkey_actions = {
            "awake": self.toggle_jiggler, "visibility": self.toggle_visibility,
            "gravity": self.toggle_gravity, "sit": self.toggle_sit_silently,
        }
        saved = self.saved_state.get("shortcuts", {})
        shortcuts = HOTKEY_DEFAULTS.copy()
        if isinstance(saved, dict):
            shortcuts.update({key: saved[key] for key in shortcuts if isinstance(saved.get(key), str)})
        self.hotkeys = GlobalHotkeys()
        try:
            self.shortcuts, self.unavailable_shortcuts = self.hotkeys.configure(shortcuts, allow_conflicts=True)
        except ValueError:
            self.shortcuts, self.unavailable_shortcuts = self.hotkeys.configure(HOTKEY_DEFAULTS, allow_conflicts=True)

    def shortcut_for(self, action):
        shortcut = self.shortcuts[action]
        return shortcut if shortcut not in self.unavailable_shortcuts else ""

    def uniform_interval(self):
        intervals = {self.care.intervals[key] for key in self.care.actions}
        return next(iter(intervals)) if len(intervals) == 1 else None

    def _setup_tray(self):
        def on_toggle(icon, item): self.root.after(0, self.toggle_jiggler)
        def on_hide(icon, item): self.root.after(0, self.toggle_visibility)
        def on_gravity(icon=None, item=None): self.root.after(0, self.toggle_gravity)
        def on_sit(icon=None, item=None): self.root.after(0, self.toggle_sit_silently)
        def on_switch(char): self.root.after(0, lambda: self.switch_character(char))
        def on_remind(key): self.root.after(0, lambda: self.trigger_reminder(key))
        def on_interval(mins): self.root.after(0, lambda: self.set_reminder_interval(mins))
        def on_quit(icon, item): self.root.after(0, self.quit_app)
        def on_settings(icon, item): self.root.after(0, self.open_settings)
        def on_focus(icon, item): self.root.after(0, lambda: self.open_settings("focus"))

        def tray_shortcut(label, action):
            shortcut = self.shortcut_for(action)
            return f"{label} ({shortcut})" if shortcut else label

        def create_char_item(char_name, label):
            return pystray.MenuItem(
                label,
                lambda: on_switch(char_name),
                checked=lambda item: self.current_char == char_name
            )

        char_menu = pystray.Menu(
            *(create_char_item(character, f"{icon} {label}")
              for character, (icon, label) in self.CHARACTER_MENU.items()),
        )

        timing_menu = pystray.Menu(
            pystray.MenuItem("Every 15 Minutes", lambda: on_interval(15), checked=lambda item: self.uniform_interval() == 15),
            pystray.MenuItem("Every 30 Minutes", lambda: on_interval(30), checked=lambda item: self.uniform_interval() == 30),
            pystray.MenuItem("Every 45 Minutes", lambda: on_interval(45), checked=lambda item: self.uniform_interval() == 45),
            pystray.MenuItem("Every 60 Minutes", lambda: on_interval(60), checked=lambda item: self.uniform_interval() == 60),
        )

        remind_menu = pystray.Menu(
            pystray.MenuItem("⚙️ Reminder Settings", lambda: self.root.after(0, lambda: self.open_settings("reminders"))),
            pystray.MenuItem("💧 Drink Water", lambda: on_remind("water")),
            pystray.MenuItem("🧘 Posture & Stretch", lambda: on_remind("posture")),
            pystray.MenuItem("👀 20-20-20 Eye Break", lambda: on_remind("eye")),
            pystray.MenuItem("🚶 Stand & Walk", lambda: on_remind("walk")),
            pystray.MenuItem("☕ Coffee / Tea", lambda: on_remind("coffee")),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("⏱️ Interval", timing_menu),
            pystray.MenuItem("Auto-Reminders Active", lambda: self.root.after(0, self.toggle_reminders), checked=lambda item: self.reminders_enabled)
        )

        tray_menu = pystray.Menu(
            pystray.MenuItem("Show Companion", lambda: self.root.after(0, self.show_companion),
                             default=True, visible=False),
            pystray.MenuItem(lambda item: tray_shortcut("Awake Mode", "awake"), on_toggle,
                             checked=lambda item: self.jiggler.active),
            pystray.MenuItem("Settings", on_settings),
            pystray.MenuItem(lambda item: "Focus Session (Running)" if self.focus_deadline is not None else "Focus Session", on_focus),
            pystray.MenuItem("🌍 Floor Gravity (Bottom Roam)", lambda item: on_gravity(), checked=lambda item: self.gravity_enabled),
            pystray.MenuItem("🪑 Sit Silently (Stay)", lambda item: on_sit(), checked=lambda item: self.sit_silently),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("👤 Character", char_menu),
            pystray.MenuItem("⏰ Reminders", remind_menu),
            pystray.MenuItem(lambda item: tray_shortcut("Hide Companion" if self.visible else "Show Companion", "visibility"), on_hide),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Exit", on_quit)
        )

        self.tray_icon = pystray.Icon(
            "desktop_companion",
            self._create_tray_image(),
            self._tray_title(),
            tray_menu
        )

        def run_tray_safely():
            try:
                self.tray_icon.run()
            except Exception:
                pass
        threading.Thread(target=run_tray_safely, daemon=True).start()

    def _create_tray_image(self):
        icon_path = os.path.join(os.path.dirname(__file__), "assets", "app_icon.png")
        if os.path.exists(icon_path):
            try:
                img = Image.open(icon_path).convert("RGBA").resize((64, 64), Image.LANCZOS)
                d = ImageDraw.Draw(img)
                if self.jiggler.active:
                    # Glowing cyan/neon dot on bottom right for awake status
                    d.ellipse([42, 42, 60, 60], fill=(0, 240, 255, 140))
                    d.ellipse([45, 45, 57, 57], fill=(0, 255, 200, 255))
                return img
            except Exception:
                pass

        # Fallback procedural icon
        img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        bg_col = (18, 12, 32, 255) if self.current_char == "Beru" else \
                 ((32, 10, 18, 255) if self.current_char == "Igris" else \
                 ((220, 20, 45, 255) if self.current_char == "Spiderman" else \
                 ((255, 220, 190, 255) if self.current_char == "Cat" else (242, 172, 98, 255))))
        d.ellipse([4, 4, 60, 60], fill=bg_col)
        dot_col = (0, 240, 255, 255) if self.jiggler.active else (140, 140, 150, 255)
        d.ellipse([44, 44, 58, 58], fill=dot_col)
        return img

    def _tray_title(self):
        state = "On" if self.jiggler.active else "Off"
        return f"Desktop Companion ({self.current_char}) - Awake Mode {state}"

    def _update_tray(self):
        try:
            if hasattr(self, "tray_icon") and self.tray_icon:
                self.tray_icon.title = self._tray_title()
                self.tray_icon.icon = self._create_tray_image()
                self.tray_icon.update_menu()
        except Exception:
            pass

    def quit_app(self):
        if self.context_menu:
            self.context_menu.dismiss_all()
        self.jiggler.set_active(False)
        self.hotkeys.close()
        self._save_state()
        try:
            if hasattr(self, "tray_icon") and self.tray_icon:
                self.tray_icon.stop()
        except Exception:
            pass
        self.root.destroy()

# ══════════════════════════════════════════════════════════════════════
#  ENTRY POINT
# ══════════════════════════════════════════════════════════════════════

def main():
    parser = argparse.ArgumentParser(description="Solo Leveling & Desktop Companion Suite")
    parser.add_argument("--char", choices=tuple(DesktopCompanionApp.CHARACTER_MENU), default=None,
                        help="Initial character to launch with")
    args, _ = parser.parse_known_args()

    with CompanionInstance() as instance:
        if instance.primary:
            enable_monitor_dpi_awareness()
            app = DesktopCompanionApp(default_char=args.char)
            instance.watch(app.root, app.show_companion)
            app.root.mainloop()

if __name__ == "__main__":
    main()
