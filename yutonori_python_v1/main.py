"""Tkinter desktop prototype for the Yutnori game engine.

Run:
    python main.py

Only Python's standard library is required.
"""

from __future__ import annotations

import json
import math
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Callable, Optional

from ai_player import YutnoriAI
from engine import (
    CrewState,
    FINISH_NODE,
    MoveOption,
    MoveOutcome,
    RuleConfig,
    Team,
    TRACKS,
    YutResult,
    YutnoriEngine,
)


WINDOW_BG = "#081126"
PANEL_BG = "#101d39"
PANEL_BG_2 = "#15264a"
TEXT = "#ecf4ff"
MUTED = "#9fb2d3"
GOLD = "#ffd166"
NODE_FILL = "#132a50"
NODE_OUTLINE = "#7bdff2"
LINE_COLOR = "#45658f"
HIGHLIGHT = "#f9f871"
TEAM_COLORS = ["#4cc9f0", "#ff5d8f", "#f6bd60"]
TEAM_DARK = ["#05668d", "#9d174d", "#9a6700"]


NODE_POSITIONS: dict[int, tuple[int, int]] = {
    1: (715, 500),
    2: (715, 405),
    3: (715, 310),
    4: (715, 215),
    5: (715, 120),
    6: (600, 120),
    7: (485, 120),
    8: (370, 120),
    9: (255, 120),
    10: (140, 120),
    11: (140, 215),
    12: (140, 310),
    13: (140, 405),
    14: (140, 500),
    15: (140, 595),
    16: (255, 595),
    17: (370, 595),
    18: (485, 595),
    19: (600, 595),
    20: (715, 595),
    21: (615, 205),
    29: (520, 280),
    22: (427, 357),
    23: (335, 445),
    24: (235, 535),
    25: (235, 205),
    26: (335, 295),
    27: (520, 445),
    28: (615, 535),
}


class YutnoriApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Constellation Yutnori - Python Prototype")
        self.root.geometry("1280x820")
        self.root.minsize(1160, 760)
        self.root.configure(bg=WINDOW_BG)

        self.engine: YutnoriEngine
        self.ai_players: dict[int, YutnoriAI] = {}
        self.current_options: list[MoveOption] = []
        self.ai_job: Optional[str] = None
        self.log_lines: list[str] = []

        self._build_layout()
        self.start_new_game(team_count=2, backdo_mode="return_to_waiting")
        self.root.after(150, self.open_setup_dialog)

    # ------------------------------------------------------------------
    # Layout
    # ------------------------------------------------------------------
    def _build_layout(self) -> None:
        header = tk.Frame(self.root, bg=WINDOW_BG, height=56)
        header.pack(fill="x", padx=12, pady=(10, 4))

        title = tk.Label(
            header,
            text="CONSTELLATION YUTNORI",
            bg=WINDOW_BG,
            fg=GOLD,
            font=("Arial", 19, "bold"),
        )
        title.pack(side="left")
        subtitle = tk.Label(
            header,
            text="  윷놀이 코어 엔진 + AI 데스크톱 프로토타입",
            bg=WINDOW_BG,
            fg=MUTED,
            font=("Arial", 11),
        )
        subtitle.pack(side="left", pady=(7, 0))

        tk.Button(
            header,
            text="새 게임 / NEW",
            command=self.open_setup_dialog,
            bg=PANEL_BG_2,
            fg=TEXT,
            activebackground="#24406e",
            activeforeground=TEXT,
            relief="flat",
            padx=14,
            pady=7,
        ).pack(side="right", padx=(8, 0))
        tk.Button(
            header,
            text="규칙 / RULES",
            command=self.show_rules,
            bg=PANEL_BG_2,
            fg=TEXT,
            activebackground="#24406e",
            activeforeground=TEXT,
            relief="flat",
            padx=14,
            pady=7,
        ).pack(side="right")

        body = tk.Frame(self.root, bg=WINDOW_BG)
        body.pack(fill="both", expand=True, padx=12, pady=(0, 12))

        self.board_canvas = tk.Canvas(
            body,
            width=850,
            height=720,
            bg="#07152d",
            highlightthickness=1,
            highlightbackground="#29436c",
        )
        self.board_canvas.pack(side="left", fill="both", expand=True)

        self.side_panel = tk.Frame(body, width=390, bg=PANEL_BG)
        self.side_panel.pack(side="right", fill="y", padx=(12, 0))
        self.side_panel.pack_propagate(False)

        self.status_label = tk.Label(
            self.side_panel,
            text="",
            bg=PANEL_BG,
            fg=TEXT,
            font=("Arial", 14, "bold"),
            wraplength=350,
            justify="left",
        )
        self.status_label.pack(fill="x", padx=16, pady=(16, 6))

        self.turn_label = tk.Label(
            self.side_panel,
            text="",
            bg=PANEL_BG,
            fg=MUTED,
            font=("Arial", 10),
            anchor="w",
        )
        self.turn_label.pack(fill="x", padx=16)

        self.yut_canvas = tk.Canvas(
            self.side_panel,
            width=350,
            height=120,
            bg=PANEL_BG_2,
            highlightthickness=0,
        )
        self.yut_canvas.pack(padx=16, pady=12)

        self.throw_button = tk.Button(
            self.side_panel,
            text="윷 던지기  /  THROW",
            command=self.on_human_throw,
            bg="#2962ff",
            fg="white",
            activebackground="#4f7cff",
            activeforeground="white",
            relief="flat",
            font=("Arial", 13, "bold"),
            pady=12,
        )
        self.throw_button.pack(fill="x", padx=16)

        separator = ttk.Separator(self.side_panel, orient="horizontal")
        separator.pack(fill="x", padx=16, pady=12)

        tk.Label(
            self.side_panel,
            text="YOUR CREW · 크루 5명",
            bg=PANEL_BG,
            fg=GOLD,
            font=("Arial", 10, "bold"),
            anchor="w",
        ).pack(fill="x", padx=16)

        self.crew_frame = tk.Frame(self.side_panel, bg=PANEL_BG)
        self.crew_frame.pack(fill="x", padx=16, pady=(6, 8))
        self.crew_buttons: dict[int, tk.Button] = {}
        for crew_id in range(1, 6):
            button = tk.Button(
                self.crew_frame,
                text=f"Crew {crew_id}",
                command=lambda cid=crew_id: self.on_crew_selected(cid),
                bg=PANEL_BG_2,
                fg=TEXT,
                activebackground="#294a7e",
                activeforeground=TEXT,
                relief="flat",
                anchor="w",
                padx=10,
                pady=7,
            )
            button.pack(fill="x", pady=2)
            self.crew_buttons[crew_id] = button

        self.team_summary_frame = tk.Frame(self.side_panel, bg=PANEL_BG)
        self.team_summary_frame.pack(fill="x", padx=16, pady=4)

        tk.Label(
            self.side_panel,
            text="GAME LOG",
            bg=PANEL_BG,
            fg=GOLD,
            font=("Arial", 10, "bold"),
            anchor="w",
        ).pack(fill="x", padx=16, pady=(8, 4))

        self.log_text = tk.Text(
            self.side_panel,
            height=10,
            bg="#09162e",
            fg="#dce9ff",
            insertbackground="white",
            relief="flat",
            wrap="word",
            font=("Consolas", 9),
            state="disabled",
        )
        self.log_text.pack(fill="both", expand=True, padx=16, pady=(0, 16))

    # ------------------------------------------------------------------
    # Game setup
    # ------------------------------------------------------------------
    def open_setup_dialog(self) -> None:
        dialog = tk.Toplevel(self.root)
        dialog.title("New Game")
        dialog.configure(bg=PANEL_BG)
        dialog.transient(self.root)
        dialog.grab_set()
        dialog.resizable(False, False)

        tk.Label(
            dialog,
            text="새 게임 설정 / NEW GAME",
            bg=PANEL_BG,
            fg=GOLD,
            font=("Arial", 16, "bold"),
        ).pack(padx=24, pady=(20, 12))

        team_var = tk.IntVar(value=getattr(getattr(self, "engine", None), "config", RuleConfig()).team_count)
        backdo_var = tk.StringVar(
            value=getattr(getattr(self, "engine", None), "config", RuleConfig()).backdo_node1_mode
        )

        section = tk.Frame(dialog, bg=PANEL_BG)
        section.pack(fill="x", padx=24)
        tk.Label(section, text="게임 모드", bg=PANEL_BG, fg=TEXT, font=("Arial", 11, "bold")).pack(anchor="w")
        for value, text in (
            (2, "2팀: 사람 1명 vs 컴퓨터 1명"),
            (3, "3팀: 사람 1명 vs 컴퓨터 2명"),
        ):
            tk.Radiobutton(
                section,
                text=text,
                variable=team_var,
                value=value,
                bg=PANEL_BG,
                fg=TEXT,
                activebackground=PANEL_BG,
                activeforeground=TEXT,
                selectcolor=PANEL_BG_2,
            ).pack(anchor="w", pady=2)

        tk.Label(section, text="\nNode 1의 뒷도 규칙", bg=PANEL_BG, fg=TEXT, font=("Arial", 11, "bold")).pack(anchor="w")
        tk.Radiobutton(
            section,
            text="대중 규칙: 대기소로 복귀",
            variable=backdo_var,
            value="return_to_waiting",
            bg=PANEL_BG,
            fg=TEXT,
            activebackground=PANEL_BG,
            activeforeground=TEXT,
            selectcolor=PANEL_BG_2,
        ).pack(anchor="w", pady=2)
        tk.Radiobutton(
            section,
            text="역전 규칙: Node 20으로 이동",
            variable=backdo_var,
            value="jump_to_20",
            bg=PANEL_BG,
            fg=TEXT,
            activebackground=PANEL_BG,
            activeforeground=TEXT,
            selectcolor=PANEL_BG_2,
        ).pack(anchor="w", pady=2)

        buttons = tk.Frame(dialog, bg=PANEL_BG)
        buttons.pack(fill="x", padx=24, pady=20)

        def apply() -> None:
            self.start_new_game(team_var.get(), backdo_var.get())
            dialog.destroy()

        tk.Button(
            buttons,
            text="시작 / START",
            command=apply,
            bg="#2962ff",
            fg="white",
            relief="flat",
            padx=20,
            pady=8,
        ).pack(side="right")
        tk.Button(
            buttons,
            text="취소",
            command=dialog.destroy,
            bg=PANEL_BG_2,
            fg=TEXT,
            relief="flat",
            padx=16,
            pady=8,
        ).pack(side="right", padx=(0, 8))

        dialog.update_idletasks()
        x = self.root.winfo_rootx() + (self.root.winfo_width() - dialog.winfo_width()) // 2
        y = self.root.winfo_rooty() + (self.root.winfo_height() - dialog.winfo_height()) // 2
        dialog.geometry(f"+{max(x, 0)}+{max(y, 0)}")

    def start_new_game(self, team_count: int, backdo_mode: str) -> None:
        if self.ai_job:
            try:
                self.root.after_cancel(self.ai_job)
            except tk.TclError:
                pass
            self.ai_job = None

        config = RuleConfig(
            team_count=team_count,
            crew_per_team=5,
            backdo_node1_mode=backdo_mode,
            finish_requires_exact=False,
        )
        names = ["PLAYER", "CPU RED", "CPU GOLD"]
        teams = [Team(i, names[i], i == 0) for i in range(team_count)]
        self.engine = YutnoriEngine(config=config, teams=teams)
        self.ai_players = {
            team.team_id: YutnoriAI(difficulty="normal")
            for team in teams
            if not team.is_human
        }
        self.current_options = []
        self.log_lines = []
        self._append_log(f"새 게임 시작: {team_count}팀, 팀당 5 크루")
        self._append_log("PLAYER가 먼저 던집니다.")
        self.refresh_all()

    # ------------------------------------------------------------------
    # Human actions
    # ------------------------------------------------------------------
    def on_human_throw(self) -> None:
        if self.engine.phase != "throw" or not self.engine.current_team.is_human:
            return
        result, options = self.engine.throw_yut()
        self.current_options = options
        self._append_log(f"PLAYER 투척: {result.display_name} ({result.steps:+d})")
        if not options:
            self._append_log("이동할 크루가 없어 낙 처리되었습니다.")
        self.refresh_all()
        self._schedule_ai_if_needed()

    def on_crew_selected(self, crew_id: int) -> None:
        if self.engine.phase != "move" or not self.engine.current_team.is_human:
            return
        matches = [
            option
            for option in self.current_options
            if option.leader_id == crew_id or (option.from_node != 0 and crew_id in option.crew_ids)
        ]
        if not matches:
            return
        if len(matches) == 1:
            self._apply_human_move(matches[0])
        else:
            self._show_route_choice(matches)

    def _show_route_choice(self, options: list[MoveOption]) -> None:
        dialog = tk.Toplevel(self.root)
        dialog.title("Choose Route")
        dialog.configure(bg=PANEL_BG)
        dialog.transient(self.root)
        dialog.grab_set()
        dialog.resizable(False, False)
        tk.Label(
            dialog,
            text="이동 경로를 선택하세요\nCHOOSE A ROUTE",
            bg=PANEL_BG,
            fg=GOLD,
            font=("Arial", 13, "bold"),
            justify="center",
        ).pack(padx=24, pady=(18, 10))

        for option in options:
            tk.Button(
                dialog,
                text=f"{option.display_label}\n{option.route_label_en}",
                command=lambda opt=option: (dialog.destroy(), self._apply_human_move(opt)),
                bg=PANEL_BG_2,
                fg=TEXT,
                activebackground="#294a7e",
                activeforeground=TEXT,
                relief="flat",
                width=38,
                pady=9,
            ).pack(padx=20, pady=4)
        tk.Button(
            dialog,
            text="취소 / CANCEL",
            command=dialog.destroy,
            bg="#263753",
            fg=MUTED,
            relief="flat",
            width=38,
            pady=7,
        ).pack(padx=20, pady=(8, 16))

    def _apply_human_move(self, option: MoveOption) -> None:
        outcome = self.engine.complete_move(option)
        self.current_options = []
        self._log_move(self.engine.teams[option.team_id].name, outcome)
        self.refresh_all()
        self._schedule_ai_if_needed()

    # ------------------------------------------------------------------
    # AI actions
    # ------------------------------------------------------------------
    def _schedule_ai_if_needed(self) -> None:
        if self.engine.phase == "game_over" or self.engine.current_team.is_human:
            return
        if self.ai_job:
            return
        self.ai_job = self.root.after(850, self._ai_throw)

    def _ai_throw(self) -> None:
        self.ai_job = None
        if self.engine.phase != "throw" or self.engine.current_team.is_human:
            return
        team = self.engine.current_team
        result, options = self.engine.throw_yut()
        self.current_options = options
        self._append_log(f"{team.name} 투척: {result.display_name} ({result.steps:+d})")
        self.refresh_all()
        if options:
            self.ai_job = self.root.after(850, lambda: self._ai_move(team.team_id, options))
        else:
            self._append_log(f"{team.name}: 이동할 크루가 없어 낙 처리")
            self._schedule_ai_if_needed()

    def _ai_move(self, team_id: int, options: list[MoveOption]) -> None:
        self.ai_job = None
        if self.engine.phase != "move" or self.engine.current_team.team_id != team_id:
            return
        ai = self.ai_players[team_id]
        option = ai.choose_move(self.engine, options)
        outcome = self.engine.complete_move(option)
        self.current_options = []
        self._log_move(self.engine.teams[team_id].name, outcome)
        self.refresh_all()
        self._schedule_ai_if_needed()

    # ------------------------------------------------------------------
    # Drawing and status
    # ------------------------------------------------------------------
    def refresh_all(self) -> None:
        self.engine.assert_consistent()
        self._draw_board()
        self._draw_yut_result(self.engine.last_result)
        self._update_status()
        self._update_crew_buttons()
        self._update_team_summaries()
        self._render_log()

    def _draw_board(self) -> None:
        c = self.board_canvas
        c.delete("all")
        width = max(c.winfo_width(), 850)
        height = max(c.winfo_height(), 720)

        # Deterministic star field for the constellation theme.
        for i in range(95):
            x = (i * 83 + 47) % width
            y = (i * 137 + 29) % height
            radius = 1 if i % 5 else 2
            c.create_oval(x - radius, y - radius, x + radius, y + radius, fill="#5f7da8", outline="")

        c.create_text(28, 26, text="POLAR STAR BOARD", fill=MUTED, anchor="w", font=("Arial", 10, "bold"))
        c.create_text(28, 48, text="29 nodes · 4 routes · 5 crew per team", fill="#6f88ad", anchor="w", font=("Arial", 9))

        outer = list(range(1, 21))
        self._draw_route(outer, width=4)
        self._draw_route([5, 21, 29, 22, 23, 24, 15], width=3)
        self._draw_route([10, 25, 26, 22], width=3)
        self._draw_route([22, 27, 28, 20], width=3)

        candidate_destinations = {
            option.to_node
            for option in self.current_options
            if option.to_node not in (0, FINISH_NODE)
        }
        movable_nodes = {
            option.from_node
            for option in self.current_options
            if option.from_node not in (0, FINISH_NODE)
        }

        branch_nodes = {5, 10, 22}
        for node, (x, y) in NODE_POSITIONS.items():
            radius = 22 if node in branch_nodes else 17
            if node in candidate_destinations:
                c.create_oval(
                    x - radius - 7,
                    y - radius - 7,
                    x + radius + 7,
                    y + radius + 7,
                    outline=HIGHLIGHT,
                    width=3,
                )
            fill = "#29466f" if node in branch_nodes else NODE_FILL
            outline = HIGHLIGHT if node in movable_nodes else NODE_OUTLINE
            c.create_oval(x - radius, y - radius, x + radius, y + radius, fill=fill, outline=outline, width=2)
            c.create_text(x, y, text=str(node), fill=TEXT, font=("Arial", 9, "bold"))

        # Center label and finish gate.
        c.create_text(427, 392, text="CENTER", fill=MUTED, font=("Arial", 8, "bold"))
        c.create_rectangle(748, 555, 824, 635, fill="#132a50", outline=GOLD, width=2)
        c.create_text(786, 577, text="HOME", fill=GOLD, font=("Arial", 12, "bold"))
        c.create_text(786, 602, text="Node 30", fill=TEXT, font=("Arial", 9))
        c.create_text(786, 622, text="GOAL", fill=MUTED, font=("Arial", 8))

        # Draw physical groups, one marker per team per node.
        offsets = [(-10, -10), (11, -9), (0, 12)]
        for team in self.engine.teams:
            by_node: dict[int, list[int]] = {}
            for crew in self.engine.team_crews(team.team_id):
                if crew.state == CrewState.ON_BOARD:
                    by_node.setdefault(crew.node, []).append(crew.crew_id)
            for node, ids in by_node.items():
                x, y = NODE_POSITIONS[node]
                dx, dy = offsets[team.team_id]
                cx, cy = x + dx, y + dy
                tag = f"team{team.team_id}_node{node}"
                c.create_oval(
                    cx - 13,
                    cy - 13,
                    cx + 13,
                    cy + 13,
                    fill=TEAM_COLORS[team.team_id],
                    outline="white",
                    width=2,
                    tags=(tag, "piece"),
                )
                label = str(ids[0]) if len(ids) == 1 else f"×{len(ids)}"
                c.create_text(cx, cy, text=label, fill="#06101f", font=("Arial", 9, "bold"), tags=(tag, "piece"))
                if team.is_human:
                    c.tag_bind(tag, "<Button-1>", lambda _event, cid=ids[0]: self.on_crew_selected(cid))
                    c.tag_bind(tag, "<Enter>", lambda _event: c.configure(cursor="hand2"))
                    c.tag_bind(tag, "<Leave>", lambda _event: c.configure(cursor=""))

        # Legend.
        y = 682
        for team in self.engine.teams:
            x = 35 + team.team_id * 185
            c.create_oval(x, y - 8, x + 16, y + 8, fill=TEAM_COLORS[team.team_id], outline="white")
            c.create_text(x + 24, y, text=team.name, fill=TEXT, anchor="w", font=("Arial", 9, "bold"))

    def _draw_route(self, nodes: list[int], width: int) -> None:
        points: list[int] = []
        for node in nodes:
            points.extend(NODE_POSITIONS[node])
        self.board_canvas.create_line(*points, fill=LINE_COLOR, width=width, smooth=False)

    def _draw_yut_result(self, result: Optional[YutResult]) -> None:
        c = self.yut_canvas
        c.delete("all")
        c.create_text(175, 14, text="YUT STICKS", fill=MUTED, font=("Arial", 8, "bold"))
        sticks = result.sticks if result else (0, 0, 0, 0)
        for i, bit in enumerate(sticks):
            x1 = 20 + i * 82
            y1 = 32
            x2 = x1 + 62
            y2 = 82
            if bit == 1:
                c.create_rectangle(x1, y1, x2, y2, fill="#e8d8b7", outline=GOLD, width=2)
                c.create_line(x1 + 10, (y1 + y2) // 2, x2 - 10, (y1 + y2) // 2, fill="#785b35", width=3)
                side = "FLAT"
            else:
                c.create_oval(x1, y1, x2, y2, fill="#8c6b43", outline="#f3d5a0", width=2)
                c.create_arc(x1 + 10, y1 + 8, x2 - 10, y2 - 8, start=25, extent=130, style="arc", outline="#d4b07a", width=2)
                side = "ROUND"
            if i == 0:
                c.create_text((x1 + x2) // 2, y1 + 10, text="★", fill="#b00020" if bit else "#ffe082", font=("Arial", 9, "bold"))
            c.create_text((x1 + x2) // 2, 94, text=side, fill=MUTED, font=("Arial", 7))

        label = result.display_name if result else "Press THROW"
        c.create_text(175, 111, text=label, fill=GOLD if result else MUTED, font=("Arial", 10, "bold"))

    def _update_status(self) -> None:
        team = self.engine.current_team
        phase_text = {
            "throw": "윷을 던질 차례입니다.",
            "move": "이동할 크루를 선택하세요.",
            "game_over": "게임이 종료되었습니다.",
        }[self.engine.phase]

        if self.engine.phase == "game_over" and self.engine.winner_team_id is not None:
            winner = self.engine.teams[self.engine.winner_team_id]
            self.status_label.config(text=f"🏆 {winner.name} 승리!\n{winner.name} WINS")
        else:
            self.status_label.config(text=f"{team.name}\n{phase_text}")
        self.turn_label.config(text=f"Round {self.engine.turn_number} · Phase: {self.engine.phase.upper()}")

        can_throw = self.engine.phase == "throw" and team.is_human
        self.throw_button.config(state="normal" if can_throw else "disabled")
        if self.engine.phase == "move" and team.is_human:
            self.throw_button.config(text="크루를 선택하세요 / SELECT CREW")
        elif self.engine.phase == "game_over":
            self.throw_button.config(text="GAME OVER")
        elif not team.is_human:
            self.throw_button.config(text=f"{team.name} THINKING...")
        else:
            self.throw_button.config(text="윷 던지기  /  THROW")

    def _update_crew_buttons(self) -> None:
        human_team_id = 0
        available_ids: set[int] = set()
        if self.engine.current_team.is_human and self.engine.phase == "move":
            for option in self.current_options:
                available_ids.update(option.crew_ids)

        for crew_id, button in self.crew_buttons.items():
            crew = self.engine.crew(human_team_id, crew_id)
            if crew.state == CrewState.WAITING:
                state = "BASE · 대기"
            elif crew.state == CrewState.FINISHED:
                state = "HOME · 골인"
            else:
                stack_size = self.engine.count_at_node(human_team_id, crew.node)
                stack = f" · STACK×{stack_size}" if stack_size > 1 else ""
                state = f"Node {crew.node} · {crew.track_id}번 경로{stack}"
            prefix = "▶ " if crew_id in available_ids else "   "
            button.config(
                text=f"{prefix}Crew {crew_id}    {state}",
                state="normal" if crew_id in available_ids else "disabled",
                bg="#244a78" if crew_id in available_ids else PANEL_BG_2,
            )

    def _update_team_summaries(self) -> None:
        for widget in self.team_summary_frame.winfo_children():
            widget.destroy()
        for team in self.engine.teams:
            crews = self.engine.team_crews(team.team_id)
            waiting = sum(c.state == CrewState.WAITING for c in crews)
            board = sum(c.state == CrewState.ON_BOARD for c in crews)
            finished = sum(c.state == CrewState.FINISHED for c in crews)
            row = tk.Frame(self.team_summary_frame, bg=PANEL_BG)
            row.pack(fill="x", pady=2)
            tk.Label(row, text="●", fg=TEAM_COLORS[team.team_id], bg=PANEL_BG, font=("Arial", 13)).pack(side="left")
            tk.Label(
                row,
                text=f"{team.name}: BASE {waiting} · BOARD {board} · HOME {finished}",
                fg=TEXT,
                bg=PANEL_BG,
                font=("Arial", 9),
            ).pack(side="left", padx=4)

    # ------------------------------------------------------------------
    # Logging and dialogs
    # ------------------------------------------------------------------
    def _log_move(self, team_name: str, outcome: MoveOutcome) -> None:
        option = outcome.option
        crew_text = "+".join(str(cid) for cid in option.crew_ids)
        if option.finished:
            destination = "HOME"
        elif option.returns_to_waiting:
            destination = "BASE"
        else:
            destination = f"Node {option.to_node}"
        self._append_log(f"{team_name} Crew[{crew_text}] → {destination}")
        if outcome.stacked_with:
            joined = ",".join(str(cid) for cid in outcome.stacked_with)
            self._append_log(f"  업기: Crew {joined}와 스택 결성")
        if outcome.captured:
            captured = ", ".join(f"T{team + 1}-C{crew}" for team, crew in outcome.captured)
            self._append_log(f"  잡기: {captured}를 대기소로 이동")
        if outcome.extra_throw and outcome.winner_team_id is None:
            self._append_log(f"  {team_name} 추가 투척")
        if outcome.winner_team_id is not None:
            winner = self.engine.teams[outcome.winner_team_id]
            self._append_log(f"🏆 {winner.name}가 5명의 크루를 모두 골인시켰습니다!")
            messagebox.showinfo("Game Over", f"{winner.name} 승리!\n{winner.name} WINS")

    def _append_log(self, line: str) -> None:
        self.log_lines.append(line)
        self.log_lines = self.log_lines[-120:]
        if hasattr(self, "log_text"):
            self._render_log()

    def _render_log(self) -> None:
        self.log_text.config(state="normal")
        self.log_text.delete("1.0", "end")
        self.log_text.insert("end", "\n".join(self.log_lines))
        self.log_text.see("end")
        self.log_text.config(state="disabled")

    def show_rules(self) -> None:
        text = (
            "핵심 규칙\n\n"
            "• 2팀 또는 3팀, 팀당 크루 5명\n"
            "• 도/개/걸/윷/모 = +1/+2/+3/+4/+5, 뒷도 = -1\n"
            "• 윷·모는 추가 투척\n"
            "• 도·개·걸·뒷도로 상대를 잡으면 추가 투척\n"
            "• 같은 팀 크루가 같은 노드에 도착하면 업기(스택)\n"
            "• Node 5, 10, 22에 정확히 멈춘 뒤 다음 전진에서 경로 선택\n"
            "• 5명의 크루를 먼저 모두 HOME에 보내면 승리\n\n"
            "Flutter 이식을 위해 게임 엔진(engine.py)은 UI와 완전히 분리되어 있습니다."
        )
        messagebox.showinfo("Rules", text)


def main() -> None:
    root = tk.Tk()
    app = YutnoriApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
