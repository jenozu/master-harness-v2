from support import Case, agent, command

from harness.util import ConfigError


class Scheduling(Case):
    def test_dependency_waits_for_required_state_and_stacks_candidates(self):
        h = self.project([agent("A", ["a.txt"], ["a"]),
                          agent("B", ["b.txt"], ["ab"], depends_on=[{"task": "A", "kind": "accepted"}])],
                         {"a": command("a.txt"), "ab": command("a.txt", "b.txt")})
        self.assertEqual(h.states(), {"A": "READY", "B": "PLANNED"})
        self.implement(h, "A", "one", {"a.txt": "a\n"})
        self.assertEqual(h.states(), {"A": "AWAITING_VERIFICATION", "B": "PLANNED"})
        self.assertEqual(h.verify("A"), "PASSED")
        self.assertEqual(h.states(), {"A": "COMPLETED", "B": "READY"})
        # B's worktree contains A's unmerged candidate; main is untouched.
        self.implement(h, "B", "two", {"b.txt": "b\n"})
        self.assertEqual(h.verify("B"), "PASSED")
        self.assertFalse((self.root / "a.txt").exists())

    def test_independent_tasks_are_assigned_concurrently(self):
        h = self.project([agent("A", ["a.txt"], ["a"]), agent("B", ["b.txt"], ["b"])],
                         {"a": command("a.txt"), "b": command("b.txt")})
        summary, mock = self.schedule(h, manual_only=True)
        live = h.store.all("SELECT task_id FROM claims WHERE status='active'")
        self.assertEqual(sorted(c["task_id"] for c in live), ["A", "B"])
        self.assertEqual(summary["outcome"], "blocked")

    def test_cycles_missing_dependencies_and_bad_references_rejected(self):
        for tasks, message in [
            ([agent("A", ["a"], ["a"], depends_on=["B"]), agent("B", ["b"], ["a"], depends_on=["A"])], "cycle"),
            ([agent("A", ["a"], ["a"], depends_on=["Z"])], "missing dependency"),
            ([agent("A", ["a"], ["nope"])], "unknown command"),
            ([agent("A", ["../a"], ["a"])], "repo-relative"),
        ]:
            with self.subTest(message):
                self.root = self.tmp / message.replace(" ", "-")
                with self.assertRaisesRegex(ConfigError, message):
                    self.project(tasks, {"a": command("README.md")})

    def test_blocked_workstream_does_not_stop_others_and_nothing_accepts_early(self):
        h = self.project(
            [agent("A", ["a.txt"], ["a"]), agent("A2", ["a2.txt"], ["a"], depends_on=["A"]),
             agent("B", ["b.txt"], ["b"]), agent("B2", ["b2.txt"], ["b"], depends_on=["B"])],
            {"a": command("a.txt"), "b": command("b.txt")})
        summary, _ = self.schedule(h, {"A": [{"writes": {"a.txt": "BUG\n"}}]})
        self.assertEqual(h.states(), {"A": "BLOCKED", "A2": "PLANNED", "B": "COMPLETED", "B2": "COMPLETED"})
        self.assertEqual(summary["outcome"], "blocked")
        self.assertIn("retry limit", h.task("A")["note"])

    def test_pending_human_task_satisfies_no_dependency(self):
        h = self.project([{"id": "H", "phase": "1", "type": "HUMAN"},
                          agent("A", ["a.txt"], ["a"], depends_on=[{"task": "H", "kind": "implemented"}])],
                         {"a": command("README.md")})
        self.schedule(h)
        self.assertEqual(h.states(), {"H": "AWAITING_APPROVAL", "A": "PLANNED"})

    def test_phase_dependencies_order_whole_phases(self):
        h = self.project([agent("A", ["a.txt"], ["a"]), agent("B", ["b.txt"], ["a"], phase="2")],
                         {"a": command("README.md")},
                         phases=({"id": "1"}, {"id": "2", "depends_on": ["1"]}))
        self.assertEqual(h.states(), {"A": "READY", "B": "PLANNED"})
        summary, mock = self.schedule(h)
        self.assertEqual(summary["outcome"], "complete")
        self.assertEqual([c[0] for c in mock.calls], ["A", "B"])
