"""Pure Python Yutnori game engine.

The module intentionally has no GUI dependency so that its rules and state model
can later be ported almost one-to-one to Dart/Flutter.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
import random
from typing import Iterable, Optional, Sequence


WAITING_NODE = 0
FINISH_NODE = 30

# Static route presets described in the planning report.
TRACKS: dict[int, list[int]] = {
    0: [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 30],
    1: [1, 2, 3, 4, 5, 21, 29, 22, 23, 24, 15, 16, 17, 18, 19, 20, 30],
    2: [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 25, 26, 22, 27, 28, 20, 30],
    3: [1, 2, 3, 4, 5, 21, 29, 22, 27, 28, 20, 30],
}

TRACK_NAMES_KO = {
    0: "외곽로",
    1: "우상단 대각선",
    2: "좌상단-중앙 대각선",
    3: "중앙 지름길",
}

TRACK_NAMES_EN = {
    0: "Outer track",
    1: "Upper-right diagonal",
    2: "Upper-left diagonal",
    3: "Center shortcut",
}

# A route can be changed only when a crew is already stopped at the branch node.
BRANCH_OPTIONS: dict[tuple[int, int], tuple[int, ...]] = {
    (0, 5): (0, 1),
    (0, 10): (0, 2),
    (1, 22): (1, 3),
}


class CrewState(str, Enum):
    WAITING = "waiting"
    ON_BOARD = "on_board"
    FINISHED = "finished"


@dataclass(frozen=True)
class YutResult:
    key: str
    name_ko: str
    name_en: str
    steps: int
    extra_throw: bool
    sticks: tuple[int, int, int, int]

    @property
    def display_name(self) -> str:
        return f"{self.name_ko} / {self.name_en}"


@dataclass
class RuleConfig:
    team_count: int = 2
    crew_per_team: int = 5
    backdo_node1_mode: str = "return_to_waiting"  # or "jump_to_20"
    finish_requires_exact: bool = False
    three_team_end_mode: str = "first_winner"  # reserved for later ranking mode

    def validate(self) -> None:
        if self.team_count not in (2, 3):
            raise ValueError("team_count must be 2 or 3")
        if self.crew_per_team < 1:
            raise ValueError("crew_per_team must be positive")
        if self.backdo_node1_mode not in {"return_to_waiting", "jump_to_20"}:
            raise ValueError("Invalid backdo_node1_mode")
        if self.three_team_end_mode not in {"first_winner", "rank_until_second"}:
            raise ValueError("Invalid three_team_end_mode")


@dataclass
class Team:
    team_id: int
    name: str
    is_human: bool


@dataclass
class Crew:
    team_id: int
    crew_id: int
    state: CrewState = CrewState.WAITING
    node: int = WAITING_NODE
    track_id: int = 0
    track_index: int = -1

    @property
    def key(self) -> tuple[int, int]:
        return self.team_id, self.crew_id


@dataclass(frozen=True)
class MoveOption:
    team_id: int
    leader_id: int
    crew_ids: tuple[int, ...]
    from_node: int
    to_node: int
    target_track_id: int
    target_track_index: int
    steps: int
    route_label_ko: str
    route_label_en: str
    finished: bool = False
    returns_to_waiting: bool = False

    @property
    def key(self) -> tuple:
        return (
            self.team_id,
            self.leader_id,
            self.crew_ids,
            self.from_node,
            self.to_node,
            self.target_track_id,
            self.target_track_index,
            self.steps,
            self.finished,
            self.returns_to_waiting,
        )

    @property
    def display_label(self) -> str:
        if self.finished:
            destination = "골인 / HOME"
        elif self.returns_to_waiting:
            destination = "대기소 / BASE"
        else:
            destination = f"Node {self.to_node}"
        return f"{self.route_label_ko} → {destination}"


@dataclass
class MoveOutcome:
    option: MoveOption
    moved_crew_ids: tuple[int, ...]
    captured: list[tuple[int, int]] = field(default_factory=list)
    stacked_with: list[int] = field(default_factory=list)
    extra_throw: bool = False
    winner_team_id: Optional[int] = None


class YutnoriEngine:
    """State machine and rules for 2- or 3-team Yutnori."""

    def __init__(
        self,
        config: Optional[RuleConfig] = None,
        teams: Optional[Sequence[Team]] = None,
        seed: Optional[int] = None,
    ) -> None:
        self.config = config or RuleConfig()
        self.config.validate()
        self.random = random.Random(seed)

        if teams is None:
            default_names = ["Player", "CPU Red", "CPU Gold"]
            teams = [
                Team(i, default_names[i], is_human=(i == 0))
                for i in range(self.config.team_count)
            ]
        if len(teams) != self.config.team_count:
            raise ValueError("The number of teams must match config.team_count")
        self.teams = list(teams)

        self.crews: list[Crew] = [
            Crew(team_id=t.team_id, crew_id=crew_id)
            for t in self.teams
            for crew_id in range(1, self.config.crew_per_team + 1)
        ]

        self.current_team_index = 0
        self.phase = "throw"  # throw, move, game_over
        self.pending_result: Optional[YutResult] = None
        self.last_result: Optional[YutResult] = None
        self.winner_team_id: Optional[int] = None
        self.turn_number = 1

    # ------------------------------------------------------------------
    # Basic lookup and serialization
    # ------------------------------------------------------------------
    @property
    def current_team(self) -> Team:
        return self.teams[self.current_team_index]

    def crew(self, team_id: int, crew_id: int) -> Crew:
        for crew in self.crews:
            if crew.team_id == team_id and crew.crew_id == crew_id:
                return crew
        raise KeyError((team_id, crew_id))

    def team_crews(self, team_id: int) -> list[Crew]:
        return [c for c in self.crews if c.team_id == team_id]

    def to_dict(self) -> dict:
        return {
            "config": asdict(self.config),
            "teams": [asdict(t) for t in self.teams],
            "crews": [
                {
                    **asdict(c),
                    "state": c.state.value,
                }
                for c in self.crews
            ],
            "current_team_index": self.current_team_index,
            "phase": self.phase,
            "pending_result": asdict(self.pending_result) if self.pending_result else None,
            "last_result": asdict(self.last_result) if self.last_result else None,
            "winner_team_id": self.winner_team_id,
            "turn_number": self.turn_number,
        }

    # ------------------------------------------------------------------
    # Yut throwing
    # ------------------------------------------------------------------
    @staticmethod
    def classify_sticks(sticks: Sequence[int]) -> YutResult:
        if len(sticks) != 4 or any(v not in (0, 1) for v in sticks):
            raise ValueError("sticks must contain four binary values")
        bits = tuple(int(v) for v in sticks)
        flats = sum(bits)
        if flats == 0:
            return YutResult("mo", "모", "Mo", 5, True, bits)
        if flats == 4:
            return YutResult("yut", "윷", "Yut", 4, True, bits)
        if flats == 1 and bits[0] == 1:
            return YutResult("backdo", "뒷도", "Back Do", -1, False, bits)
        if flats == 1:
            return YutResult("do", "도", "Do", 1, False, bits)
        if flats == 2:
            return YutResult("gae", "개", "Gae", 2, False, bits)
        return YutResult("geol", "걸", "Geol", 3, False, bits)

    def throw_yut(self, forced_sticks: Optional[Sequence[int]] = None) -> tuple[YutResult, list[MoveOption]]:
        if self.phase != "throw":
            raise RuntimeError("It is not the throw phase")
        if self.winner_team_id is not None:
            raise RuntimeError("The game is over")

        sticks = forced_sticks or [self.random.randint(0, 1) for _ in range(4)]
        result = self.classify_sticks(sticks)
        self.pending_result = result
        self.last_result = result
        options = self.legal_moves_for(self.current_team.team_id, result)

        if not options:
            # Typical case: Back Do while no crew is on the board.
            self.pending_result = None
            self._advance_turn()
        else:
            self.phase = "move"
        return result, options

    # ------------------------------------------------------------------
    # Move generation
    # ------------------------------------------------------------------
    def _group_at(self, team_id: int, node: int) -> list[Crew]:
        return sorted(
            [
                c
                for c in self.crews
                if c.team_id == team_id and c.state == CrewState.ON_BOARD and c.node == node
            ],
            key=lambda c: c.crew_id,
        )

    @staticmethod
    def _index_of(track_id: int, node: int) -> int:
        try:
            return TRACKS[track_id].index(node)
        except ValueError as exc:
            raise ValueError(f"Node {node} is not on track {track_id}") from exc

    def _route_choices(self, crew: Crew, steps: int) -> tuple[int, ...]:
        if steps <= 0:
            return (crew.track_id,)
        return BRANCH_OPTIONS.get((crew.track_id, crew.node), (crew.track_id,))

    def legal_moves_for(self, team_id: int, result: YutResult) -> list[MoveOption]:
        if result.steps == 0:
            return []
        options: list[MoveOption] = []
        team_crews = self.team_crews(team_id)

        if result.steps > 0:
            # Each waiting crew can be launched independently.
            for crew in team_crews:
                if crew.state == CrewState.WAITING:
                    options.append(self._forward_from_waiting(crew, result.steps))

            # A stack is represented by all same-team crew at one physical node.
            visited_nodes: set[int] = set()
            for crew in sorted(team_crews, key=lambda c: c.crew_id):
                if crew.state != CrewState.ON_BOARD or crew.node in visited_nodes:
                    continue
                visited_nodes.add(crew.node)
                group = self._group_at(team_id, crew.node)
                leader = group[0]
                for route_id in self._route_choices(leader, result.steps):
                    option = self._forward_from_board(group, leader, route_id, result.steps)
                    if option is not None:
                        options.append(option)
        else:
            visited_nodes: set[int] = set()
            for crew in sorted(team_crews, key=lambda c: c.crew_id):
                if crew.state != CrewState.ON_BOARD or crew.node in visited_nodes:
                    continue
                visited_nodes.add(crew.node)
                group = self._group_at(team_id, crew.node)
                options.append(self._backward_from_board(group, group[0]))

        # Remove duplicates while preserving stable display order.
        unique: dict[tuple, MoveOption] = {}
        for option in options:
            unique.setdefault(option.key, option)
        return list(unique.values())

    def _forward_from_waiting(self, crew: Crew, steps: int) -> MoveOption:
        track = TRACKS[0]
        destination_index = steps - 1
        if destination_index >= len(track) - 1:
            destination_index = len(track) - 1
        destination = track[destination_index]
        return MoveOption(
            team_id=crew.team_id,
            leader_id=crew.crew_id,
            crew_ids=(crew.crew_id,),
            from_node=WAITING_NODE,
            to_node=destination,
            target_track_id=0,
            target_track_index=destination_index,
            steps=steps,
            route_label_ko="새 크루 출발",
            route_label_en="Launch new crew",
            finished=(destination == FINISH_NODE),
        )

    def _forward_from_board(
        self,
        group: Sequence[Crew],
        leader: Crew,
        route_id: int,
        steps: int,
    ) -> Optional[MoveOption]:
        route = TRACKS[route_id]
        start_index = self._index_of(route_id, leader.node)
        destination_index = start_index + steps

        if self.config.finish_requires_exact and destination_index > len(route) - 1:
            return None
        if destination_index >= len(route) - 1:
            destination_index = len(route) - 1

        destination = route[destination_index]
        switched = route_id != leader.track_id
        label_ko = TRACK_NAMES_KO[route_id] + (" 선택" if switched else " 유지")
        label_en = TRACK_NAMES_EN[route_id] + (" selected" if switched else " continued")
        return MoveOption(
            team_id=leader.team_id,
            leader_id=leader.crew_id,
            crew_ids=tuple(c.crew_id for c in group),
            from_node=leader.node,
            to_node=destination,
            target_track_id=route_id,
            target_track_index=destination_index,
            steps=steps,
            route_label_ko=label_ko,
            route_label_en=label_en,
            finished=(destination == FINISH_NODE),
        )

    def _backward_from_board(self, group: Sequence[Crew], leader: Crew) -> MoveOption:
        # Explicit exception from the report: node 20 always goes back to node 19.
        if leader.node == 20:
            return MoveOption(
                team_id=leader.team_id,
                leader_id=leader.crew_id,
                crew_ids=tuple(c.crew_id for c in group),
                from_node=20,
                to_node=19,
                target_track_id=0,
                target_track_index=self._index_of(0, 19),
                steps=-1,
                route_label_ko="뒷도: 19번으로 후퇴",
                route_label_en="Back Do: retreat to node 19",
            )

        if leader.node == 1:
            if self.config.backdo_node1_mode == "jump_to_20":
                return MoveOption(
                    team_id=leader.team_id,
                    leader_id=leader.crew_id,
                    crew_ids=tuple(c.crew_id for c in group),
                    from_node=1,
                    to_node=20,
                    target_track_id=0,
                    target_track_index=self._index_of(0, 20),
                    steps=-1,
                    route_label_ko="역전 규칙: 20번으로 이동",
                    route_label_en="Reverse rule: jump to node 20",
                )
            return MoveOption(
                team_id=leader.team_id,
                leader_id=leader.crew_id,
                crew_ids=tuple(c.crew_id for c in group),
                from_node=1,
                to_node=WAITING_NODE,
                target_track_id=0,
                target_track_index=-1,
                steps=-1,
                route_label_ko="뒷도: 대기소 복귀",
                route_label_en="Back Do: return to base",
                returns_to_waiting=True,
            )

        route_id = leader.track_id
        start_index = leader.track_index
        if start_index < 0 or start_index >= len(TRACKS[route_id]) or TRACKS[route_id][start_index] != leader.node:
            start_index = self._index_of(route_id, leader.node)
        destination_index = start_index - 1
        if destination_index < 0:
            return MoveOption(
                team_id=leader.team_id,
                leader_id=leader.crew_id,
                crew_ids=tuple(c.crew_id for c in group),
                from_node=leader.node,
                to_node=WAITING_NODE,
                target_track_id=0,
                target_track_index=-1,
                steps=-1,
                route_label_ko="뒷도: 대기소 복귀",
                route_label_en="Back Do: return to base",
                returns_to_waiting=True,
            )
        destination = TRACKS[route_id][destination_index]
        return MoveOption(
            team_id=leader.team_id,
            leader_id=leader.crew_id,
            crew_ids=tuple(c.crew_id for c in group),
            from_node=leader.node,
            to_node=destination,
            target_track_id=route_id,
            target_track_index=destination_index,
            steps=-1,
            route_label_ko="뒷도 1칸 후퇴",
            route_label_en="Back Do: one step backward",
        )

    # ------------------------------------------------------------------
    # Move application and turn state machine
    # ------------------------------------------------------------------
    def complete_move(self, option: MoveOption) -> MoveOutcome:
        if self.phase != "move" or self.pending_result is None:
            raise RuntimeError("There is no pending move")
        if option.team_id != self.current_team.team_id:
            raise ValueError("The move belongs to another team")

        legal = {candidate.key: candidate for candidate in self.legal_moves_for(option.team_id, self.pending_result)}
        if option.key not in legal:
            raise ValueError("The selected move is no longer legal")
        canonical = legal[option.key]

        result = self.pending_result
        outcome = self._apply_move(canonical)
        outcome.extra_throw = result.extra_throw or (
            bool(outcome.captured) and result.key not in {"yut", "mo"}
        )

        winner = self._check_winner(canonical.team_id)
        outcome.winner_team_id = winner
        self.pending_result = None

        if winner is not None:
            self.winner_team_id = winner
            self.phase = "game_over"
        elif outcome.extra_throw:
            self.phase = "throw"
        else:
            self._advance_turn()
        return outcome

    def _apply_move(self, option: MoveOption) -> MoveOutcome:
        moved = [self.crew(option.team_id, crew_id) for crew_id in option.crew_ids]
        outcome = MoveOutcome(option=option, moved_crew_ids=option.crew_ids)

        if option.returns_to_waiting:
            for crew in moved:
                self._reset_to_waiting(crew)
            return outcome

        if option.finished:
            for crew in moved:
                crew.state = CrewState.FINISHED
                crew.node = FINISH_NODE
                crew.track_id = option.target_track_id
                crew.track_index = option.target_track_index
            return outcome

        for crew in moved:
            crew.state = CrewState.ON_BOARD
            crew.node = option.to_node
            crew.track_id = option.target_track_id
            crew.track_index = option.target_track_index

        # Capture every enemy crew on the physical destination node.
        for enemy in self.crews:
            if (
                enemy.team_id != option.team_id
                and enemy.state == CrewState.ON_BOARD
                and enemy.node == option.to_node
            ):
                outcome.captured.append(enemy.key)
                self._reset_to_waiting(enemy)

        # Merge with allied crew already at the destination. The merged stack
        # adopts the route used by the moving group, which keeps future movement
        # deterministic at intersections.
        moved_ids = set(option.crew_ids)
        for ally in self.crews:
            if (
                ally.team_id == option.team_id
                and ally.state == CrewState.ON_BOARD
                and ally.node == option.to_node
                and ally.crew_id not in moved_ids
            ):
                ally.track_id = option.target_track_id
                ally.track_index = option.target_track_index
                outcome.stacked_with.append(ally.crew_id)
        return outcome

    @staticmethod
    def _reset_to_waiting(crew: Crew) -> None:
        crew.state = CrewState.WAITING
        crew.node = WAITING_NODE
        crew.track_id = 0
        crew.track_index = -1

    def _check_winner(self, team_id: int) -> Optional[int]:
        if all(c.state == CrewState.FINISHED for c in self.team_crews(team_id)):
            return team_id
        return None

    def _advance_turn(self) -> None:
        self.phase = "throw"
        self.current_team_index = (self.current_team_index + 1) % len(self.teams)
        if self.current_team_index == 0:
            self.turn_number += 1

    # ------------------------------------------------------------------
    # Heuristic support methods
    # ------------------------------------------------------------------
    def remaining_steps(self, crew: Crew) -> int:
        if crew.state == CrewState.FINISHED:
            return 0
        if crew.state == CrewState.WAITING:
            return len(TRACKS[0])
        route = TRACKS[crew.track_id]
        idx = crew.track_index
        if idx < 0 or idx >= len(route) or route[idx] != crew.node:
            idx = self._index_of(crew.track_id, crew.node)
        return (len(route) - 1) - idx

    def count_at_node(self, team_id: int, node: int) -> int:
        return sum(
            1
            for c in self.crews
            if c.team_id == team_id and c.state == CrewState.ON_BOARD and c.node == node
        )

    def assert_consistent(self) -> None:
        """Raise AssertionError if an internal invariant is broken."""
        for crew in self.crews:
            if crew.state == CrewState.WAITING:
                assert crew.node == WAITING_NODE and crew.track_index == -1
            elif crew.state == CrewState.FINISHED:
                assert crew.node == FINISH_NODE
            else:
                assert crew.node in TRACKS[crew.track_id]
                assert TRACKS[crew.track_id][crew.track_index] == crew.node

        # Crews stacked at one node must share route metadata.
        for team in self.teams:
            for node in range(1, 30):
                group = self._group_at(team.team_id, node)
                if len(group) > 1:
                    routes = {(c.track_id, c.track_index) for c in group}
                    assert len(routes) == 1


def probability_table() -> dict[str, float]:
    """Exact probabilities under four independent fair binary sticks."""
    counts: dict[str, int] = {}
    for number in range(16):
        sticks = tuple((number >> bit) & 1 for bit in range(4))
        result = YutnoriEngine.classify_sticks(sticks)
        counts[result.key] = counts.get(result.key, 0) + 1
    return {key: count / 16.0 for key, count in counts.items()}
