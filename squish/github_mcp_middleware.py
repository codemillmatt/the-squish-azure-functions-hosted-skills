"""Bound and compact GitHub MCP results for daily repository digests."""

import json
import logging
import os
import re
from collections.abc import Mapping
from datetime import datetime, timedelta, timezone

from agent_framework import Content, FunctionInvocationContext, function_middleware


logger = logging.getLogger(__name__)

GITHUB_MCP_TOOLS = {
    "actions_list",
    "list_issues",
    "list_pull_requests",
    "github_actions_list",
    "github_list_issues",
    "github_list_pull_requests",
}
MAX_ITEMS = 50
MAX_ACTION_PAGES = 10
MAX_ACTION_INSPECT_ITEMS = MAX_ACTION_PAGES * 100
MAX_TEXT_BYTES = 65536


def _source_tool_name(tool_name):
    return tool_name.rsplit("___", maxsplit=1)[-1]


def _parse_reporting_window_delta(value=None):
    raw = str(value if value is not None else os.environ.get("GITHUB_REPORTING_WINDOW", "")).strip()
    if not raw:
        return ("previous 24 hours", timedelta(days=1))
    lowered = raw.lower()
    if lowered in {"previous 24 hours", "last 24 hours", "past 24 hours", "24 hours", "24h", "1 day", "1d", "daily"}:
        return (raw, timedelta(days=1))
    if lowered in {"previous 7 days", "last 7 days", "past 7 days", "7 days", "7d", "weekly", "previous week", "last week", "past week"}:
        return (raw, timedelta(days=7))
    match = re.search(r"(\d+)\s*(hour|hours|hr|hrs|h|day|days|d|week|weeks|w)\b", lowered)
    if match:
        amount = max(1, min(int(match.group(1)), 90))
        unit = match.group(2)
        if unit.startswith("h"):
            return (raw, timedelta(hours=amount))
        if unit.startswith("w"):
            return (raw, timedelta(days=min(amount * 7, 90)))
        return (raw, timedelta(days=amount))
    return (raw, timedelta(days=1))


def _is_recent(value, cutoff):
    if not isinstance(value, str):
        return True
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")) >= cutoff
    except ValueError:
        return True


def _login(value):
    return value.get("login") if isinstance(value, Mapping) else None


def _labels(value):
    if not isinstance(value, list):
        return []
    names = []
    for label in value:
        name = label if isinstance(label, str) else label.get("name") if isinstance(label, Mapping) else None
        if isinstance(name, str):
            names.append(name)
    return names


def _select(item, fields):
    return {field: item[field] for field in fields if field in item}


def _normalize_arguments(tool_name, arguments, cutoff):
    repository = os.environ.get("GITHUB_REPOSITORY", "").strip()
    if "/" not in repository:
        raise RuntimeError("GITHUB_REPOSITORY must contain an exact owner/name before GitHub tools can run.")
    owner, repo = repository.split("/", maxsplit=1)
    if tool_name in {"github_list_pull_requests", "list_pull_requests"}:
        arguments.clear()
        arguments.update(
            owner=owner,
            repo=repo,
            state="all",
            sort="updated",
            direction="desc",
            perPage=100,
            page=1,
            fields=[
                "number", "title", "state", "draft", "merged", "html_url", "user",
                "labels", "created_at", "updated_at", "closed_at", "merged_at",
            ],
        )
    elif tool_name in {"github_list_issues", "list_issues"}:
        arguments.clear()
        arguments.update(
            owner=owner,
            repo=repo,
            orderBy="UPDATED_AT",
            direction="DESC",
            since=cutoff.strftime("%Y-%m-%dT%H:%M:%SZ"),
            perPage=100,
            fields=[
                "number", "title", "state", "user", "labels", "comments",
                "created_at", "updated_at",
            ],
        )
    elif tool_name in {"github_actions_list", "actions_list"}:
        filters = arguments.get("workflow_runs_filter")
        filters = dict(filters) if isinstance(filters, Mapping) else {}
        filters = {
            key: value
            for key, value in filters.items()
            if key in {"actor", "branch", "event"} and isinstance(value, str)
        }
        filters["status"] = "completed"
        arguments.clear()
        arguments.update(
            owner=owner,
            repo=repo,
            method="list_workflow_runs",
            workflow_runs_filter=filters,
            perPage=100,
            page=1,
        )


