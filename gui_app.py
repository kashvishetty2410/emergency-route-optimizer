"""
Emergency Response Vehicle Routing System
============================================
A* Algorithm — Tactical Dispatch Interface

A command-center style GUI for emergency vehicle route optimization.
"""

import customtkinter as ctk
from tkinter import Canvas
import time
from route_solver import CityGrid, CellType, TrafficLevel, TRAFFIC_COST

# ─── Theme ───────────────────────────────────────────────────────────────────

BG_DARK = "#0a0e17"
BG_PANEL = "#111827"
BG_CARD = "#1e293b"
BG_CARD_HOVER = "#263348"
BORDER = "#334155"
BORDER_LIGHT = "#475569"

TEXT_PRIMARY = "#f1f5f9"
TEXT_SECONDARY = "#cbd5e1"
TEXT_MUTED = "#64748b"

ACCENT_CYAN = "#22d3ee"
ACCENT_BLUE = "#3b82f6"
ACCENT_RED = "#ef4444"
ACCENT_AMBER = "#f59e0b"
ACCENT_GREEN = "#22c55e"
ACCENT_PURPLE = "#a78bfa"
ACCENT_EMERALD = "#10b981"

# Map cell colors
C_ROAD_CLEAR = "#1a2332"
C_ROAD_MODERATE = "#2d2410"
C_ROAD_HEAVY = "#2d1215"
C_ROAD_CLOSED = "#0f0f0f"
C_BUILDING = "#0c1220"
C_BUILDING_STROKE = "#1e293b"
C_HOSPITAL = "#0c4a6e"
C_FIRE = "#7f1d1d"
C_POLICE = "#4c1d95"
C_ROUTE = "#22d3ee"
C_ROUTE_GLOW = "#0e7490"
C_EXPLORED = "#0f2942"
C_START_MARKER = "#3b82f6"
C_EMERGENCY_MARKER = "#ef4444"
C_GRID_LINE = "#151d2c"

VEHICLE_COLORS = {
    "Ambulance": ("#0ea5e9", "#0284c7", "🚑"),
    "Fire Truck": ("#ef4444", "#dc2626", "🚒"),
    "Police": ("#a78bfa", "#7c3aed", "🚔"),
}

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


