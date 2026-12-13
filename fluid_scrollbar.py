"""Scrollbar personalizzata in stile Windows 11.

Sottile e senza frecce, si ingrandisce quando il puntatore le passa sopra.
Viene caricata solo quando Tkinter è disponibile, per non rompere l'uso
headless della logica di download.
"""

import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

# Pillow e il renderer vengono caricati solo quando serve disegnare il thumb.
ImageTk = None
ui_render = None


class FluidScrollbar(tk.Canvas):
    """Scrollbar fluida: thumb arrotondato che si allarga al passaggio del mouse."""

    THICKNESS = 14
    IDLE_WIDTH = 4
    HOVER_WIDTH = 10
    MIN_LENGTH = 28
    COLOR_IDLE = "#4f4f4f"
    COLOR_HOVER = "#909090"

    def __init__(self, master, orient="vertical", command=None, bg=None, **kwargs):
        if orient in ("vertical", "v"):
            width, height = self.THICKNESS, 1
        else:
            width, height = 1, self.THICKNESS
        if bg is None:
            try:
                bg = master.cget("bg")
            except Exception:
                bg = "#1a1a1a"
        super().__init__(master, width=width, height=height, bg=bg,
                         highlightthickness=0, bd=0, takefocus=0, **kwargs)
        self.orient = "vertical" if orient in ("vertical", "v") else "horizontal"
        self.command = command
        self._first = 0.0
        self._last = 1.0
        self._hover = False
        self._dragging = False
        self._thumb_width = self.IDLE_WIDTH
        self._anim_job = None
        self._drag_offset = 0.0
        self._thumb_cache = {}
        self.configure(cursor="arrow")
        self.bind("<Configure>", lambda _event: self._redraw())
        self.bind("<Map>", lambda _event: self._redraw())
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<Button-1>", self._on_press)
        self.bind("<B1-Motion>", self._on_drag)
        self.bind("<ButtonRelease-1>", self._on_release)

    # Stessa interfaccia di ttk.Scrollbar.
    def set(self, first, last):
        try:
            first = float(first)
            last = float(last)
        except (TypeError, ValueError):
            return
        self._first = min(max(first, 0.0), 1.0)
        self._last = min(max(last, 0.0), 1.0)
        self._redraw()

    def _visible(self):
        return max(0.0, min(1.0, self._last - self._first))

    def _track_length(self):
        if self.orient == "vertical":
            return max(1, self.winfo_height() - 4)
        return max(1, self.winfo_width() - 4)

    def _geometry(self):
        pad = 2
        track = self._track_length()
        visible = self._visible()
        length = max(self.MIN_LENGTH, track * visible)
        length = min(length, track)
        # Il thumb ha una lunghezza minima: la corsa utile è quindi
        # (track - length), da mappare sull'intervallo di scorrimento
        # (1 - visible). Senza questo il thumb non raggiunge il fondo.
        movable = max(0.0, track - length)
        scrollable = max(1e-9, 1.0 - visible)
        offset = pad + min(1.0, max(0.0, self._first / scrollable)) * movable
        return pad, track, length, offset, visible

    def _redraw(self):
        self.delete("thumb")
        if not self.winfo_ismapped():
            return
        pad, track, length, offset, visible = self._geometry()
        if visible >= 0.999:
            return
        thickness = self._thumb_width
        hover = self._hover or self._dragging
        photo = self._thumb_photo(thickness, length, hover)
        if photo is not None:
            if self.orient == "vertical":
                x = (self.winfo_width() - thickness) / 2
                self.create_image(x, offset, anchor="nw", image=photo, tags="thumb")
            else:
                y = (self.winfo_height() - thickness) / 2
                self.create_image(offset, y, anchor="nw", image=photo, tags="thumb")
            return
        if self.orient == "vertical":
            x0 = (self.winfo_width() - thickness) / 2
            x1 = x0 + thickness
            y0, y1 = offset, offset + length
        else:
            y0 = (self.winfo_height() - thickness) / 2
            y1 = y0 + thickness
            x0, x1 = offset, offset + length
        color = self.COLOR_HOVER if hover else self.COLOR_IDLE
        radius = thickness / 2
        if self.orient == "vertical":
            self.create_oval(x0, y0, x1, y0 + thickness, fill=color, outline="", tags="thumb")
            self.create_oval(x0, y1 - thickness, x1, y1, fill=color, outline="", tags="thumb")
            self.create_rectangle(x0, y0 + radius, x1, y1 - radius,
                                  fill=color, outline="", tags="thumb")
        else:
            self.create_oval(x0, y0, x0 + thickness, y1, fill=color, outline="", tags="thumb")
            self.create_oval(x1 - thickness, y0, x1, y1, fill=color, outline="", tags="thumb")
            self.create_rectangle(x0 + radius, y0, x1 - radius, y1,
                                  fill=color, outline="", tags="thumb")

    def _thumb_photo(self, width, height, hover):
        global ImageTk, ui_render
        if ImageTk is None or ui_render is None:
            try:
                from PIL import ImageTk as _ImageTk

                import ui_render as _ui_render
            except Exception:
                return None
            ImageTk, ui_render = _ImageTk, _ui_render
        key = (int(round(width)), int(round(height)), bool(hover))
        photo = self._thumb_cache.get(key)
        if photo is None:
            if len(self._thumb_cache) > 60:
                self._thumb_cache.clear()
            photo = ImageTk.PhotoImage(
                ui_render.pill_thumb(key[0], key[1], hover))
            self._thumb_cache[key] = photo
        return photo

    def _animate_width(self, target):
        if self._anim_job is not None:
            try:
                self.after_cancel(self._anim_job)
            except Exception:
                pass
            self._anim_job = None
        if self._thumb_width == target:
            return
        step = 2 if target > self._thumb_width else -2

        def tick():
            self._anim_job = None
            value = self._thumb_width + step
            if (step > 0 and value >= target) or (step < 0 and value <= target):
                value = target
            self._thumb_width = value
            self._redraw()
            if value != target:
                self._anim_job = self.after(12, tick)

        self._anim_job = self.after(12, tick)

    def _on_enter(self, _event):
        self._hover = True
        self._animate_width(self.HOVER_WIDTH)

    def _on_leave(self, _event):
        self._hover = False
        if not self._dragging:
            self._animate_width(self.IDLE_WIDTH)

    def _pointer(self, event):
        return event.y if self.orient == "vertical" else event.x

    def _on_press(self, event):
        if self._visible() >= 0.999 or self.command is None:
            return
        pad, track, length, offset, visible = self._geometry()
        pos = self._pointer(event)
        if offset <= pos <= offset + length:
            self._drag_offset = pos - offset
        else:
            self._drag_offset = length / 2
            self._scroll_to(pos)
        self._dragging = True
        self._redraw()

    def _scroll_to(self, pos):
        pad, track, length, offset, visible = self._geometry()
        movable = max(1e-9, track - length)
        ratio = (pos - pad - self._drag_offset) / movable
        first = max(0.0, min(ratio, 1.0)) * max(0.0, 1.0 - visible)
        if abs(first - self._first) < 1e-6:
            return
        self._first = first
        self._last = first + visible
        try:
            self.command("moveto", first)
        except Exception:
            pass
        self._redraw()

    def _on_drag(self, event):
        if self._dragging:
            self._scroll_to(self._pointer(event))

    def _on_release(self, _event):
        self._dragging = False
        if not self._hover:
            self._animate_width(self.IDLE_WIDTH)
        self._redraw()