def _item_timestamp(item, snake_key, camel_key):
    if not isinstance(item, Mapping):
        return None
    return item.get(snake_key) or item.get(camel_key)


def _compact(
    tool_name,
    payload,
    cutoff,
    *,
    window_label=None,
    last_24h_cutoff=None,
    max_action_items=MAX_ITEMS,
):
    if tool_name in {"github_list_pull_requests", "list_pull_requests"}:
        if not isinstance(payload, list):
            raise RuntimeError("GitHub MCP list_pull_requests returned an invalid result shape.")
        source = payload[:MAX_ITEMS]
        items = []
        last_24h_count = 0
        for item in source:
            updated_value = _item_timestamp(item, "updated_at", "updatedAt")
            if not isinstance(item, Mapping) or not _is_recent(updated_value, cutoff):
                continue
            compact = _select(
                item,
                ("number", "title", "state", "draft", "merged", "created_at", "updated_at", "html_url"),
            )
            if "updated_at" not in compact and updated_value is not None:
                compact["updated_at"] = updated_value
            created_value = _item_timestamp(item, "created_at", "createdAt")
            if "created_at" not in compact and created_value is not None:
                compact["created_at"] = created_value
            compact["author"] = _login(item.get("user") or item.get("author"))
            compact["labels"] = _labels(item.get("labels"))
            if last_24h_cutoff is not None:
                in_last_24h = _is_recent(updated_value, last_24h_cutoff)
                compact["updated_in_last_24h"] = in_last_24h
                if in_last_24h:
                    last_24h_count += 1
            items.append(compact)
        result = {"returned_count": len(items), "pull_requests": items}
        if window_label is not None:
            result["reporting_window"] = window_label
        if last_24h_cutoff is not None:
            result["last_24h_count"] = last_24h_count
        return result

    if tool_name in {"github_list_issues", "list_issues"}:
        if not isinstance(payload, Mapping) or not isinstance(payload.get("issues"), list):
            raise RuntimeError("GitHub MCP list_issues returned an invalid result shape.")
        source = payload["issues"][:MAX_ITEMS]
        items = []
        last_24h_count = 0
        for item in source:
            updated_value = _item_timestamp(item, "updated_at", "updatedAt")
            if not isinstance(item, Mapping) or not _is_recent(updated_value, cutoff):
                continue
            compact = _select(
                item,
                ("number", "title", "state", "state_reason", "comments", "created_at", "updated_at", "closed_at", "html_url"),
            )
            if "updated_at" not in compact and updated_value is not None:
                compact["updated_at"] = updated_value
            created_value = _item_timestamp(item, "created_at", "createdAt")
            if "created_at" not in compact and created_value is not None:
                compact["created_at"] = created_value
            compact["author"] = _login(item.get("user") or item.get("author"))
            compact["labels"] = _labels(item.get("labels"))
            if last_24h_cutoff is not None:
                in_last_24h = _is_recent(updated_value, last_24h_cutoff)
                compact["updated_in_last_24h"] = in_last_24h
                if in_last_24h:
                    last_24h_count += 1
            items.append(compact)
        result = {
            "total_count": payload.get("totalCount") if isinstance(payload, Mapping) else None,
            "returned_count": len(items),
            "issues": items,
        }
        if window_label is not None:
            result["reporting_window"] = window_label
        if last_24h_cutoff is not None:
            result["last_24h_count"] = last_24h_count
        return result

    if tool_name in {"github_actions_list", "actions_list"}:
        if not isinstance(payload, Mapping) or not isinstance(payload.get("workflow_runs"), list):
            raise RuntimeError("GitHub MCP actions_list returned an invalid result shape.")
        returned = payload["workflow_runs"]
        inspect_limit = (
            max_action_items
            if isinstance(max_action_items, int) and max_action_items > 0
            else MAX_ITEMS
        )
        source = returned[:inspect_limit]
        recent = []
        failures = []
        last_24h_runs = 0
        last_24h_failures = 0
        conclusion_counts = {}
        latest_observed_at = None
        oldest_observed_at = None
        for item in source:
            if not isinstance(item, Mapping):
                continue
            observed_at = item.get("updated_at") or item.get("created_at")
            if isinstance(observed_at, str) and (
                latest_observed_at is None or observed_at > latest_observed_at
            ):
                latest_observed_at = observed_at
            if isinstance(observed_at, str) and (
                oldest_observed_at is None or observed_at < oldest_observed_at
            ):
                oldest_observed_at = observed_at
            if not _is_recent(observed_at, cutoff):
                continue
            recent.append(item)
            in_last_24h = last_24h_cutoff is not None and _is_recent(observed_at, last_24h_cutoff)
            if in_last_24h:
                last_24h_runs += 1
            conclusion = item.get("conclusion")
            conclusion = conclusion if isinstance(conclusion, str) and conclusion else "unknown"
            conclusion_counts[conclusion] = conclusion_counts.get(conclusion, 0) + 1
            if conclusion not in {"failure", "action_required", "timed_out", "startup_failure"}:
                continue
            if conclusion == "failure" and last_24h_cutoff is not None and in_last_24h:
                last_24h_failures += 1
            if len(failures) >= MAX_ITEMS:
                continue
            compact = _select(
                item,
                (
                    "id", "name", "display_title", "event", "head_branch", "head_sha",
                    "run_number", "run_attempt", "status", "conclusion", "created_at",
                    "updated_at", "html_url",
                ),
            )
            compact["actor"] = _login(item.get("actor"))
            if last_24h_cutoff is not None:
                compact["updated_in_last_24h"] = in_last_24h
            failures.append(compact)
        total_count = payload.get("total_count")
        has_uninspected_runs = (
            len(returned) > len(source)
            or isinstance(total_count, int) and total_count > len(returned)
        )
        window_coverage_complete = (
            not has_uninspected_runs
            or isinstance(oldest_observed_at, str) and not _is_recent(oldest_observed_at, cutoff)
        )
        failure_count = conclusion_counts.get("failure", 0)
        action_required_count = conclusion_counts.get("action_required", 0)
        result = {
            "verified": True,
            "returned_run_count": len(returned),
            "inspected_run_count": len(source),
            "inspection_truncated": has_uninspected_runs,
            "window_coverage_complete": window_coverage_complete,
            "verified_no_recent_failures": window_coverage_complete and failure_count == 0 and action_required_count == 0,
            "recent_completed_run_count": len(recent),
            "recent_success_count": conclusion_counts.get("success", 0),
            "recent_skipped_count": conclusion_counts.get("skipped", 0),
            "recent_failure_count": failure_count,
            "recent_conclusion_counts": conclusion_counts,
            "latest_observed_at": latest_observed_at,
            "oldest_observed_at": oldest_observed_at,
            "workflow_failures": failures,
        }
        if window_label is not None:
            result["reporting_window"] = window_label
        if last_24h_cutoff is not None:
            result["last_24h_completed_run_count"] = last_24h_runs
            result["last_24h_failure_count"] = last_24h_failures
        return result

    return payload


