from __future__ import annotations

import unittest

from devflow.lifecycle import parse_snapshot_section


class SnapshotTests(unittest.TestCase):
    def test_structured_snapshot_is_parsed(self):
        body = (
            "# Issue\n\n"
            "## Current snapshot\n\n"
            "Completed: checkpoint, manifest validation\n"
            "Remaining: resume discovery, handoff\n"
            "Next: implement read-only resume\n"
            "Branch: devflow/4-task\n"
        )
        parsed = parse_snapshot_section(body)
        self.assertEqual(parsed["completed"], ["checkpoint", "manifest validation"])
        self.assertEqual(parsed["remaining"], ["resume discovery", "handoff"])
        self.assertEqual(parsed["next"], "implement read-only resume")
        self.assertEqual(parsed["branch"], "devflow/4-task")

    def test_opaque_prose_is_not_invented(self):
        body = "# Issue\n\n## Current snapshot\n\nWe are still working on it.\n"
        self.assertIsNone(parse_snapshot_section(body))

    def test_duplicate_snapshot_is_ambiguous(self):
        body = (
            "## Current snapshot\nCompleted: a\n\n"
            "## Current snapshot\nCompleted: b\n"
        )
        self.assertIsNone(parse_snapshot_section(body))

    def test_heading_inside_fence_is_ignored(self):
        body = (
            "## Current snapshot\n\n"
            "Completed: a\n"
            "```\n"
            "## Not a heading\n"
            "```\n"
            "Remaining: b\n"
        )
        parsed = parse_snapshot_section(body)
        self.assertEqual(parsed["completed"], ["a"])
        self.assertEqual(parsed["remaining"], ["b"])


if __name__ == "__main__":
    unittest.main()
