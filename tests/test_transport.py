from __future__ import annotations

import unittest

from devflow.errors import (
    AUTH_MISSING,
    NOT_FOUND,
    OFFLINE,
    PARSE_ERROR,
    PERMISSION_DENIED,
    RATE_LIMITED,
    READ_ONLY_VIOLATION,
    TEMPORARILY_UNAVAILABLE,
    DevflowError,
)
from devflow.transport import GhTransport, build_graphql_args, paginate_pages, parse_auth_status
from tests.support import fixture_text


class PaginationTests(unittest.TestCase):
    def test_stops_on_short_page(self):
        pages = {1: [1, 2], 2: []}
        result = paginate_pages(lambda page, size: pages.get(page, []), max_pages=10, per_page=2)
        self.assertEqual(result.items, [1, 2])
        self.assertEqual(result.pages, 2)
        self.assertTrue(result.complete)
        self.assertFalse(result.truncated)

    def test_truncates_at_bound(self):
        result = paginate_pages(lambda page, size: [page, page], max_pages=1, per_page=2)
        self.assertEqual(result.items, [1, 1])
        self.assertFalse(result.complete)
        self.assertTrue(result.truncated)

    def test_rejects_invalid_page_size(self):
        with self.assertRaises(ValueError):
            paginate_pages(lambda page, size: [], max_pages=1, per_page=0)


class AuthParsingTests(unittest.TestCase):
    def test_parse_oauth_status(self):
        evidence = parse_auth_status(fixture_text("github/auth_status.txt"))
        self.assertEqual(evidence.method, "oauth")
        self.assertEqual(evidence.actor, "octocat")
        self.assertEqual(evidence.scopes, ["repo", "read:org"])


class FailureClassificationTests(unittest.TestCase):
    def test_auth_failure(self):
        self.assertEqual(GhTransport.__module__, "devflow.transport")
        from devflow.transport import classify_failure

        self.assertEqual(classify_failure("HTTP 401").code, AUTH_MISSING)
        self.assertEqual(classify_failure("HTTP 403").code, PERMISSION_DENIED)
        self.assertEqual(classify_failure("HTTP 404").code, NOT_FOUND)
        self.assertEqual(classify_failure("HTTP 429").code, RATE_LIMITED)
        self.assertEqual(classify_failure("HTTP 503").code, TEMPORARILY_UNAVAILABLE)
        self.assertEqual(classify_failure("could not resolve host: github.com").code, OFFLINE)

    def test_rate_limit_is_not_permission(self):
        from devflow.transport import classify_failure

        self.assertEqual(classify_failure("HTTP 403 rate limit exceeded").code, RATE_LIMITED)


class ReadOnlyGuardTests(unittest.TestCase):
    def test_arbitrary_graphql_documents_are_refused_before_subprocess(self):
        transport = GhTransport(binary="/definitely/not/gh")
        documents = [
            "mutation { updateIssue(input: {}) { clientMutationId } }",
            "// comment\nquery { viewer { login } }",
            "query { viewer { login } }",
            "subscription { viewer { login } }",
            "{ viewer { login } }",
        ]
        for document in documents:
            with self.subTest(document=document):
                with self.assertRaises(DevflowError) as ctx:
                    build_graphql_args("gh", document, {})
                self.assertEqual(ctx.exception.code, READ_ONLY_VIOLATION)


    def test_integer_graphql_variables_use_typed_flag(self):
        args = build_graphql_args(
            "gh",
            "issue_closing_prs",
            {"owner": "owner", "name": "repo", "number": 2},
        )
        self.assertIn("-f", args)
        self.assertIn("owner=owner", args)
        number_index = args.index("number=2")
        self.assertEqual(args[number_index - 1], "-F")

    def test_only_allowlisted_operations_exist(self):
        from devflow.transport import GRAPHQL_QUERIES

        self.assertEqual(
            set(GRAPHQL_QUERIES),
            {"issue_fields", "projects", "repository_node", "issue_node", "issue_closing_prs", "pull_request_review_decision", "issue_duplicate_of"},
        )

    def test_public_arbitrary_graphql_entry_is_removed(self):
        self.assertFalse(hasattr(GhTransport, "graphql_operation"))

    def test_graphql_variable_contract_rejects_extra_fields(self):
        with self.assertRaises(DevflowError) as ctx:
            build_graphql_args("gh", "issue_fields", {"owner": "owner", "name": "repo", "query": "mutation {}"})
        self.assertEqual(ctx.exception.code, READ_ONLY_VIOLATION)

    def test_graphql_variable_contract_rejects_missing_fields(self):
        with self.assertRaises(DevflowError) as ctx:
            build_graphql_args("gh", "issue_closing_prs", {"owner": "owner", "name": "repo"})
        self.assertEqual(ctx.exception.code, READ_ONLY_VIOLATION)

    def test_graphql_variable_contract_rejects_wrong_types(self):
        with self.assertRaises(DevflowError):
            build_graphql_args("gh", "issue_closing_prs", {"owner": "owner", "name": "repo", "number": "2"})
        with self.assertRaises(DevflowError):
            build_graphql_args("gh", "issue_fields", {"owner": 1, "name": "repo"})
        with self.assertRaises(DevflowError):
            build_graphql_args("gh", "issue_closing_prs", {"owner": "owner", "name": "repo", "number": True})

    def test_rest_path_validation(self):
        transport = GhTransport(binary="/definitely/not/gh")
        with self.assertRaises(DevflowError) as ctx:
            transport.rest_get("repos/owner/repo")
        self.assertEqual(ctx.exception.code, PARSE_ERROR)


if __name__ == "__main__":
    unittest.main()