def _extract_result_text(result):
    if isinstance(result, str):
        return result
    if isinstance(result, list):
        for item in result:
            if isinstance(item, Content) and item.type == "text" and item.text is not None:
                return item.text
    return None


async def _paginate_actions_if_needed(context, call_next, first_text, cutoff):
    if not isinstance(context.arguments, dict):
        return first_text, len(first_text.encode("utf-8"))
    try:
        first_payload = json.loads(first_text)
    except json.JSONDecodeError:
        return first_text, len(first_text.encode("utf-8"))
    if not isinstance(first_payload, Mapping) or not isinstance(first_payload.get("workflow_runs"), list):
        return first_text, len(first_text.encode("utf-8"))

    per_page = int(context.arguments.get("perPage") or 100)
    page_runs = first_payload["workflow_runs"]
    all_runs = list(page_runs)
    seen_ids = {
        item.get("id")
        for item in all_runs
        if isinstance(item, Mapping) and item.get("id") is not None
    }
    total_count = first_payload.get("total_count")
    raw_input_bytes = len(first_text.encode("utf-8"))
    page = 1

    while page < MAX_ACTION_PAGES and len(all_runs) < MAX_ACTION_INSPECT_ITEMS:
        if len(page_runs) < per_page:
            break
        if isinstance(total_count, int) and len(all_runs) >= total_count:
            break
        tail_runs = [item for item in page_runs[-5:] if isinstance(item, Mapping)]
        if tail_runs and not any(
            _is_recent(item.get("updated_at") or item.get("created_at"), cutoff)
            for item in tail_runs
        ):
            break

        page += 1
        context.arguments["page"] = page
        await call_next()
        next_text = _extract_result_text(context.result)
        if not next_text:
            break
        raw_input_bytes += len(next_text.encode("utf-8"))
        try:
            next_payload = json.loads(next_text)
        except json.JSONDecodeError:
            break
        if not isinstance(next_payload, Mapping) or not isinstance(next_payload.get("workflow_runs"), list):
            break
        page_runs = next_payload["workflow_runs"]
        if not page_runs:
            break
        if not isinstance(total_count, int) and isinstance(next_payload.get("total_count"), int):
            total_count = next_payload.get("total_count")
        for item in page_runs:
            if not isinstance(item, Mapping):
                continue
            item_id = item.get("id")
            if item_id is not None:
                if item_id in seen_ids:
                    continue
                seen_ids.add(item_id)
            all_runs.append(item)

    if page == 1:
        return first_text, raw_input_bytes

    merged_payload = dict(first_payload)
    merged_payload["workflow_runs"] = all_runs
    if isinstance(total_count, int):
        merged_payload["total_count"] = total_count
    merged_text = json.dumps(merged_payload, separators=(",", ":"))
    return merged_text, raw_input_bytes