# ----------------------------------------------------------------------
# Widget con bordi arrotondati (pulsanti e barra di input a pillola)
# ----------------------------------------------------------------------
def _pil_modules():
    """Restituisce (ImageTk, ui_render) se disponibili, altrimenti (None, None)."""
    global ImageTk, ui_render
    if ImageTk is None or ui_render is None:
        try:
            from PIL import ImageTk as _ImageTk

            import ui_render as _ui_render
        except Exception:
            return None, None
        ImageTk, ui_render = _ImageTk, _ui_render
    return ImageTk, ui_render


def _parent_background(master, default="#0d0d0d"):
    for key in ("bg", "background"):
        try:
            return master.cget(key)
        except Exception:
            continue
    try:
        return ttk.Style(master).lookup("TFrame", "background") or default
    except Exception:
        return default


_SHAPE_CACHE = {}


def _shape_photo(width, height, fill, border, radius):
    image_tk, renderer = _pil_modules()
    if image_tk is None:
        return None
    key = (width, height, fill, border, radius)
    photo = _SHAPE_CACHE.get(key)
    if photo is None:
        if len(_SHAPE_CACHE) > 200:
            _SHAPE_CACHE.clear()
        photo = image_tk.PhotoImage(renderer.rounded_box(
            width, height, fill, border=border, radius=radius))
        _SHAPE_CACHE[key] = photo
    return photo


