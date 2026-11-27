"""
Pump Curve Drawing App
======================

A small, dependency-free (pure tkinter) desktop app for drawing pump curves.

Features
--------
* Toggle between Metric (Q in l/s, H in bar) and Imperial (Q in gpm, H in psi).
  Switching units re-labels the axes and converts every value on screen.
* Left sidebar where curves are organised as collapsible "folders". Each curve
  folder contains the coordinate points the user entered.
* Add as many curves and as many points per curve as you like.
* Each curve can be named and given a colour. The curve (the points joined
  together) is drawn in the main pane in that colour, with its name shown next
  to it.
* Save / Load projects to a .json file.

Values are stored internally in a metric base (l/s, bar) so toggling units never
loses precision -- only the displayed/entered representation changes.

Packaged with PyInstaller -> single self-contained .exe, no installation needed.
"""

import json
import tkinter as tk
from tkinter import ttk, colorchooser, filedialog, messagebox


# --------------------------------------------------------------------------- #
# Unit handling
# --------------------------------------------------------------------------- #
# Internal storage base units: flow = litres/second (l/s),
#                              head = metres of water column (m).
# All conversion factors are derived from physical constants so the metric <->
# imperial round-trip is exact.
#
# Flow:  1 US gallon = 3.785411784 L,  so 1 gpm = 3.785411784 / 60 l/s.
GPM_PER_LPS = 60.0 / 3.785411784           # 1 l/s -> US gallons per minute  (15.850323...)
#
# Head:  pressure of a 1 m water column = rho * g * h
#        = 1000 kg/m^3 * 9.80665 m/s^2 * 1 m = 9806.65 Pa.
#        1 psi = 6894.757293168 Pa.
WATER_RHO = 1000.0          # kg/m^3
GRAVITY = 9.80665           # m/s^2  (standard gravity)
PA_PER_PSI = 6894.757293168
PA_PER_M_HEAD = WATER_RHO * GRAVITY        # 9806.65 Pa per metre of water
PSI_PER_M_HEAD = PA_PER_M_HEAD / PA_PER_PSI  # 1 m water -> psi  (1.4223343...)

UNITS = {
    "metric": {
        "flow_label": "l/s",
        "head_label": "m",
        "flow_to_display": lambda q_lps: q_lps,
        "flow_to_base": lambda q_disp: q_disp,
        "head_to_display": lambda h_m: h_m,
        "head_to_base": lambda h_disp: h_disp,
    },
    "imperial": {
        "flow_label": "gpm",
        "head_label": "psi",
        "flow_to_display": lambda q_lps: q_lps * GPM_PER_LPS,
        "flow_to_base": lambda q_disp: q_disp / GPM_PER_LPS,
        "head_to_display": lambda h_m: h_m * PSI_PER_M_HEAD,
        "head_to_base": lambda h_disp: h_disp / PSI_PER_M_HEAD,
    },
}

DEFAULT_COLORS = [
    "#e6194B", "#3cb44b", "#4363d8", "#f58231", "#911eb4",
    "#42d4f4", "#f032e6", "#bfef45", "#fabed4", "#469990",
]


class Curve:
    """A named, coloured pump curve made of (flow, head) points in base units."""

    def __init__(self, name, color):
        self.name = name
        self.color = color
        # points: list of [flow_lps, head_m]  (base units: l/s and metres of head)
        self.points = []

    def to_dict(self):
        return {"name": self.name, "color": self.color, "points": self.points}

    @classmethod
    def from_dict(cls, d):
        c = cls(d.get("name", "Curve"), d.get("color", "#4363d8"))
        c.points = [[float(p[0]), float(p[1])] for p in d.get("points", [])]
        return c