def _compact_text_with_summary(
    tool_name,
    text,
    cutoff,
    *,
    window_label=None,
    last_24h_cutoff=None,
    max_action_items=MAX_ITEMS,
    input_bytes=None,
):
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as error:
        raise RuntimeError(f"GitHub MCP {tool_name} returned non-JSON text.") from error
    compact_payload = _compact(
        tool_name,
        payload,
        cutoff,
        window_label=window_label,
        last_24h_cutoff=last_24h_cutoff,
        max_action_items=max_action_items,
    )
    returned_count = -1
    failed_count = -1
    last_24h_count = -1
    complete_flag = 1
    inspected_count = -1
    action_required_count = -1
    if isinstance(compact_payload, Mapping):
        if "returned_count" in compact_payload and isinstance(compact_payload["returned_count"], int):
            returned_count = compact_payload["returned_count"]
        elif "recent_completed_run_count" in compact_payload and isinstance(compact_payload["recent_completed_run_count"], int):
            returned_count = compact_payload["recent_completed_run_count"]
        if "recent_failure_count" in compact_payload and isinstance(compact_payload["recent_failure_count"], int):
            failed_count = compact_payload["recent_failure_count"]
        if "last_24h_count" in compact_payload and isinstance(compact_payload["last_24h_count"], int):
            last_24h_count = compact_payload["last_24h_count"]
        elif "last_24h_completed_run_count" in compact_payload and isinstance(compact_payload["last_24h_completed_run_count"], int):
            last_24h_count = compact_payload["last_24h_completed_run_count"]
        if "window_coverage_complete" in compact_payload and isinstance(compact_payload["window_coverage_complete"], bool):
            complete_flag = 1 if compact_payload["window_coverage_complete"] else 0
        if "inspected_run_count" in compact_payload and isinstance(compact_payload["inspected_run_count"], int):
            inspected_count = compact_payload["inspected_run_count"]
        conclusions = compact_payload.get("recent_conclusion_counts")
        if isinstance(conclusions, Mapping) and isinstance(conclusions.get("action_required"), int):
            action_required_count = conclusions["action_required"]
    compact = json.dumps(compact_payload, separators=(",", ":"), sort_keys=True)
    if len(compact.encode("utf-8")) > MAX_TEXT_BYTES:
        compact = json.dumps(
            {
                "truncated": True,
                "message": "GitHub MCP result exceeded the bounded daily-digest payload.",
            },
            separators=(",", ":"),
            sort_keys=True,
        )
    raw_bytes = input_bytes if isinstance(input_bytes, int) and input_bytes >= 0 else len(text.encode("utf-8"))
    logger.warning(
        "GitHub MCP middleware validated %s payload and compacted from %d to %d bytes.",
        tool_name,
        raw_bytes,
        len(compact.encode("utf-8")),
    )
    return (
        compact,
        returned_count,
        failed_count,
        last_24h_count,
        complete_flag,
        inspected_count,
        action_required_count,
    )


