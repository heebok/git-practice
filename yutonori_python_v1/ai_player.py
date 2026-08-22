"""Heuristic computer player for the Yutnori engine."""

from __future__ import annotations

import copy
import random
from dataclasses import dataclass
from typing import Sequence

from engine import CrewState, MoveOption, YutResult, YutnoriEngine


@dataclass
class ScoredMove:
    option: MoveOption
    score: float
    explanation: str


class YutnoriAI:
    """A fast, explainable heuristic AI suitable for desktop and Flutter ports."""

    RESULT_PROBABILITIES = {
        -1: 1 / 16,
        1: 3 / 16,
        2: 6 / 16,
        3: 4 / 16,
        4: 1 / 16,
        5: 1 / 16,
    }

    def __init__(self, seed: int | None = None, difficulty: str = "normal") -> None:
        self.random = random.Random(seed)
        self.difficulty = difficulty

    def choose_move(self, engine: YutnoriEngine, options: Sequence[MoveOption]) -> MoveOption:
        if not options:
            raise ValueError("No legal move options")
        scored = [self.score_move(engine, option) for option in options]
        scored.sort(key=lambda item: item.score, reverse=True)

        # Easy mode sometimes chooses among the top few moves. Normal and hard
        # remain deterministic apart from a tiny tie-breaking jitter.
        if self.difficulty == "easy" and len(scored) > 1:
            pool = scored[: min(3, len(scored))]
            return self.random.choice(pool).option
        return scored[0].option

    def score_move(self, engine: YutnoriEngine, option: MoveOption) -> ScoredMove:
        before = copy.deepcopy(engine)
        after = copy.deepcopy(engine)
        outcome = after._apply_move(option)  # Pure simulation; turn state is irrelevant here.

        team_id = option.team_id
        moved_count = len(option.crew_ids)
        score = 0.0
        reasons: list[str] = []

        # 1. Finishing is overwhelmingly valuable.
        newly_finished = sum(
            1
            for crew_id in option.crew_ids
            if after.crew(team_id, crew_id).state == CrewState.FINISHED
            and before.crew(team_id, crew_id).state != CrewState.FINISHED
        )
        if newly_finished:
            value = 1200.0 * newly_finished
            score += value
            reasons.append(f"finish +{value:.0f}")

        # 2. Capturing is strong, especially against a stack.
        if outcome.captured:
            value = 430.0 * len(outcome.captured)
            score += value
            reasons.append(f"capture +{value:.0f}")

        # 3. Measure route progress for every moved crew.
        progress_gain = 0
        for crew_id in option.crew_ids:
            old_remaining = before.remaining_steps(before.crew(team_id, crew_id))
            new_remaining = after.remaining_steps(after.crew(team_id, crew_id))
            progress_gain += old_remaining - new_remaining
        if progress_gain:
            value = 23.0 * progress_gain
            score += value
            reasons.append(f"progress +{value:.0f}")

        # 4. Launching a crew prevents all pieces from remaining idle.
        if option.from_node == 0 and not option.finished:
            score += 28.0
            reasons.append("launch +28")

        # 5. Moderate stack bonus, offset later by capture risk.
        if not option.finished and not option.returns_to_waiting:
            stack_size = after.count_at_node(team_id, option.to_node)
            if stack_size > 1:
                value = 36.0 * (stack_size - 1)
                score += value
                reasons.append(f"stack +{value:.0f}")

        # 6. Reward center shortcuts because they reduce the remaining route.
        if option.target_track_id == 3:
            score += 70.0
            reasons.append("shortcut +70")
        elif option.target_track_id in (1, 2) and option.target_track_id != before.crew(team_id, option.leader_id).track_id:
            score += 32.0
            reasons.append("diagonal +32")

        # 7. Returning to base is a significant setback.
        if option.returns_to_waiting:
            penalty = 180.0 * moved_count
            score -= penalty
            reasons.append(f"base -{penalty:.0f}")

        # 8. Estimate whether opponents can capture the destination on their
        # next ordinary throw. This discourages reckless large stacks.
        if not option.finished and not option.returns_to_waiting:
            risk = self._capture_risk(after, team_id, option.to_node)
            penalty = risk * (210.0 + 95.0 * moved_count)
            score -= penalty
            if penalty > 1:
                reasons.append(f"risk -{penalty:.0f}")

        # 9. Tiny deterministic-looking noise avoids repeated identical choices.
        score += self.random.uniform(-0.05, 0.05)
        return ScoredMove(option, score, ", ".join(reasons) or "neutral")

    def _capture_risk(self, engine: YutnoriEngine, moving_team_id: int, target_node: int) -> float:
        total_risk = 0.0
        for team in engine.teams:
            if team.team_id == moving_team_id:
                continue
            team_risk = 0.0
            for steps, probability in self.RESULT_PROBABILITIES.items():
                synthetic = self._result_for_steps(steps)
                options = engine.legal_moves_for(team.team_id, synthetic)
                if any(
                    not option.finished
                    and not option.returns_to_waiting
                    and option.to_node == target_node
                    for option in options
                ):
                    team_risk += probability
            # Multiple opponents increase danger, but cap the combined estimate.
            total_risk = 1.0 - (1.0 - total_risk) * (1.0 - team_risk)
        return min(1.0, total_risk)

    @staticmethod
    def _result_for_steps(steps: int) -> YutResult:
        mapping = {
            -1: YutResult("backdo", "뒷도", "Back Do", -1, False, (1, 0, 0, 0)),
            1: YutResult("do", "도", "Do", 1, False, (0, 1, 0, 0)),
            2: YutResult("gae", "개", "Gae", 2, False, (1, 1, 0, 0)),
            3: YutResult("geol", "걸", "Geol", 3, False, (1, 1, 1, 0)),
            4: YutResult("yut", "윷", "Yut", 4, True, (1, 1, 1, 1)),
            5: YutResult("mo", "모", "Mo", 5, True, (0, 0, 0, 0)),
        }
        return mapping[steps]