# --------------------------------------------------------------------------- #
# Main application
# --------------------------------------------------------------------------- #
class PumpCurveApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Pump Curve Designer")
        self.geometry("1100x720")
        self.minsize(820, 560)

        self.curves = []                 # list[Curve]
        self.unit = tk.StringVar(value="metric")
        self._color_cycle = 0

        self._build_menu()
        self._build_toolbar()
        self._build_body()

        # Start with one example curve so the UI is not empty.
        self._seed_example()
        self._refresh_tree()
        self._redraw()

    # ------------------------------------------------------------------ #
    # UI construction
    # ------------------------------------------------------------------ #
    def _build_menu(self):
        menubar = tk.Menu(self)
        filemenu = tk.Menu(menubar, tearoff=0)
        filemenu.add_command(label="New project", command=self._new_project)
        filemenu.add_command(label="Open...", command=self._load_project)
        filemenu.add_command(label="Save as...", command=self._save_project)
        filemenu.add_separator()
        filemenu.add_command(label="Exit", command=self.destroy)
        menubar.add_cascade(label="File", menu=filemenu)
        self.config(menu=menubar)

    def _build_toolbar(self):
        bar = ttk.Frame(self, padding=(8, 6))
        bar.pack(side=tk.TOP, fill=tk.X)

        ttk.Label(bar, text="Units:").pack(side=tk.LEFT)
        ttk.Radiobutton(
            bar, text="Metric  (l/s, bar)", value="metric",
            variable=self.unit, command=self._on_unit_change,
        ).pack(side=tk.LEFT, padx=(4, 0))
        ttk.Radiobutton(
            bar, text="Imperial  (gpm, psi)", value="imperial",
            variable=self.unit, command=self._on_unit_change,
        ).pack(side=tk.LEFT, padx=(4, 12))

        ttk.Separator(bar, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=6)
        ttk.Button(bar, text="New curve", command=self._add_curve).pack(side=tk.LEFT, padx=2)
        ttk.Button(bar, text="Rename", command=self._rename_curve).pack(side=tk.LEFT, padx=2)
        ttk.Button(bar, text="Colour", command=self._recolor_curve).pack(side=tk.LEFT, padx=2)
        ttk.Button(bar, text="Delete", command=self._delete_selected).pack(side=tk.LEFT, padx=2)

    def _build_body(self):
        body = ttk.Panedwindow(self, orient=tk.HORIZONTAL)
        body.pack(fill=tk.BOTH, expand=True)

        # ---- Left sidebar -------------------------------------------- #
        sidebar = ttk.Frame(body, padding=6)
        body.add(sidebar, weight=0)

        ttk.Label(sidebar, text="Curves", font=("Segoe UI", 10, "bold")).pack(anchor=tk.W)

        tree_frame = ttk.Frame(sidebar)
        tree_frame.pack(fill=tk.BOTH, expand=True, pady=(4, 6))
        self.tree = ttk.Treeview(tree_frame, columns=("flow", "head"), show="tree headings",
                                 height=18, selectmode="browse")
        self.tree.heading("#0", text="Curve / Point")
        self.tree.heading("flow", text="Q")
        self.tree.heading("head", text="H")
        self.tree.column("#0", width=150, stretch=True)
        self.tree.column("flow", width=70, anchor=tk.E, stretch=False)
        self.tree.column("head", width=70, anchor=tk.E, stretch=False)
        vsb = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        vsb.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree.bind("<<TreeviewSelect>>", self._on_tree_select)
        self.tree.bind("<Double-1>", self._on_tree_double)

        # ---- Point entry panel --------------------------------------- #
        entry = ttk.LabelFrame(sidebar, text="Point", padding=6)
        entry.pack(fill=tk.X)

        self.flow_caption = ttk.Label(entry, text="Flow Q (l/s):")
        self.flow_caption.grid(row=0, column=0, sticky=tk.W, pady=2)
        self.flow_var = tk.StringVar()
        ttk.Entry(entry, textvariable=self.flow_var, width=12).grid(row=0, column=1, pady=2)

        self.head_caption = ttk.Label(entry, text="Head H (bar):")
        self.head_caption.grid(row=1, column=0, sticky=tk.W, pady=2)
        self.head_var = tk.StringVar()
        head_entry = ttk.Entry(entry, textvariable=self.head_var, width=12)
        head_entry.grid(row=1, column=1, pady=2)
        head_entry.bind("<Return>", lambda e: self._add_or_update_point())

        btns = ttk.Frame(entry)
        btns.grid(row=2, column=0, columnspan=2, sticky=tk.EW, pady=(6, 0))
        ttk.Button(btns, text="Add point", command=self._add_point).pack(side=tk.LEFT, expand=True, fill=tk.X)
        ttk.Button(btns, text="Update", command=self._update_point).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=4)
        ttk.Button(btns, text="Remove", command=self._delete_selected).pack(side=tk.LEFT, expand=True, fill=tk.X)

        self.hint = ttk.Label(sidebar, text="Select a curve, type Q and H, then 'Add point'.",
                              foreground="#666", wraplength=240, justify=tk.LEFT)
        self.hint.pack(anchor=tk.W, pady=(6, 0))

        # ---- Right drawing pane -------------------------------------- #
        plot_frame = ttk.Frame(body, padding=2)
        body.add(plot_frame, weight=1)
        self.canvas = tk.Canvas(plot_frame, background="white", highlightthickness=1,
                                highlightbackground="#cccccc")
        self.canvas.pack(fill=tk.BOTH, expand=True)
        self.canvas.bind("<Configure>", lambda e: self._redraw())

    # ------------------------------------------------------------------ #
    # Convenience accessors
    # ------------------------------------------------------------------ #
    def _u(self):
        return UNITS[self.unit.get()]

    def _next_color(self):
        c = DEFAULT_COLORS[self._color_cycle % len(DEFAULT_COLORS)]
        self._color_cycle += 1
        return c

    def _selected_ids(self):
        """Return (curve_index, point_index|None) of selection, or (None, None)."""
        sel = self.tree.selection()
        if not sel:
            return None, None
        iid = sel[0]
        if "." in iid:
            ci, pi = iid.split(".")
            return int(ci), int(pi)
        return int(iid), None

    # ------------------------------------------------------------------ #
    # Tree / selection handling
    # ------------------------------------------------------------------ #
    def _refresh_tree(self):
        opened = {iid for iid in self.tree.get_children("") if self.tree.item(iid, "open")}
        selection = self.tree.selection()
        self.tree.delete(*self.tree.get_children(""))
        u = self._u()
        for ci, curve in enumerate(self.curves):
            ciid = str(ci)
            label = f"  {curve.name}"
            self.tree.insert("", tk.END, iid=ciid, text=label, tags=(f"c{ci}",))
            self.tree.tag_configure(f"c{ci}", foreground=curve.color)
            for pi, (q, h) in enumerate(curve.points):
                self.tree.insert(
                    ciid, tk.END, iid=f"{ci}.{pi}", text=f"  P{pi + 1}",
                    values=(f"{u['flow_to_display'](q):.3g}", f"{u['head_to_display'](h):.3g}"),
                )
            if ciid in opened or not opened:
                self.tree.item(ciid, open=True)
        # restore selection if still valid
        for iid in selection:
            if self.tree.exists(iid):
                self.tree.selection_set(iid)
                break

    def _on_tree_select(self, _event=None):
        ci, pi = self._selected_ids()
        if ci is None:
            return
        if pi is not None:
            q, h = self.curves[ci].points[pi]
            u = self._u()
            self.flow_var.set(f"{u['flow_to_display'](q):.4g}")
            self.head_var.set(f"{u['head_to_display'](h):.4g}")

    def _on_tree_double(self, _event=None):
        # Double-clicking a point loads it for editing (already handled on select).
        self._on_tree_select()

    # ------------------------------------------------------------------ #
    # Curve operations
    # ------------------------------------------------------------------ #
    def _add_curve(self):
        name = self._ask_string("New curve", "Curve name:", f"Curve {len(self.curves) + 1}")
        if name is None:
            return
        self.curves.append(Curve(name.strip() or f"Curve {len(self.curves) + 1}", self._next_color()))
        self._refresh_tree()
        self.tree.selection_set(str(len(self.curves) - 1))
        self._redraw()

    def _rename_curve(self):
        ci, _ = self._selected_ids()
        if ci is None:
            messagebox.showinfo("Rename", "Select a curve first.")
            return
        name = self._ask_string("Rename curve", "Curve name:", self.curves[ci].name)
        if name:
            self.curves[ci].name = name.strip()
            self._refresh_tree()
            self._redraw()

    def _recolor_curve(self):
        ci, _ = self._selected_ids()
        if ci is None:
            messagebox.showinfo("Colour", "Select a curve first.")
            return
        rgb, hexcol = colorchooser.askcolor(color=self.curves[ci].color, title="Curve colour")
        if hexcol:
            self.curves[ci].color = hexcol
            self._refresh_tree()
            self._redraw()

    def _delete_selected(self):
        ci, pi = self._selected_ids()
        if ci is None:
            return
        if pi is None:
            if messagebox.askyesno("Delete curve", f"Delete curve '{self.curves[ci].name}' and all its points?"):
                del self.curves[ci]
        else:
            del self.curves[ci].points[pi]
        self._refresh_tree()
        self._redraw()

    # ------------------------------------------------------------------ #
    # Point operations
    # ------------------------------------------------------------------ #
    def _read_point_entries(self):
        try:
            q_disp = float(self.flow_var.get())
            h_disp = float(self.head_var.get())
        except ValueError:
            messagebox.showerror("Invalid input", "Flow and Head must be numbers.")
            return None
        u = self._u()
        return [u["flow_to_base"](q_disp), u["head_to_base"](h_disp)]

    def _add_point(self):
        ci, _ = self._selected_ids()
        if ci is None:
            if not self.curves:
                messagebox.showinfo("Add point", "Create a curve first.")
                return
            ci = 0
        base = self._read_point_entries()
        if base is None:
            return
        self.curves[ci].points.append(base)
        self._refresh_tree()
        self.tree.selection_set(f"{ci}.{len(self.curves[ci].points) - 1}")
        self.flow_var.set("")
        self.head_var.set("")
        self._redraw()

    def _update_point(self):
        ci, pi = self._selected_ids()
        if ci is None or pi is None:
            messagebox.showinfo("Update", "Select an existing point to update.")
            return
        base = self._read_point_entries()
        if base is None:
            return
        self.curves[ci].points[pi] = base
        self._refresh_tree()
        self.tree.selection_set(f"{ci}.{pi}")
        self._redraw()

    def _add_or_update_point(self):
        _, pi = self._selected_ids()
        if pi is None:
            self._add_point()
        else:
            self._update_point()

    # ------------------------------------------------------------------ #
    # Unit toggle
    # ------------------------------------------------------------------ #
    def _on_unit_change(self):
        u = self._u()
        self.flow_caption.config(text=f"Flow Q ({u['flow_label']}):")
        self.head_caption.config(text=f"Head H ({u['head_label']}):")
        # Re-load any selected point into the entry boxes in the new unit.
        self.flow_var.set("")
        self.head_var.set("")
        self._refresh_tree()
        self._on_tree_select()
        self._redraw()

    # ------------------------------------------------------------------ #
    # Drawing
    # ------------------------------------------------------------------ #
    def _redraw(self):
        c = self.canvas
        c.delete("all")
        w = c.winfo_width()
        h = c.winfo_height()
        if w < 50 or h < 50:
            return

        u = self._u()
        margin_l, margin_r, margin_t, margin_b = 70, 130, 30, 55
        x0, y0 = margin_l, h - margin_b           # origin (bottom-left of plot)
        x1, y1 = w - margin_r, margin_t           # top-right of plot

        # Determine data ranges (in display units).
        all_q, all_h = [], []
        for curve in self.curves:
            for q, hd in curve.points:
                all_q.append(u["flow_to_display"](q))
                all_h.append(u["head_to_display"](hd))
        qmax = max(all_q) if all_q else 10.0
        hmax = max(all_h) if all_h else 10.0
        qmax = self._nice_ceiling(qmax * 1.1) if qmax > 0 else 10.0
        hmax = self._nice_ceiling(hmax * 1.1) if hmax > 0 else 10.0

        def sx(qd):
            return x0 + (qd / qmax) * (x1 - x0)

        def sy(hd):
            return y0 - (hd / hmax) * (y0 - y1)

        # --- Grid + ticks --- #
        n_ticks = 5
        for i in range(n_ticks + 1):
            qv = qmax * i / n_ticks
            px = sx(qv)
            c.create_line(px, y0, px, y1, fill="#eeeeee")
            c.create_line(px, y0, px, y0 + 5, fill="#333333")
            c.create_text(px, y0 + 8, text=f"{qv:g}", anchor=tk.N, fill="#333333",
                          font=("Segoe UI", 8))
            hv = hmax * i / n_ticks
            py = sy(hv)
            c.create_line(x0, py, x1, py, fill="#eeeeee")
            c.create_line(x0 - 5, py, x0, py, fill="#333333")
            c.create_text(x0 - 8, py, text=f"{hv:g}", anchor=tk.E, fill="#333333",
                          font=("Segoe UI", 8))

        # --- Axes --- #
        c.create_line(x0, y0, x1, y0, fill="#333333", width=1)
        c.create_line(x0, y0, x0, y1, fill="#333333", width=1)
        c.create_text((x0 + x1) / 2, h - 16, text=f"Flow rate  Q  ({u['flow_label']})",
                      fill="#000000", font=("Segoe UI", 9, "bold"))
        c.create_text(18, (y0 + y1) / 2, text=f"Head  H  ({u['head_label']})",
                      fill="#000000", font=("Segoe UI", 9, "bold"), angle=90)

        # --- Curves --- #
        for curve in self.curves:
            if not curve.points:
                continue
            pts_disp = [(u["flow_to_display"](q), u["head_to_display"](hd)) for q, hd in curve.points]
            pts_disp.sort(key=lambda p: p[0])  # H(Q): order by flow rate for a clean curve
            screen = [(sx(qd), sy(hd)) for qd, hd in pts_disp]

            if len(screen) >= 2:
                flat = [coord for pt in screen for coord in pt]
                c.create_line(*flat, fill=curve.color, width=2, smooth=False)

            for px, py in screen:
                r = 3
                c.create_oval(px - r, py - r, px + r, py + r, fill=curve.color,
                              outline="white")

            # Curve name label next to the rightmost point.
            lx, ly = screen[-1]
            c.create_text(lx + 8, ly, text=curve.name, anchor=tk.W, fill=curve.color,
                          font=("Segoe UI", 9, "bold"))

        if not any(curve.points for curve in self.curves):
            c.create_text((x0 + x1) / 2, (y0 + y1) / 2,
                          text="Add a curve and some points to start drawing",
                          fill="#999999", font=("Segoe UI", 11))

    @staticmethod
    def _nice_ceiling(value):
        """Round an axis maximum up to a visually pleasant number."""
        if value <= 0:
            return 1.0
        import math
        exp = math.floor(math.log10(value))
        base = 10 ** exp
        for m in (1, 2, 2.5, 5, 10):
            if value <= m * base:
                return m * base
        return 10 * base

    # ------------------------------------------------------------------ #
    # Project save / load
    # ------------------------------------------------------------------ #
    def _new_project(self):
        if self.curves and not messagebox.askyesno("New project", "Discard current curves?"):
            return
        self.curves = []
        self._color_cycle = 0
        self._refresh_tree()
        self._redraw()

    def _save_project(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".json", filetypes=[("Pump curve project", "*.json")],
            title="Save project",
        )
        if not path:
            return
        data = {"unit": self.unit.get(), "curves": [c.to_dict() for c in self.curves]}
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
        except OSError as exc:
            messagebox.showerror("Save failed", str(exc))

    def _load_project(self):
        path = filedialog.askopenfilename(
            filetypes=[("Pump curve project", "*.json")], title="Open project",
        )
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, json.JSONDecodeError) as exc:
            messagebox.showerror("Open failed", str(exc))
            return
        self.curves = [Curve.from_dict(d) for d in data.get("curves", [])]
        self._color_cycle = len(self.curves)
        if data.get("unit") in UNITS:
            self.unit.set(data["unit"])
        self._on_unit_change()
        self._refresh_tree()
        self._redraw()

    # ------------------------------------------------------------------ #
    # Small modal helpers
    # ------------------------------------------------------------------ #
    def _ask_string(self, title, prompt, initial=""):
        dlg = tk.Toplevel(self)
        dlg.title(title)
        dlg.transient(self)
        dlg.resizable(False, False)
        dlg.grab_set()
        ttk.Label(dlg, text=prompt).grid(row=0, column=0, columnspan=2, padx=12, pady=(12, 4), sticky=tk.W)
        var = tk.StringVar(value=initial)
        ent = ttk.Entry(dlg, textvariable=var, width=30)
        ent.grid(row=1, column=0, columnspan=2, padx=12, pady=4)
        ent.focus_set()
        ent.select_range(0, tk.END)
        result = {"value": None}

        def ok():
            result["value"] = var.get()
            dlg.destroy()

        def cancel():
            dlg.destroy()

        ttk.Button(dlg, text="OK", command=ok).grid(row=2, column=0, padx=12, pady=10, sticky=tk.E)
        ttk.Button(dlg, text="Cancel", command=cancel).grid(row=2, column=1, padx=12, pady=10, sticky=tk.W)
        ent.bind("<Return>", lambda e: ok())
        ent.bind("<Escape>", lambda e: cancel())
        self.wait_window(dlg)
        return result["value"]

    # ------------------------------------------------------------------ #
    # Example data
    # ------------------------------------------------------------------ #
    def _seed_example(self):
        c = Curve("Pump A", DEFAULT_COLORS[0])
        # Stored in base units (l/s, metres of head): a typical falling pump curve.
        c.points = [[0.0, 50.0], [5.0, 46.0], [10.0, 38.0], [15.0, 26.0], [20.0, 10.0]]
        self.curves.append(c)
        self._color_cycle = 1


if __name__ == "__main__":
    app = PumpCurveApp()
    app.mainloop()