_CORNER_CACHE = {}


def _corner_photos(tile_width, tile_height, edge_x, edge_y, fill, border, radius):
    """I quattro angoli (immagini piccole, riusate a qualsiasi dimensione)."""
    image_tk, renderer = _pil_modules()
    if image_tk is None:
        return None
    key = (tile_width, tile_height, edge_x, edge_y, fill, border, radius)
    photos = _CORNER_CACHE.get(key)
    if photos is None:
        tile = renderer.rounded_box(tile_width, tile_height, fill, border=border, radius=radius)
        photos = _CORNER_CACHE[key] = [
            image_tk.PhotoImage(tile.crop((x, y, x + edge_x, y + edge_y)))
            for x, y in ((0, 0), (tile_width - edge_x, 0), (0, tile_height - edge_y),
                         (tile_width - edge_x, tile_height - edge_y))]
    return photos


def _draw_shape_tiled(canvas, width, height, fill, border, radius, tag):
    """Angoli come immagini e lati come rettangoli: ridimensionare non
    richiede di ridisegnare un'immagine grande quanto il riquadro."""
    corner = height / 2 if radius is None else min(height / 2, radius)
    edge_x = int(corner + 0.999) + 2
    if width < 2 * edge_x + 2:
        return False
    # Forme basse (pillole): due estremità a tutta altezza.
    if height <= 2 * edge_x + 1:
        edge_y, tile_height = height, height
    else:
        edge_y, tile_height = edge_x, 2 * edge_x + 1
    photos = _corner_photos(2 * edge_x + 1, tile_height, edge_x, edge_y,
                            fill, border, corner)
    if photos is None:
        return False

    def box(x0, y0, x1, y1, color):
        if x1 > x0 and y1 > y0:
            canvas.create_rectangle(x0, y0, x1, y1, fill=color, outline="", tags=tag)

    box(edge_x, 0, width - edge_x, height, fill)
    if height > 2 * edge_y:
        box(0, edge_y, width, height - edge_y, fill)
    if border:
        box(edge_x, 0, width - edge_x, 1, border)
        box(edge_x, height - 1, width - edge_x, height, border)
        if height > 2 * edge_y:
            box(0, edge_y, 1, height - edge_y, border)
            box(width - 1, edge_y, width, height - edge_y, border)
    canvas.create_image(0, 0, anchor="nw", image=photos[0], tags=tag)
    canvas.create_image(width - edge_x, 0, anchor="nw", image=photos[1], tags=tag)
    if height > edge_y:
        canvas.create_image(0, height - edge_y, anchor="nw", image=photos[2], tags=tag)
        canvas.create_image(width - edge_x, height - edge_y, anchor="nw",
                            image=photos[3], tags=tag)
    return True


