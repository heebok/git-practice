import unittest

from engine import TRACKS, CrewState, RuleConfig, Team, YutnoriEngine, probability_table


class EngineTests(unittest.TestCase):
    def make_engine(self, backdo_mode="return_to_waiting"):
        return YutnoriEngine(
            RuleConfig(team_count=2, crew_per_team=5, backdo_node1_mode=backdo_mode),
            teams=[Team(0, "Human", True), Team(1, "CPU", False)],
            seed=1,
        )

    def force_piece(self, engine, team_id, crew_id, node, track_id):
        crew = engine.crew(team_id, crew_id)
        crew.state = CrewState.ON_BOARD
        crew.node = node
        crew.track_id = track_id
        crew.track_index = engine._index_of(track_id, node)

    def test_probability_table(self):
        table = probability_table()
        self.assertEqual(table["mo"], 1 / 16)
        self.assertEqual(table["yut"], 1 / 16)
        self.assertEqual(table["backdo"], 1 / 16)
        self.assertEqual(table["do"], 3 / 16)
        self.assertEqual(table["gae"], 6 / 16)
        self.assertEqual(table["geol"], 4 / 16)
        self.assertAlmostEqual(sum(table.values()), 1.0)

    def test_branch_at_node_5(self):
        engine = self.make_engine()
        self.force_piece(engine, 0, 1, 5, 0)
        result = engine.classify_sticks((0, 1, 0, 0))  # Do +1
        options = engine.legal_moves_for(0, result)
        piece_options = [o for o in options if o.leader_id == 1 and o.from_node == 5]
        destinations = {(o.target_track_id, o.to_node) for o in piece_options}
        self.assertEqual(destinations, {(0, 6), (1, 21)})


    def test_node_29_is_between_21_and_22(self):
        self.assertEqual(TRACKS[1][5:9], [21, 29, 22, 23])
        self.assertEqual(TRACKS[3][5:9], [21, 29, 22, 27])

        engine = self.make_engine()
        self.force_piece(engine, 0, 1, 21, 1)
        do_result = engine.classify_sticks((0, 1, 0, 0))
        option = next(o for o in engine.legal_moves_for(0, do_result) if o.leader_id == 1)
        self.assertEqual(option.to_node, 29)

        self.force_piece(engine, 0, 1, 29, 1)
        option = next(o for o in engine.legal_moves_for(0, do_result) if o.leader_id == 1)
        self.assertEqual(option.to_node, 22)

    def test_stack_moves_together(self):
        engine = self.make_engine()
        self.force_piece(engine, 0, 1, 3, 0)
        self.force_piece(engine, 0, 2, 3, 0)
        result = engine.classify_sticks((0, 1, 0, 0))
        engine.phase = "move"
        engine.pending_result = result
        option = next(o for o in engine.legal_moves_for(0, result) if o.from_node == 3)
        outcome = engine.complete_move(option)
        self.assertEqual(set(outcome.moved_crew_ids), {1, 2})
        self.assertEqual(engine.crew(0, 1).node, 4)
        self.assertEqual(engine.crew(0, 2).node, 4)

    def test_capture_and_extra_throw_with_do(self):
        engine = self.make_engine()
        self.force_piece(engine, 0, 1, 3, 0)
        self.force_piece(engine, 1, 1, 4, 0)
        result = engine.classify_sticks((0, 1, 0, 0))
        engine.phase = "move"
        engine.pending_result = result
        option = next(o for o in engine.legal_moves_for(0, result) if o.from_node == 3)
        outcome = engine.complete_move(option)
        self.assertEqual(engine.crew(1, 1).state, CrewState.WAITING)
        self.assertTrue(outcome.extra_throw)
        self.assertEqual(engine.current_team.team_id, 0)

    def test_yut_capture_gives_only_normal_yut_extra(self):
        engine = self.make_engine()
        self.force_piece(engine, 0, 1, 1, 0)
        self.force_piece(engine, 1, 1, 5, 0)
        result = engine.classify_sticks((1, 1, 1, 1))
        engine.phase = "move"
        engine.pending_result = result
        option = next(o for o in engine.legal_moves_for(0, result) if o.from_node == 1)
        outcome = engine.complete_move(option)
        self.assertTrue(outcome.extra_throw)
        self.assertEqual(engine.crew(1, 1).state, CrewState.WAITING)

    def test_backdo_node1_return(self):
        engine = self.make_engine("return_to_waiting")
        self.force_piece(engine, 0, 1, 1, 0)
        result = engine.classify_sticks((1, 0, 0, 0))
        engine.phase = "move"
        engine.pending_result = result
        option = engine.legal_moves_for(0, result)[0]
        engine.complete_move(option)
        self.assertEqual(engine.crew(0, 1).state, CrewState.WAITING)

    def test_backdo_node1_jump(self):
        engine = self.make_engine("jump_to_20")
        self.force_piece(engine, 0, 1, 1, 0)
        result = engine.classify_sticks((1, 0, 0, 0))
        options = engine.legal_moves_for(0, result)
        option = next(o for o in options if o.leader_id == 1)
        self.assertEqual(option.to_node, 20)

    def test_backdo_without_board_is_nak(self):
        engine = self.make_engine()
        result, options = engine.throw_yut((1, 0, 0, 0))
        self.assertEqual(result.key, "backdo")
        self.assertEqual(options, [])
        self.assertEqual(engine.current_team.team_id, 1)
        self.assertEqual(engine.phase, "throw")


if __name__ == "__main__":
    unittest.main()