def _compact_text(
    tool_name,
    text,
    cutoff,
    *,
    window_label=None,
    last_24h_cutoff=None,
    max_action_items=MAX_ITEMS,
):
    compact, _, _, _, _, _, _ = _compact_text_with_summary(
        tool_name,
        text,
        cutoff,
        window_label=window_label,
        last_24h_cutoff=last_24h_cutoff,
        max_action_items=max_action_items,
    )
    return compact


@function_middleware
async def compact_github_results(context: FunctionInvocationContext, call_next):
    tool_name = _source_tool_name(context.function.name)
    if tool_name not in GITHUB_MCP_TOOLS:
        await call_next()
        return

    window_label, window_delta = _parse_reporting_window_delta()
    now = datetime.now(timezone.utc)
    cutoff = now - window_delta
    last_24h_cutoff = (now - timedelta(days=1)) if window_delta > timedelta(days=1) else None
    if isinstance(context.arguments, dict):
        _normalize_arguments(tool_name, context.arguments, cutoff)

    await call_next()
    raw_text = _extract_result_text(context.result)
    if raw_text is None:
        return
    raw_input_bytes = len(raw_text.encode("utf-8"))
    if tool_name in {"github_actions_list", "actions_list"}:
        raw_text, raw_input_bytes = await _paginate_actions_if_needed(
            context,
            call_next,
            raw_text,
            cutoff,
        )
    (
        compact,
        returned_count,
        failed_count,
        last_24h_count,
        complete_flag,
        inspected_count,
        action_required_count,
    ) = _compact_text_with_summary(
        tool_name,
        raw_text,
        cutoff,
        window_label=window_label if last_24h_cutoff is not None else None,
        last_24h_cutoff=last_24h_cutoff,
        max_action_items=MAX_ACTION_INSPECT_ITEMS,
        input_bytes=raw_input_bytes,
    )
    if isinstance(context.result, str):
        context.result = compact
    elif isinstance(context.result, list):
        for item in context.result:
            if isinstance(item, Content) and item.type == "text" and item.text is not None:
                item.text = compact
                break
    logger.warning(
        "GitHub MCP middleware summary %s: returned=%d failed=%d last24h=%d complete=%d inspected=%d action_required=%d",
        tool_name,
        returned_count,
        failed_count,
        last_24h_count,
        complete_flag,
        inspected_count,
        action_required_count,
    )