def _draw_shape(canvas, width, height, fill, border, radius, tag):
    """Disegna la forma arrotondata; senza Pillow ripiega su ovali e rettangoli."""
    if _draw_shape_tiled(canvas, width, height, fill, border, radius, tag):
        return
    photo = _shape_photo(width, height, fill, border, radius)
    if photo is not None:
        canvas.create_image(0, 0, anchor="nw", image=photo, tags=tag)
        return
    r = min(radius if radius is not None else height / 2, height / 2)
    for color, inset in ((border, 0), (fill, 1)):
        if not color:
            continue
        x0, y0, x1, y1 = inset, inset, width - inset, height - inset
        d = max(0, 2 * (r - inset))
        canvas.create_oval(x0, y0, x0 + d, y0 + d, fill=color, outline="", tags=tag)
        canvas.create_oval(x1 - d, y0, x1, y0 + d, fill=color, outline="", tags=tag)
        canvas.create_oval(x0, y1 - d, x0 + d, y1, fill=color, outline="", tags=tag)
        canvas.create_oval(x1 - d, y1 - d, x1, y1, fill=color, outline="", tags=tag)
        canvas.create_rectangle(x0 + d / 2, y0, x1 - d / 2, y1, fill=color, outline="", tags=tag)
        canvas.create_rectangle(x0, y0 + d / 2, x1, y1 - d / 2, fill=color, outline="", tags=tag)


