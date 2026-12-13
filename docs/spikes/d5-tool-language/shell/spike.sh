#!/usr/bin/env bash
# D5 throwaway spike: POSIX shell + jq implementation.
# This is experiment code, not the production devflow tool.
set -euo pipefail

usage() {
  echo "usage: spike.sh <config|capabilities|issue|writes> <fixture> [config]" >&2
  exit 2
}

[[ $# -ge 2 ]] || usage
command_name=$1
fixture=$2
config=${3:-}

case "$command_name" in
  config)
    jq -S '
      def nonempty_string: type == "string" and length > 0;
      def allowed: ["schema","repository","docs","classification","board","providers","lifecycle_authority"];
      . as $c |
      [
        (if ($c | has("schema") | not) then "missing schema"
         elif $c.schema != "devflow.project/v1" then "invalid schema: \($c.schema)"
         else empty end),
        (if ($c.repository | type) != "object" then "missing repository" else empty end),
        (if ($c.repository | type) == "object" and ($c.repository.id | nonempty_string | not) then "missing repository.id" else empty end),
        (if ($c.repository | type) == "object" and ($c.repository.full_name | nonempty_string | not) then "missing repository.full_name" else empty end),
        (if ($c.repository | type) == "object" and ($c.repository.integration_branch | nonempty_string | not) then "missing repository.integration_branch" else empty end),
        (if (["native_status","labels"] | index($c.lifecycle_authority)) == null then "invalid lifecycle_authority: \($c.lifecycle_authority)" else empty end),
        (if ($c.classification | type) != "object" then "missing classification"
         elif (["native_fields","labels"] | index($c.classification.mode)) == null then "invalid classification.mode: \($c.classification.mode)"
         else empty end),
        (if ($c.board | type) != "object" then "missing board"
         elif (["native","projects","compatible"] | index($c.board.tier)) == null then "invalid board.tier: \($c.board.tier)"
         else empty end)
      ] as $errors |
      [((($c | keys) - allowed)[]) | "unknown field: \(.)"] as $warnings |
      (if ($errors | length) == 0 then {
        schema: $c.schema,
        repository: {id: $c.repository.id, full_name: $c.repository.full_name, integration_branch: $c.repository.integration_branch},
        lifecycle_authority: $c.lifecycle_authority,
        classification: {mode: $c.classification.mode},
        board: {tier: $c.board.tier},
        providers: ($c.providers // {})
      } else null end) as $normalized |
      {valid: (($errors | length) == 0), errors: $errors, warnings: $warnings, normalized: $normalized}
    ' "$fixture"
    ;;
  capabilities)
    [[ -n "$config" ]] || usage
    jq -S -s '
      def state($f):
        ($f.state // "unknown") as $s |
        if (["supported","unsupported","unauthorized","unknown","temporarily_unavailable"] | index($s)) != null then $s else "unknown" end;
      .[0] as $caps | .[1] as $cfg |
      ($caps.features // {}) as $features |
      {
        planning_statuses: state($features.planning_statuses),
        issue_types: state($features.issue_types),
        issue_fields: state($features.issue_fields),
        sub_issues: state($features.sub_issues),
        dependencies: state($features.dependencies),
        projects: state($features.projects),
        repository_board: state($features.repository_board),
        labels: state($features.labels)
      } as $states |
      (if $cfg.lifecycle_authority == "labels" then $states.labels == "supported"
       else $states.planning_statuses == "supported" end) as $lifecycle_available |
      (if $states.repository_board == "supported" then true
       elif $states.repository_board == "unknown" then "unknown"
       else false end) as $board_available |
      (($features.repository_board.verified // false) | if . == true then true else false end) as $board_verified |
      (($caps.auth.scopes // []) | map("scope:\(.)")) as $scope_evidence |
      (if (($states.issue_fields == "unauthorized") or ($states.projects == "unauthorized")) then "partial"
       elif (($caps.auth.method // "unknown") == "unknown") then "unknown"
       else "granted" end) as $permission_state |
      [
        (if $states.issue_fields == "unauthorized" then "issue_fields unauthorized; configured classification mode is \($cfg.classification.mode); no automatic authority switch" else empty end),
        (if $states.dependencies == "temporarily_unavailable" then "dependencies temporarily_unavailable; no authority switch or local emulation" else empty end),
        (if $states.projects == "unauthorized" then "projects unauthorized; optional Projects disabled; native lifecycle continues" else empty end),
        (if $board_verified then empty else "repository_board unknown; board not verified" end),
        (if ($cfg.lifecycle_authority == "native_status" and ($lifecycle_available | not)) then "configured lifecycle authority native_status is unavailable; no automatic switch; explicit config/migration required" else empty end)
      ] as $warnings |
      {
        authority: {lifecycle: $cfg.lifecycle_authority, classification: $cfg.classification.mode, board_tier: $cfg.board.tier},
        authority_switch: false,
        board_levels: {
          lifecycle_available: $lifecycle_available,
          task_list_available: (($states.labels == "supported") or ($states.planning_statuses == "supported")),
          board_available: $board_available,
          board_verified: $board_verified
        },
        features: $states,
        permission: {
          auth_method: ($caps.auth.method // "unknown"),
          state: $permission_state,
          evidence: ($scope_evidence + ["issue_fields:\($states.issue_fields)", "projects:\($states.projects)", "dependencies:\($states.dependencies)"])
        },
        warnings: $warnings
      }
    ' "$fixture" "$config"
    ;;
  issue)
    [[ -n "$config" ]] || usage
    jq -S -s '
      def nonempty_string: type == "string" and length > 0;
      .[0] as $issue | .[1] as $cfg |
      ($issue.labels // []) as $labels |
      {
        "devflow:status/backlog": ["Backlog","backlog"],
        "devflow:status/todo": ["Todo","planned"],
        "devflow:status/in-progress": ["In progress","started"],
        "devflow:status/in-review": ["In review","started"],
        "devflow:status/done": ["Done","completed"],
        "devflow:status/not-planned": ["Not planned","not_planned"],
        "devflow:status/duplicate": ["Duplicate","duplicate"]
      } as $label_map |
      ($labels | map(select($label_map[.] != null)) | sort) as $lifecycle_labels |
      (if $cfg.lifecycle_authority == "labels" then
         (if ($lifecycle_labels | length) == 1 then
            {state: $label_map[$lifecycle_labels[0]][0], category: $label_map[$lifecycle_labels[0]][1], conflicts: [], warnings: []}
          elif ($lifecycle_labels | length) > 1 then
            {state: "unknown", category: "unknown",
             conflicts: ["multiple lifecycle labels: \($lifecycle_labels | map(split("/")[-1]) | join(", "))"],
             warnings: []}
          else
            {state: "unknown", category: "unknown", conflicts: [], warnings: ["no lifecycle label; lifecycle state unknown"]}
          end)
       else
         (if ($issue.status | type) == "object" and ($issue.status.name | nonempty_string) then
            {state: $issue.status.name, category: ($issue.status.category.key // "unknown"), conflicts: [], warnings: []}
          else
            {state: "unknown", category: "unknown", conflicts: [], warnings: ["native status missing; lifecycle state unknown"]}
          end)
       end) as $lifecycle |
      (if ($cfg.lifecycle_authority == "labels" and ($issue.status | type) == "object" and ($issue.status.name | nonempty_string))
       then ["native status present but labels authority configured; ignored"] else [] end) as $authority_warnings |
      (if ($issue.issue_type | type) == "object" and ($issue.issue_type.name | nonempty_string)
       then {value: $issue.issue_type.name, warnings: []}
       else {value: "unknown", warnings: ["native issue type missing"]} end) as $type |
      (if ($issue.issue_fields | type) == "array" then
         ([ $issue.issue_fields[] | select(.field == "Risk") | .value ][0]) as $risk |
         (if $risk == null then {value: "unknown", warnings: ["issue field Risk missing"]}
          else {value: $risk, warnings: []} end)
       else {value: "unknown", warnings: ["issue fields missing"]} end) as $risk |
      (if ($issue.dependencies | type) == "object" then
         {value: ($issue.dependencies.blocked_by // []), warnings: []}
       else {value: [], warnings: ["dependencies missing"]} end) as $deps |
      (if ($issue.sub_issues | type) == "object" then
         {total: ($issue.sub_issues.total // 0), completed: ($issue.sub_issues.completed // 0), warnings: []}
       else {total: 0, completed: 0, warnings: ["sub-issues missing"]} end) as $sub |
      (($issue.pagination.pages // []) as $pages |
        {pages_read: ($pages | length),
         items: ([$pages[] | (.comments // []) | length] | add // 0),
         complete: (($pages | length) > 0 and ($pages[-1].has_next == false))}) as $pagination |
      {
        number: $issue.number,
        lifecycle: {authority: $cfg.lifecycle_authority, state: $lifecycle.state, category: $lifecycle.category, conflicts: $lifecycle.conflicts},
        type: $type.value,
        risk: $risk.value,
        labels: $labels,
        blockers: $deps.value,
        sub_issues: {total: $sub.total, completed: $sub.completed},
        pagination: $pagination,
        warnings: ($lifecycle.warnings + $authority_warnings + $type.warnings + $risk.warnings + $deps.warnings + $sub.warnings)
      }
    ' "$fixture" "$config"
    ;;
  writes)
    jq -S '
      def classify_op:
        . as $op |
        ($op.response) as $response |
        (if (($op.parts | type) == "array" and ($op.parts | length) > 0) then
           ([$op.parts[] | classify_op]) as $results |
           (if (all($results[]; .outcome == "confirmed_success")) then "confirmed_success"
            elif (all($results[]; .outcome == "confirmed_failure")) then "confirmed_failure"
            else "partial_success" end)
         elif ($response | type) == "number" then
           (if ($response >= 200 and $response <= 299) then "confirmed_success"
            elif ($response >= 400 and $response <= 499) then "confirmed_failure"
            else "unknown" end)
         elif $op.request == "timeout" then
           (if ($op.post_read | type) == "object" then
              (if ($op.post_read | has("label_present")) then
                 (if $op.post_read.label_present then "confirmed_success" else "confirmed_failure" end)
               elif (($op.post_read.status // "") | length) > 0 then "confirmed_success"
               else "unknown" end)
            else "unknown" end)
         else "unknown" end) as $outcome |
        (if $outcome == "confirmed_success" then "none"
         elif $outcome == "partial_success" then "inspect_partial_write"
         elif $outcome == "unknown" then "query_remote_before_retry"
         elif $response == 403 then "request_authorization"
         else "none" end) as $action |
        {outcome: $outcome, action: $action, retry: false};
      (.operations // []) as $ops |
      [$ops[] | . as $op | (classify_op) as $r | {id: $op.id, kind: $op.kind, outcome: $r.outcome, action: $r.action, retry: $r.retry}] as $results |
      (reduce $results[] as $r ({confirmed_success: 0, confirmed_failure: 0, partial_success: 0, unknown: 0}; .[$r.outcome] += 1)) as $aggregate |
      [
        ($results[] as $r | $ops[] | select(.id == $r.id) |
          if $r.outcome == "unknown" and .kind == "create_issue" then "\($r.id) create result unknown; do not retry blindly"
          elif $r.outcome == "unknown" then "\($r.id) result unknown; query remote and permission evidence before retry"
          elif $r.outcome == "partial_success" then "\($r.id) partial success; inspect actual state before continuing"
          else empty end)
      ] as $warnings |
      {
        operations: $results,
        aggregate: $aggregate,
        blocking: (($aggregate.unknown > 0) or ($aggregate.partial_success > 0)),
        warnings: $warnings
      }
    ' "$fixture"
    ;;
  *)
    usage
    ;;
esac