class EmergencyRoutingApp(ctk.CTk):
    """Main application — Emergency Dispatch Command Center."""

    def __init__(self):
        super().__init__()

        self.title("Emergency Response — Route Command Center")
        self.geometry("1440x860")
        self.configure(fg_color=BG_DARK)
        self.minsize(1200, 700)

        self.grid = CityGrid(25, 40)
        self.cell_size = 22  # recalculated dynamically
        self.click_mode = "emergency"
        self.vehicle_type = "Ambulance"
        self.solution_path: list = []
        self.explored_cells: list = []
        self.animating = False
        self.traversal_step = 0
        self.traversal_playing = False
        self.animation_speed = 15  # ms per explored cell
        self.show_explored = True

        self._build_ui()
        self._generate_city()

    # ─── UI Construction ─────────────────────────────────────────────────

    def _build_ui(self):
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(1, weight=1)

        self._build_header()
        self._build_sidebar()
        self._build_map_area()
        self._build_status_bar()

    def _build_header(self):
        header = ctk.CTkFrame(self, height=52, fg_color=BG_PANEL,
                              corner_radius=0, border_width=0)
        header.grid(row=0, column=0, columnspan=2, sticky="ew")
        header.grid_propagate(False)
        header.grid_columnconfigure(1, weight=1)

        # Left — title
        title_frame = ctk.CTkFrame(header, fg_color="transparent")
        title_frame.grid(row=0, column=0, sticky="w", padx=20, pady=8)

        ctk.CTkLabel(title_frame, text="EMERGENCY RESPONSE",
                     font=ctk.CTkFont(family="Helvetica Neue", size=16, weight="bold"),
                     text_color=ACCENT_CYAN).pack(side="left")

        ctk.CTkLabel(title_frame, text="  ROUTE COMMAND CENTER",
                     font=ctk.CTkFont(family="Helvetica Neue", size=16, weight="bold"),
                     text_color=TEXT_MUTED).pack(side="left")

        # Right — status indicators
        status_frame = ctk.CTkFrame(header, fg_color="transparent")
        status_frame.grid(row=0, column=1, sticky="e", padx=20, pady=8)

        self.system_status = ctk.CTkLabel(
            status_frame, text="● SYSTEM READY",
            font=ctk.CTkFont(family="Courier", size=11, weight="bold"),
            text_color=ACCENT_GREEN)
        self.system_status.pack(side="right", padx=(15, 0))

        self.algo_label = ctk.CTkLabel(
            status_frame, text="A* PATHFINDER",
            font=ctk.CTkFont(family="Courier", size=11),
            text_color=TEXT_MUTED)
        self.algo_label.pack(side="right")

    def _build_sidebar(self):
        sidebar = ctk.CTkFrame(self, width=340, fg_color=BG_PANEL,
                               corner_radius=0, border_width=0)
        sidebar.grid(row=1, column=0, rowspan=2, sticky="ns")
        sidebar.grid_propagate(False)

        scroll = ctk.CTkScrollableFrame(sidebar, fg_color="transparent",
                                        scrollbar_button_color=BORDER,
                                        scrollbar_button_hover_color=BORDER_LIGHT)
        scroll.pack(fill="both", expand=True, padx=0, pady=0)
        PX = 10  # outer padding for all cards/buttons

        # ── Vehicle Selection ──
        self._section_label(scroll, "DISPATCH UNIT")
        vehicle_card = ctk.CTkFrame(scroll, fg_color=BG_CARD, corner_radius=8,
                                    border_width=1, border_color=BORDER)
        vehicle_card.pack(fill="x", padx=PX, pady=(0, 2))

        self.vehicle_var = ctk.StringVar(value="Ambulance")
        for vtype, (color, _, emoji) in VEHICLE_COLORS.items():
            ctk.CTkRadioButton(
                vehicle_card, text=f" {emoji}  {vtype}", variable=self.vehicle_var,
                value=vtype, font=ctk.CTkFont(size=13),
                text_color=TEXT_SECONDARY, fg_color=color, hover_color=color,
                border_color=BORDER, command=self._on_vehicle_change,
            ).pack(anchor="w", padx=12, pady=2)
        ctk.CTkLabel(vehicle_card, text="", height=1).pack()

        self._divider(scroll)

        # ── Click Mode ──
        self._section_label(scroll, "CLICK MODE")
        mode_card = ctk.CTkFrame(scroll, fg_color=BG_CARD, corner_radius=8,
                                 border_width=1, border_color=BORDER)
        mode_card.pack(fill="x", padx=PX, pady=(0, 2))

        self.mode_var = ctk.StringVar(value="emergency")
        modes = [
            ("emergency", "Set Emergency", ACCENT_RED),
            ("start", "Set Dispatch Point", ACCENT_BLUE),
            ("building", "Toggle Building", TEXT_MUTED),
            ("traffic", "Cycle Traffic", ACCENT_AMBER),
            ("closure", "Road Closure", ACCENT_RED),
        ]
        for val, label, color in modes:
            ctk.CTkRadioButton(
                mode_card, text=f" {label}", variable=self.mode_var, value=val,
                font=ctk.CTkFont(size=12), text_color=TEXT_SECONDARY,
                fg_color=color, hover_color=color, border_color=BORDER,
            ).pack(anchor="w", padx=12, pady=2)
        ctk.CTkLabel(mode_card, text="", height=1).pack()

        self._divider(scroll)

        # ── Actions ──
        self._section_label(scroll, "ACTIONS")

        self.find_btn = ctk.CTkButton(
            scroll, text="FIND OPTIMAL ROUTE", height=38,
            font=ctk.CTkFont(size=13, weight="bold"),
            fg_color=ACCENT_CYAN, hover_color="#06b6d4",
            text_color=BG_DARK, corner_radius=8,
            command=self._find_route,
        )
        self.find_btn.pack(fill="x", padx=PX, pady=(0, 4))

        action_row = ctk.CTkFrame(scroll, fg_color="transparent")
        action_row.pack(fill="x", padx=PX, pady=(0, 2))
        action_row.grid_columnconfigure((0, 1, 2), weight=1)

        ctk.CTkButton(
            action_row, text="New City", height=30,
            font=ctk.CTkFont(size=11),
            fg_color=BG_CARD, hover_color=BG_CARD_HOVER,
            text_color=TEXT_SECONDARY, border_width=1, border_color=BORDER,
            corner_radius=6, command=self._generate_city,
        ).grid(row=0, column=0, sticky="ew", padx=(0, 2))

        ctk.CTkButton(
            action_row, text="Clear", height=30,
            font=ctk.CTkFont(size=11),
            fg_color=BG_CARD, hover_color=BG_CARD_HOVER,
            text_color=TEXT_SECONDARY, border_width=1, border_color=BORDER,
            corner_radius=6, command=self._clear_routes,
        ).grid(row=0, column=1, sticky="ew", padx=2)

        ctk.CTkButton(
            action_row, text="Reset", height=30,
            font=ctk.CTkFont(size=11),
            fg_color=BG_CARD, hover_color=BG_CARD_HOVER,
            text_color=TEXT_MUTED, border_width=1, border_color=BORDER,
            corner_radius=6, command=self._clear_all,
        ).grid(row=0, column=2, sticky="ew", padx=(2, 0))

        self._divider(scroll)

        # ── Route Traversal ──
        self._section_label(scroll, "ROUTE TRAVERSAL")

        traversal_card = ctk.CTkFrame(scroll, fg_color=BG_CARD, corner_radius=8,
                                      border_width=1, border_color=BORDER)
        traversal_card.pack(fill="x", padx=PX, pady=(0, 2))

        self.traversal_label = ctk.CTkLabel(
            traversal_card, text="Find a route first",
            font=ctk.CTkFont(family="Courier", size=12),
            text_color=TEXT_MUTED)
        self.traversal_label.pack(padx=8, pady=(6, 4))

        nav_row = ctk.CTkFrame(traversal_card, fg_color="transparent")
        nav_row.pack(fill="x", padx=8, pady=(0, 2))
        nav_row.grid_columnconfigure((0, 1, 2, 3, 4), weight=1)

        self.trav_first_btn = ctk.CTkButton(
            nav_row, text="⏮", height=30,
            font=ctk.CTkFont(size=13),
            fg_color=BORDER, hover_color=BORDER_LIGHT,
            text_color=TEXT_SECONDARY, corner_radius=6,
            command=self._trav_first, state="disabled",
        )
        self.trav_first_btn.grid(row=0, column=0, sticky="ew", padx=1)

        self.trav_prev_btn = ctk.CTkButton(
            nav_row, text="◀", height=30,
            font=ctk.CTkFont(size=13),
            fg_color=BORDER, hover_color=BORDER_LIGHT,
            text_color=TEXT_SECONDARY, corner_radius=6,
            command=self._trav_prev, state="disabled",
        )
        self.trav_prev_btn.grid(row=0, column=1, sticky="ew", padx=1)

        self.trav_play_btn = ctk.CTkButton(
            nav_row, text="Play", height=30,
            font=ctk.CTkFont(size=12, weight="bold"),
            fg_color=ACCENT_GREEN, hover_color="#16a34a",
            text_color=BG_DARK, corner_radius=6,
            command=self._trav_play, state="disabled",
        )
        self.trav_play_btn.grid(row=0, column=2, sticky="ew", padx=1)

        self.trav_next_btn = ctk.CTkButton(
            nav_row, text="▶", height=30,
            font=ctk.CTkFont(size=13),
            fg_color=BORDER, hover_color=BORDER_LIGHT,
            text_color=TEXT_SECONDARY, corner_radius=6,
            command=self._trav_next, state="disabled",
        )
        self.trav_next_btn.grid(row=0, column=3, sticky="ew", padx=1)

        self.trav_last_btn = ctk.CTkButton(
            nav_row, text="⏭", height=30,
            font=ctk.CTkFont(size=13),
            fg_color=BORDER, hover_color=BORDER_LIGHT,
            text_color=TEXT_SECONDARY, corner_radius=6,
            command=self._trav_last, state="disabled",
        )
        self.trav_last_btn.grid(row=0, column=4, sticky="ew", padx=1)

        self.trav_pos_label = ctk.CTkLabel(
            traversal_card, text="",
            font=ctk.CTkFont(family="Courier", size=10),
            text_color=TEXT_MUTED)
        self.trav_pos_label.pack(padx=8, pady=(1, 5))

        self._divider(scroll)

        # ── Options ──
        self._section_label(scroll, "OPTIONS")
        options_card = ctk.CTkFrame(scroll, fg_color=BG_CARD, corner_radius=8,
                                    border_width=1, border_color=BORDER)
        options_card.pack(fill="x", padx=PX, pady=(0, 2))

        self.explore_var = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(
            options_card, text="Show exploration", variable=self.explore_var,
            font=ctk.CTkFont(size=12), text_color=TEXT_SECONDARY,
            fg_color=ACCENT_BLUE, hover_color=ACCENT_BLUE,
            border_color=BORDER, corner_radius=4,
        ).pack(anchor="w", padx=12, pady=(5, 1))

        self.animate_var = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(
            options_card, text="Animate search", variable=self.animate_var,
            font=ctk.CTkFont(size=12), text_color=TEXT_SECONDARY,
            fg_color=ACCENT_BLUE, hover_color=ACCENT_BLUE,
            border_color=BORDER, corner_radius=4,
        ).pack(anchor="w", padx=12, pady=1)

        ctk.CTkLabel(options_card, text="Speed",
                     font=ctk.CTkFont(size=11), text_color=TEXT_MUTED).pack(
            anchor="w", padx=12, pady=(3, 0))
        self.speed_slider = ctk.CTkSlider(
            options_card, from_=1, to=50, number_of_steps=49,
            fg_color=BORDER, progress_color=ACCENT_CYAN,
            button_color=ACCENT_CYAN, button_hover_color="#06b6d4",
            command=self._on_speed_change,
        )
        self.speed_slider.set(15)
        self.speed_slider.pack(fill="x", padx=12, pady=(1, 6))

        self._divider(scroll)

        # ── Route Stats ──
        self._section_label(scroll, "ROUTE INTELLIGENCE")

        self.stats_frame = ctk.CTkFrame(scroll, fg_color=BG_CARD,
                                        corner_radius=8, border_width=1,
                                        border_color=BORDER)
        self.stats_frame.pack(fill="x", padx=PX, pady=(0, 2))

        self.stat_labels: dict[str, ctk.CTkLabel] = {}
        stats = [
            ("status", "STATUS", "AWAITING", ACCENT_AMBER),
            ("distance", "PATH LENGTH", "—", TEXT_SECONDARY),
            ("cost", "TRAVEL COST", "—", TEXT_SECONDARY),
            ("explored", "EXPLORED", "—", TEXT_SECONDARY),
            ("eta", "EST. ARRIVAL", "—", TEXT_SECONDARY),
        ]
        for key, title, default, color in stats:
            row = ctk.CTkFrame(self.stats_frame, fg_color="transparent")
            row.pack(fill="x", padx=10, pady=(3, 0) if key == "status" else (0, 0))
            ctk.CTkLabel(row, text=title,
                         font=ctk.CTkFont(family="Courier", size=9),
                         text_color=TEXT_MUTED).pack(anchor="w")
            lbl = ctk.CTkLabel(row, text=default,
                               font=ctk.CTkFont(family="Courier", size=12, weight="bold"),
                               text_color=color)
            lbl.pack(anchor="w")
            self.stat_labels[key] = lbl
        ctk.CTkLabel(self.stats_frame, text="", height=2).pack()

        self._divider(scroll)

        # ── Legend (compact 2-column) ──
        self._section_label(scroll, "LEGEND")
        legend_card = ctk.CTkFrame(scroll, fg_color=BG_CARD, corner_radius=8,
                                   border_width=1, border_color=BORDER)
        legend_card.pack(fill="x", padx=PX, pady=(0, 2))
        legend_card.grid_columnconfigure((0, 1), weight=1)

        legend_items = [
            ("■", C_ROAD_CLEAR, "Clear"),
            ("■", "#4d3c10", "Moderate"),
            ("■", "#6b2020", "Heavy"),
            ("■", C_ROAD_CLOSED, "Closed"),
            ("■", C_BUILDING, "Building"),
            ("■", C_HOSPITAL, "Hospital"),
            ("■", C_FIRE, "Fire Stn"),
            ("■", C_POLICE, "Police Stn"),
            ("■", C_ROUTE, "Route"),
            ("■", C_EXPLORED, "Explored"),
        ]
        for i, (sym, color, desc) in enumerate(legend_items):
            cell = ctk.CTkFrame(legend_card, fg_color="transparent")
            cell.grid(row=i // 2, column=i % 2, sticky="w", padx=(8, 2), pady=0)
            ctk.CTkLabel(cell, text=sym, font=ctk.CTkFont(size=12),
                         text_color=color, width=14).pack(side="left")
            ctk.CTkLabel(cell, text=desc, font=ctk.CTkFont(size=10),
                         text_color=TEXT_MUTED).pack(side="left", padx=2)
        ctk.CTkLabel(legend_card, text="", height=2).grid(
            row=len(legend_items) // 2 + 1, column=0)

        ctk.CTkLabel(scroll, text="", height=6).pack()

    def _build_map_area(self):
        map_frame = ctk.CTkFrame(self, fg_color=BG_DARK, corner_radius=0)
        map_frame.grid(row=1, column=1, sticky="nsew", padx=(1, 0))
        map_frame.grid_rowconfigure(0, weight=1)
        map_frame.grid_columnconfigure(0, weight=1)

        self.canvas = Canvas(map_frame, bg=BG_DARK, highlightthickness=0,
                             cursor="crosshair")
        self.canvas.grid(row=0, column=0, sticky="nsew", padx=6, pady=6)
        self.canvas.bind("<Button-1>", self._on_canvas_click)
        self.canvas.bind("<Configure>", lambda e: self._render_map())

    def _build_status_bar(self):
        bar = ctk.CTkFrame(self, height=28, fg_color="#0d1321",
                           corner_radius=0, border_width=0)
        bar.grid(row=2, column=1, sticky="ew")
        bar.grid_propagate(False)

        self.status_text = ctk.CTkLabel(
            bar, text="  Click the map to set emergency location, then press FIND OPTIMAL ROUTE",
            font=ctk.CTkFont(family="Courier", size=10),
            text_color=TEXT_MUTED, anchor="w")
        self.status_text.pack(side="left", padx=10, fill="x")

        self.coord_label = ctk.CTkLabel(
            bar, text="",
            font=ctk.CTkFont(family="Courier", size=10),
            text_color=TEXT_MUTED)
        self.coord_label.pack(side="right", padx=10)

        self.canvas.bind("<Motion>", self._on_mouse_move)

    # ─── Helpers ─────────────────────────────────────────────────────────

    def _section_label(self, parent, text):
        ctk.CTkLabel(parent, text=text,
                     font=ctk.CTkFont(family="Courier", size=10, weight="bold"),
                     text_color=TEXT_MUTED).pack(anchor="w", padx=12, pady=(6, 3))

    def _divider(self, parent):
        ctk.CTkFrame(parent, height=1, fg_color=BORDER,
                     corner_radius=0).pack(fill="x", padx=10, pady=4)

    # ─── Map Rendering ───────────────────────────────────────────────────

    def _calc_cell_size(self) -> int:
        """Calculate cell size to fill the canvas."""
        cw = self.canvas.winfo_width() or 800
        ch = self.canvas.winfo_height() or 600
        pad = 10
        cs_w = (cw - pad * 2) // self.grid.cols
        cs_h = (ch - pad * 2) // self.grid.rows
        return max(8, min(cs_w, cs_h))

    def _get_map_offset(self) -> tuple[int, int]:
        self.cell_size = self._calc_cell_size()
        cw = self.canvas.winfo_width()
        ch = self.canvas.winfo_height()
        total_w = self.grid.cols * self.cell_size
        total_h = self.grid.rows * self.cell_size
        ox = max(0, (cw - total_w) // 2)
        oy = max(0, (ch - total_h) // 2)
        return ox, oy

    def _render_map(self):
        self.canvas.delete("all")
        ox, oy = self._get_map_offset()
        cs = self.cell_size
        g = self.grid

        explored_set = set(self.explored_cells) if self.show_explored else set()
        path_set = set()
        if self.solution_path:
            path_set = {s.pos for s in self.solution_path}

        for r in range(g.rows):
            for c in range(g.cols):
                x1 = ox + c * cs
                y1 = oy + r * cs
                x2 = x1 + cs
                y2 = y1 + cs

                cell = g.cells[r][c]
                traffic = g.traffic[r][c]

                # Determine fill color
                if cell == CellType.BUILDING:
                    fill = C_BUILDING
                    outline = C_BUILDING_STROKE
                elif cell == CellType.HOSPITAL:
                    fill = C_HOSPITAL
                    outline = "#0369a1"
                elif cell == CellType.FIRE_STATION:
                    fill = C_FIRE
                    outline = "#b91c1c"
                elif cell == CellType.POLICE_STATION:
                    fill = C_POLICE
                    outline = "#6d28d9"
                elif traffic == TrafficLevel.CLOSED:
                    fill = C_ROAD_CLOSED
                    outline = "#1c1c1c"
                elif traffic == TrafficLevel.HEAVY:
                    fill = C_ROAD_HEAVY
                    outline = "#3b1518"
                elif traffic == TrafficLevel.MODERATE:
                    fill = C_ROAD_MODERATE
                    outline = "#3d3213"
                else:
                    fill = C_ROAD_CLEAR
                    outline = C_GRID_LINE

                # Overlay explored
                if (r, c) in explored_set and (r, c) not in path_set:
                    fill = C_EXPLORED
                    outline = "#162d4a"

                # Overlay route
                if (r, c) in path_set:
                    fill = C_ROUTE_GLOW
                    outline = C_ROUTE

                self.canvas.create_rectangle(x1, y1, x2, y2, fill=fill,
                                             outline=outline, width=1)

                # Cell labels
                if cell == CellType.HOSPITAL:
                    self.canvas.create_text(x1 + cs // 2, y1 + cs // 2, text="H",
                                            fill="white", font=("Courier", 10, "bold"))
                elif cell == CellType.FIRE_STATION:
                    self.canvas.create_text(x1 + cs // 2, y1 + cs // 2, text="F",
                                            fill="white", font=("Courier", 10, "bold"))
                elif cell == CellType.POLICE_STATION:
                    self.canvas.create_text(x1 + cs // 2, y1 + cs // 2, text="P",
                                            fill="white", font=("Courier", 10, "bold"))
                elif traffic == TrafficLevel.CLOSED and cell != CellType.BUILDING:
                    self.canvas.create_text(x1 + cs // 2, y1 + cs // 2, text="✕",
                                            fill="#333", font=("Courier", 9))

        # Draw route path line
        if self.solution_path and len(self.solution_path) > 1:
            points = []
            for state in self.solution_path:
                r, c = state.pos
                cx = ox + c * cs + cs // 2
                cy = oy + r * cs + cs // 2
                points.extend([cx, cy])
            if len(points) >= 4:
                # Glow line
                self.canvas.create_line(points, fill=C_ROUTE_GLOW, width=5,
                                        smooth=True, capstyle="round")
                # Main line
                self.canvas.create_line(points, fill=C_ROUTE, width=2,
                                        smooth=True, capstyle="round")

        # Start marker
        if g.start:
            r, c = g.start
            cx = ox + c * cs + cs // 2
            cy = oy + r * cs + cs // 2
            rad = cs // 2 + 3
            self.canvas.create_oval(cx - rad, cy - rad, cx + rad, cy + rad,
                                    outline=C_START_MARKER, width=2, fill="")
            self.canvas.create_oval(cx - rad + 3, cy - rad + 3,
                                    cx + rad - 3, cy + rad - 3,
                                    outline=C_START_MARKER, width=1, fill=C_START_MARKER)
            _, _, emoji = VEHICLE_COLORS[self.vehicle_type]
            self.canvas.create_text(cx, cy - cs - 4, text=emoji,
                                    font=("Helvetica", 14))

        # Emergency marker
        if g.emergency:
            r, c = g.emergency
            cx = ox + c * cs + cs // 2
            cy = oy + r * cs + cs // 2
            rad = cs // 2 + 3
            self.canvas.create_oval(cx - rad, cy - rad, cx + rad, cy + rad,
                                    outline=C_EMERGENCY_MARKER, width=2, fill="")
            self.canvas.create_oval(cx - 4, cy - 4, cx + 4, cy + 4,
                                    fill=C_EMERGENCY_MARKER, outline="")
            self.canvas.create_text(cx, cy - cs - 4, text="🚨",
                                    font=("Helvetica", 14))

    # ─── Interactions ────────────────────────────────────────────────────

    def _pos_from_canvas(self, event) -> tuple[int, int] | None:
        ox, oy = self._get_map_offset()
        c = (event.x - ox) // self.cell_size
        r = (event.y - oy) // self.cell_size
        if 0 <= r < self.grid.rows and 0 <= c < self.grid.cols:
            return r, c
        return None

    def _on_canvas_click(self, event):
        if self.animating:
            return
        pos = self._pos_from_canvas(event)
        if not pos:
            return
        r, c = pos
        mode = self.mode_var.get()

        if mode == "emergency":
            if self.grid.cells[r][c] != CellType.BUILDING:
                self.grid.emergency = (r, c)
                self.grid.traffic[r][c] = TrafficLevel.CLEAR
                self._clear_routes()
                self._set_status(f"Emergency set at ({r}, {c})", ACCENT_RED)

        elif mode == "start":
            if self.grid.cells[r][c] != CellType.BUILDING:
                self.grid.start = (r, c)
                self.grid.traffic[r][c] = TrafficLevel.CLEAR
                self._clear_routes()
                self._set_status(f"Dispatch point set at ({r}, {c})", ACCENT_BLUE)

        elif mode == "building":
            if (r, c) != self.grid.start and (r, c) != self.grid.emergency:
                if self.grid.cells[r][c] == CellType.BUILDING:
                    self.grid.cells[r][c] = CellType.ROAD
                else:
                    self.grid.cells[r][c] = CellType.BUILDING
                    self.grid.traffic[r][c] = TrafficLevel.CLEAR
                self._clear_routes()

        elif mode == "traffic":
            if self.grid.cells[r][c] == CellType.ROAD:
                current = self.grid.traffic[r][c]
                cycle = [TrafficLevel.CLEAR, TrafficLevel.MODERATE, TrafficLevel.HEAVY]
                idx = (cycle.index(current) + 1) % 3 if current in cycle else 0
                self.grid.traffic[r][c] = cycle[idx]
                names = {0: "Clear", 1: "Moderate", 2: "Heavy"}
                self._set_status(f"Traffic at ({r},{c}): {names[cycle[idx]]}", ACCENT_AMBER)
                self._clear_routes()

        elif mode == "closure":
            if self.grid.cells[r][c] == CellType.ROAD:
                if self.grid.traffic[r][c] == TrafficLevel.CLOSED:
                    self.grid.traffic[r][c] = TrafficLevel.CLEAR
                    self._set_status(f"Road reopened at ({r}, {c})", ACCENT_GREEN)
                else:
                    self.grid.traffic[r][c] = TrafficLevel.CLOSED
                    self._set_status(f"Road closed at ({r}, {c})", ACCENT_RED)
                self._clear_routes()

        self._render_map()

    def _on_mouse_move(self, event):
        pos = self._pos_from_canvas(event)
        if pos:
            r, c = pos
            cell = self.grid.cells[r][c]
            traffic = self.grid.traffic[r][c]
            cell_names = {0: "Road", 1: "Building", 2: "Hospital",
                          3: "Fire Stn", 4: "Police Stn"}
            traffic_names = {0: "Clear", 1: "Moderate", 2: "Heavy", 3: "Closed"}
            cost = TRAFFIC_COST.get(traffic, "∞")
            cost_str = f"{cost}" if cost != float('inf') else "∞"
            self.coord_label.configure(
                text=f"({r},{c})  {cell_names.get(cell, '?')}  "
                     f"Traffic: {traffic_names.get(traffic, '?')}  Cost: {cost_str}")

    def _on_vehicle_change(self):
        self.vehicle_type = self.vehicle_var.get()
        # Auto-find nearest station of matching type
        station_map = {
            "Ambulance": CellType.HOSPITAL,
            "Fire Truck": CellType.FIRE_STATION,
            "Police": CellType.POLICE_STATION,
        }
        target = station_map.get(self.vehicle_type)
        if target and self.grid.emergency:
            best_pos = None
            best_dist = float('inf')
            for r in range(self.grid.rows):
                for c in range(self.grid.cols):
                    if self.grid.cells[r][c] == target:
                        d = abs(r - self.grid.emergency[0]) + abs(c - self.grid.emergency[1])
                        if d < best_dist:
                            best_dist = d
                            best_pos = (r, c)
            if best_pos:
                self.grid.start = best_pos
                self._set_status(f"{self.vehicle_type} dispatching from nearest station", ACCENT_CYAN)
        self._clear_routes()
        self._render_map()

    def _on_speed_change(self, val):
        self.animation_speed = max(1, int(51 - val))

    # ─── Route Traversal ────────────────────────────────────────────────

    def _set_trav_state(self, state):
        for btn in (self.trav_first_btn, self.trav_prev_btn,
                    self.trav_play_btn, self.trav_next_btn, self.trav_last_btn):
            btn.configure(state=state)

    def _trav_show(self, idx):
        if not self.solution_path:
            return
        idx = max(0, min(idx, len(self.solution_path) - 1))
        self.traversal_step = idx
        total = len(self.solution_path) - 1
        state = self.solution_path[idx]
        r, c = state.pos

        self.traversal_label.configure(
            text=f"Step {idx} / {total}",
            text_color=ACCENT_GREEN if idx == total else ACCENT_CYAN)
        self.trav_pos_label.configure(
            text=f"pos=({r},{c})  g={round(state.g_cost,1)}  "
                 f"h={round(state.h_cost,1)}  f={round(state.f_cost,1)}")

        # Render map with path up to current step
        self._render_map_traversal(idx)

    def _render_map_traversal(self, up_to):
        """Render map showing route progress up to step `up_to`."""
        self.canvas.delete("all")
        ox, oy = self._get_map_offset()
        cs = self.cell_size
        g = self.grid

        explored_set = set(self.explored_cells) if self.show_explored else set()
        path_partial = {self.solution_path[i].pos for i in range(up_to + 1)}
        path_full = {s.pos for s in self.solution_path}

        for r in range(g.rows):
            for c in range(g.cols):
                x1 = ox + c * cs
                y1 = oy + r * cs
                x2 = x1 + cs
                y2 = y1 + cs

                cell = g.cells[r][c]
                traffic = g.traffic[r][c]

                if cell == CellType.BUILDING:
                    fill, outline = C_BUILDING, C_BUILDING_STROKE
                elif cell == CellType.HOSPITAL:
                    fill, outline = C_HOSPITAL, "#0369a1"
                elif cell == CellType.FIRE_STATION:
                    fill, outline = C_FIRE, "#b91c1c"
                elif cell == CellType.POLICE_STATION:
                    fill, outline = C_POLICE, "#6d28d9"
                elif traffic == TrafficLevel.CLOSED:
                    fill, outline = C_ROAD_CLOSED, "#1c1c1c"
                elif traffic == TrafficLevel.HEAVY:
                    fill, outline = C_ROAD_HEAVY, "#3b1518"
                elif traffic == TrafficLevel.MODERATE:
                    fill, outline = C_ROAD_MODERATE, "#3d3213"
                else:
                    fill, outline = C_ROAD_CLEAR, C_GRID_LINE

                if (r, c) in explored_set and (r, c) not in path_full:
                    fill, outline = C_EXPLORED, "#162d4a"

                # Highlight traversed portion
                if (r, c) in path_partial:
                    fill, outline = C_ROUTE_GLOW, C_ROUTE
                elif (r, c) in path_full:
                    fill, outline = "#0c2d3d", "#164050"  # dimmed upcoming path

                self.canvas.create_rectangle(x1, y1, x2, y2, fill=fill,
                                             outline=outline, width=1)

                if cell == CellType.HOSPITAL:
                    self.canvas.create_text(x1+cs//2, y1+cs//2, text="H",
                                            fill="white", font=("Courier", 10, "bold"))
                elif cell == CellType.FIRE_STATION:
                    self.canvas.create_text(x1+cs//2, y1+cs//2, text="F",
                                            fill="white", font=("Courier", 10, "bold"))
                elif cell == CellType.POLICE_STATION:
                    self.canvas.create_text(x1+cs//2, y1+cs//2, text="P",
                                            fill="white", font=("Courier", 10, "bold"))
                elif traffic == TrafficLevel.CLOSED and cell != CellType.BUILDING:
                    self.canvas.create_text(x1+cs//2, y1+cs//2, text="✕",
                                            fill="#333", font=("Courier", 9))

        # Route line up to current step
        if up_to > 0:
            points = []
            for i in range(up_to + 1):
                sr, sc = self.solution_path[i].pos
                points.extend([ox + sc * cs + cs//2, oy + sr * cs + cs//2])
            if len(points) >= 4:
                self.canvas.create_line(points, fill=C_ROUTE_GLOW, width=5,
                                        smooth=True, capstyle="round")
                self.canvas.create_line(points, fill=C_ROUTE, width=2,
                                        smooth=True, capstyle="round")

        # Current position marker (vehicle)
        cur_r, cur_c = self.solution_path[up_to].pos
        cx = ox + cur_c * cs + cs // 2
        cy = oy + cur_r * cs + cs // 2
        rad = cs // 2 + 4
        _, _, emoji = VEHICLE_COLORS[self.vehicle_type]
        self.canvas.create_oval(cx-rad, cy-rad, cx+rad, cy+rad,
                                outline=ACCENT_CYAN, width=2, fill="")
        self.canvas.create_text(cx, cy - cs - 4, text=emoji,
                                font=("Helvetica", 14))

        # Start marker
        if g.start and up_to > 0:
            sr, sc = g.start
            sx = ox + sc * cs + cs // 2
            sy = oy + sr * cs + cs // 2
            self.canvas.create_oval(sx-6, sy-6, sx+6, sy+6,
                                    fill=C_START_MARKER, outline="white", width=1)

        # Emergency marker
        if g.emergency:
            er, ec = g.emergency
            ex = ox + ec * cs + cs // 2
            ey = oy + er * cs + cs // 2
            self.canvas.create_oval(ex-6, ey-6, ex+6, ey+6,
                                    fill=C_EMERGENCY_MARKER, outline="white", width=1)
            self.canvas.create_text(ex, ey - cs - 4, text="🚨",
                                    font=("Helvetica", 14))

    def _trav_first(self):
        self._trav_show(0)

    def _trav_prev(self):
        self._trav_show(self.traversal_step - 1)

    def _trav_next(self):
        self._trav_show(self.traversal_step + 1)

    def _trav_last(self):
        self._trav_show(len(self.solution_path) - 1)

    def _trav_play(self):
        if self.traversal_playing:
            self.traversal_playing = False
            self.trav_play_btn.configure(text="▶ Play", fg_color=ACCENT_GREEN)
            return
        self.traversal_playing = True
        self.trav_play_btn.configure(text="⏸ Stop", fg_color=ACCENT_AMBER)
        if self.traversal_step >= len(self.solution_path) - 1:
            self.traversal_step = 0
        self._trav_animate()

    def _trav_animate(self):
        if not self.traversal_playing:
            return
        if self.traversal_step < len(self.solution_path) - 1:
            self._trav_show(self.traversal_step + 1)
            self.after(max(50, self.animation_speed * 5), self._trav_animate)
        else:
            self.traversal_playing = False
            self.trav_play_btn.configure(text="▶ Play", fg_color=ACCENT_GREEN)

    # ─── Actions ─────────────────────────────────────────────────────────

    def _generate_city(self):
        self.grid.generate_city(building_density=0.25, traffic_chance=0.15)
        self.solution_path = []
        self.explored_cells = []
        self._reset_stats()
        self._render_map()
        self._set_status("City generated — set emergency location and dispatch point", ACCENT_GREEN)

    def _clear_routes(self):
        self.solution_path = []
        self.explored_cells = []
        self.traversal_step = 0
        self.traversal_playing = False
        self.show_explored = True
        self._set_trav_state("disabled")
        self.traversal_label.configure(text="Find a route first", text_color=TEXT_MUTED)
        self.trav_pos_label.configure(text="")
        self.trav_play_btn.configure(text="▶ Play", fg_color=ACCENT_GREEN)
        self._render_map()

    def _clear_all(self):
        self.grid.clear_all()
        self.solution_path = []
        self.explored_cells = []
        self._reset_stats()
        self._render_map()
        self._set_status("Map cleared", TEXT_MUTED)

    def _find_route(self):
        if self.animating:
            return

        if not self.grid.start:
            self._set_status("Set a dispatch point first (click mode: Dispatch Point)", ACCENT_RED)
            return
        if not self.grid.emergency:
            self._set_status("Set an emergency location first (click mode: Emergency)", ACCENT_RED)
            return

        self.solution_path = []
        self.explored_cells = []
        self.show_explored = self.explore_var.get()

        self.find_btn.configure(state="disabled", text="⏳  COMPUTING...")
        self.system_status.configure(text="● COMPUTING ROUTE", text_color=ACCENT_AMBER)
        self._update_stat("status", "COMPUTING...", ACCENT_AMBER)
        self.update()

        t0 = time.perf_counter()
        success, path, stats = self.grid.solve_astar()
        elapsed = time.perf_counter() - t0

        if success:
            self.solution_path = path
            self.explored_cells = stats.get("explored_order", [])

            if self.animate_var.get() and self.show_explored:
                self._animate_exploration(stats, elapsed)
            else:
                self._show_result(stats, elapsed)
        else:
            self.find_btn.configure(state="normal", text="FIND OPTIMAL ROUTE")
            self.system_status.configure(text="● ROUTE FAILED", text_color=ACCENT_RED)
            self._update_stat("status", "NO ROUTE FOUND", ACCENT_RED)
            self._set_status(stats.get("reason", "Route not found"), ACCENT_RED)
            self._render_map()

    def _animate_exploration(self, stats, elapsed):
        self.animating = True
        explored = stats.get("explored_order", [])
        self.explored_cells = []

        def step(idx):
            if idx >= len(explored):
                self.animating = False
                self._show_result(stats, elapsed)
                return
            self.explored_cells.append(explored[idx])
            self._render_map()
            self.after(self.animation_speed, lambda: step(idx + 1))

        step(0)

    def _show_result(self, stats, elapsed):
        self.find_btn.configure(state="normal", text="FIND OPTIMAL ROUTE")
        self.system_status.configure(text="● ROUTE ACTIVE", text_color=ACCENT_GREEN)
        self._render_map()

        path_len = stats.get("path_length", 0)
        cost = stats.get("total_cost", 0)
        explored = stats.get("states_explored", 0)

        # Estimate ETA: assume clear road = 60 km/h, each cell = 100m
        speed = 60  # km/h for emergency vehicle
        distance_km = cost * 0.1
        eta_min = (distance_km / speed) * 60
        eta_str = f"{eta_min:.1f} min" if eta_min < 60 else f"{eta_min / 60:.1f} hr"

        self._update_stat("status", "ROUTE LOCKED", ACCENT_GREEN)
        self._update_stat("distance", f"{path_len} steps", ACCENT_CYAN)
        self._update_stat("cost", f"{cost} (weighted)", TEXT_PRIMARY)
        self._update_stat("explored", f"{explored} nodes ({elapsed * 1000:.0f}ms)", TEXT_SECONDARY)
        self._update_stat("eta", eta_str, ACCENT_GREEN)

        self._set_status(
            f"Optimal route found: {path_len} steps, cost {cost}, "
            f"explored {explored} nodes in {elapsed * 1000:.1f}ms",
            ACCENT_GREEN)

        # Enable traversal
        self.traversal_step = 0
        self._set_trav_state("normal")
        total = len(self.solution_path) - 1
        self.traversal_label.configure(
            text=f"Ready — {total} steps", text_color=ACCENT_GREEN)
        self.trav_pos_label.configure(
            text="Use controls to step through route")

    # ─── Stats / Status ──────────────────────────────────────────────────

    def _update_stat(self, key, text, color):
        if key in self.stat_labels:
            self.stat_labels[key].configure(text=text, text_color=color)

    def _reset_stats(self):
        self._update_stat("status", "AWAITING DISPATCH", ACCENT_AMBER)
        self._update_stat("distance", "—", TEXT_SECONDARY)
        self._update_stat("cost", "—", TEXT_SECONDARY)
        self._update_stat("explored", "—", TEXT_SECONDARY)
        self._update_stat("eta", "—", TEXT_SECONDARY)

    def _set_status(self, text, color=TEXT_MUTED):
        self.status_text.configure(text=f"  {text}", text_color=color)


if __name__ == "__main__":
    app = EmergencyRoutingApp()
    app.mainloop()