class RoundedButton(tk.Canvas):
    """Pulsante con angoli arrotondati, compatibile con l'uso di ttk.Button."""

    FAMILY = "Roboto"
    SIZE = 10
    HEIGHT = 38
    _IGNORED = ("padding", "image", "compound", "underline", "textvariable",
                "activeforeground", "activebackground", "disabledforeground",
                "relief", "bd", "borderwidth", "highlightthickness", "overrelief")
    PADX = 16
    RADIUS = 10
    THEMES = {
        "normal": {"fill": "#171717", "border": "#2c2c2c", "hover_fill": "#262626",
                   "hover_border": "#4a4a4a", "press_fill": "#0f0f0f",
                   "press_border": "#e10600", "fg": "#e6e6e6", "hover_fg": "#ffffff",
                   "dis_fill": "#101010", "dis_border": "#1a1a1a", "dis_fg": "#666666"},
        "accent": {"fill": "#e10600", "border": "#e10600", "hover_fill": "#ff1a1a",
                   "hover_border": "#ff1a1a", "press_fill": "#a90000",
                   "press_border": "#a90000", "fg": "#ffffff", "hover_fg": "#ffffff",
                   "dis_fill": "#2a1414", "dis_border": "#2a1414", "dis_fg": "#777777"},
    }

    def __init__(self, master, text="", command=None, style="", width=None,
                 font=None, fg=None, foreground=None, state="normal",
                 height=None, takefocus=True, padx=None, pady=None, **kwargs):
        # Opzioni tipiche di ttk.Button / tk.Button non applicabili qui.
        for ignored in self._IGNORED:
            kwargs.pop(ignored, None)
        self._padx = self.PADX if padx is None else padx
        self._pady = 7 if pady is None else pady
        kwargs.pop("bg", None)
        kwargs.pop("background", None)
        super().__init__(master, bd=0, highlightthickness=0, bg=_parent_background(master),
                         takefocus=takefocus, cursor=kwargs.pop("cursor", "hand2"), **kwargs)
        self._text = text
        self._command = command
        self._style = style or ""
        self._chars = width
        self._fg_override = fg or foreground
        self._font_spec = font
        self._min_height = height or self.HEIGHT
        self._disabled = str(state) == "disabled"
        self._hover = False
        self._pressed = False
        self._focused = False
        self._font = None
        self._apply_font()
        self._fit()
        for sequence, handler in (("<Enter>", self._on_enter), ("<Leave>", self._on_leave),
                                  ("<ButtonPress-1>", self._on_press),
                                  ("<ButtonRelease-1>", self._on_release),
                                  ("<FocusIn>", self._on_focus_in),
                                  ("<FocusOut>", self._on_focus_out),
                                  ("<Return>", self._on_key), ("<space>", self._on_key),
                                  ("<Configure>", lambda _e: self._redraw())):
            self.bind(sequence, handler)

    # -- misure e disegno -------------------------------------------------
    def _theme(self):
        return self.THEMES["accent" if "Accent" in self._style else "normal"]

    def _apply_font(self):
        spec = self._font_spec or (self.FAMILY, self.SIZE, "bold")
        try:
            self._font = tkfont.Font(root=self, font=spec) if not isinstance(spec, tkfont.Font) else spec
        except tk.TclError:
            self._font = tkfont.Font(root=self, family=self.FAMILY, size=self.SIZE, weight="bold")

    def _fit(self):
        if self._chars:
            text_width = self._font.measure("0") * int(self._chars)
        else:
            text_width = self._font.measure(self._text)
        width = text_width + 2 * self._padx
        height = max(self._min_height, self._font.metrics("linespace") + 2 * self._pady)
        super().configure(width=width, height=height)

    def _colors(self):
        theme = self._theme()
        if self._disabled:
            return theme["dis_fill"], theme["dis_border"], theme["dis_fg"]
        if self._pressed and self._hover:
            return theme["press_fill"], theme["press_border"], self._fg_override or theme["fg"]
        if self._hover:
            return (theme["hover_fill"], theme["hover_border"],
                    self._fg_override or theme["hover_fg"])
        border = theme["hover_border"] if self._focused else theme["border"]
        return theme["fill"], border, self._fg_override or theme["fg"]

    def _redraw(self):
        self.delete("all")
        width = max(self.winfo_width(), int(self.cget("width")))
        height = max(self.winfo_height(), int(self.cget("height")))
        if width <= 4 or height <= 4:
            return
        fill, border, text_color = self._colors()
        _draw_shape(self, width, height, fill, border, self.RADIUS, "shape")
        self.create_text(width / 2, height / 2, text=self._text, font=self._font,
                         fill=text_color, tags="label")

    # -- eventi -----------------------------------------------------------
    def _on_enter(self, _event):
        self._hover = True
        self._redraw()

    def _on_leave(self, _event):
        self._hover = False
        self._pressed = False
        self._redraw()

    def _on_press(self, _event):
        if self._disabled:
            return
        self._pressed = True
        self.focus_set()
        self._redraw()

    def _on_release(self, event):
        was_pressed = self._pressed
        self._pressed = False
        self._redraw()
        inside = 0 <= event.x < self.winfo_width() and 0 <= event.y < self.winfo_height()
        if was_pressed and inside and not self._disabled:
            self.invoke()

    def _on_focus_in(self, _event):
        self._focused = True
        self._redraw()

    def _on_focus_out(self, _event):
        self._focused = False
        self._redraw()

    def _on_key(self, _event):
        if not self._disabled:
            self.invoke()
        return "break"

    # -- API compatibile con ttk.Button -----------------------------------
    def invoke(self):
        if self._disabled or self._command is None:
            return None
        return self._command()

    def state(self, spec=None):
        if spec is None:
            return ("disabled",) if self._disabled else ()
        for flag in spec:
            if flag == "disabled":
                self._disabled = True
            elif flag == "!disabled":
                self._disabled = False
        self.configure(cursor="arrow" if self._disabled else "hand2")
        self._redraw()
        return ()

    def instate(self, spec, callback=None):
        matches = all((flag == "disabled") == self._disabled if not flag.startswith("!")
                      else (flag[1:] == "disabled") != self._disabled for flag in spec)
        if matches and callback is not None:
            return callback()
        return matches

    def configure(self, cnf=None, **kw):
        if isinstance(cnf, dict):
            kw = {**cnf, **kw}
        elif isinstance(cnf, str):
            return self.cget(cnf)
        refit = False
        if "text" in kw:
            self._text = kw.pop("text")
            refit = True
        if "command" in kw:
            self._command = kw.pop("command")
        if "state" in kw:
            self._disabled = str(kw.pop("state")) == "disabled"
            kw.setdefault("cursor", "arrow" if self._disabled else "hand2")
        if "style" in kw:
            self._style = kw.pop("style") or ""
        if "width" in kw:
            self._chars = kw.pop("width")
            refit = True
        if "font" in kw:
            self._font_spec = kw.pop("font")
            self._apply_font()
            refit = True
        for key in ("fg", "foreground"):
            if key in kw:
                self._fg_override = kw.pop(key)
        for ignored in self._IGNORED:
            kw.pop(ignored, None)
        if refit:
            self._fit()
        result = super().configure(**kw) if kw else None
        self._redraw()
        return result

    config = configure

    def cget(self, key):
        if key == "text":
            return self._text
        if key == "command":
            return self._command
        if key == "state":
            return "disabled" if self._disabled else "normal"
        if key == "style":
            return self._style
        return super().cget(key)

    __getitem__ = cget

    def __setitem__(self, key, value):
        self.configure(**{key: value})


class PillEntryFrame(tk.Canvas):
    """Contenitore a pillola (estremità semicircolari) per una ttk.Entry."""

    def __init__(self, master, height=46, fill="#171717", border="#383838",
                 focus_border="#e10600", pad=22, **kwargs):
        # Larghezza richiesta minima: con fill/expand è il layout a decidere,
        # senza spingere fuori dalla finestra i widget vicini.
        kwargs.setdefault("width", 40)
        super().__init__(master, height=height, bd=0, highlightthickness=0,
                         bg=_parent_background(master), takefocus=0, **kwargs)
        self._fill = fill
        self._border = border
        self._focus_border = focus_border
        self._pad = pad
        self._focused = False
        self._entry = None
        self.bind("<Configure>", lambda _e: self._redraw())

    def attach(self, entry, fit_width=False):
        """Inserisce l'entry (figlia di questo canvas) dentro la forma.

        Con ``fit_width`` la forma prende la larghezza richiesta dall'entry
        (campi con ``width=`` in caratteri); altrimenti si adatta al layout.
        """
        self._entry = entry
        if fit_width:
            self.configure(width=entry.winfo_reqwidth() + 2 * self._pad)
        entry.place(in_=self, x=self._pad, rely=0.5, anchor="w", relwidth=1.0,
                    width=-2 * self._pad)
        entry.bind("<FocusIn>", lambda _e: self._set_focus(True), add="+")
        entry.bind("<FocusOut>", lambda _e: self._set_focus(False), add="+")
        entry.lift()
        self._redraw()

    def _set_focus(self, focused):
        self._focused = focused
        self._redraw()

    def _redraw(self):
        self.delete("all")
        width, height = self.winfo_width(), self.winfo_height()
        if width <= 8 or height <= 8:
            return
        border = self._focus_border if self._focused else self._border
        _draw_shape(self, width, height, self._fill, border, None, "shape")
        if self._entry is not None:
            self._entry.lift()


class RoundedPanel(tk.Canvas):
    """Riquadro con angoli arrotondati; i widget vanno inseriti in ``body``."""

    def __init__(self, master, fill="#1a1a1a", border="#292929", radius=12,
                 padx=12, pady=10, fit_height=False, **kwargs):
        # Dimensioni richieste contenute: nel modo "fill" decide il layout.
        kwargs.setdefault("width", 40)
        kwargs.setdefault("height", 150)
        super().__init__(master, bd=0, highlightthickness=0,
                         bg=_parent_background(master), takefocus=0, **kwargs)
        self._fill = fill
        self._border = border
        self._radius = radius
        self._padx = padx
        self._pady = pady
        self._fit_height = fit_height
        self.body = tk.Frame(self, bg=fill)
        self._window = self.create_window(padx, pady, anchor="nw", window=self.body)
        self.bind("<Configure>", self._on_configure)
        self.body.bind("<Configure>", self._on_body)
        self.after_idle(self._on_body)

    def _on_configure(self, event):
        width, height = event.width, event.height
        self.itemconfigure(self._window, width=max(1, width - 2 * self._padx))
        if not self._fit_height:
            self.itemconfigure(self._window, height=max(1, height - 2 * self._pady))
        self.delete("shape")
        if width > 8 and height > 8:
            _draw_shape(self, width, height, self._fill, self._border, self._radius, "shape")
            self.tag_lower("shape")

    def _on_body(self, _event=None):
        if not self._fit_height:
            return
        try:
            needed = self.body.winfo_reqheight() + 2 * self._pady
            if int(float(self.cget("height"))) != needed:
                self.configure(height=needed)
        except tk.TclError:
            pass
