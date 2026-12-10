import json

from eval_transcript import cited_paths, missing_citations, parse_stream

ROOT = r"C:\runs\product-os-t1-r1"


def event(**kw):
    return json.dumps(kw)


def tool(name, **inp):
    return event(type="assistant", message={"content": [{"type": "tool_use", "name": name, "input": inp}]})


def result(**kw):
    base = {"type": "result", "subtype": "success", "is_error": False, "duration_ms": 4200,
            "num_turns": 3, "total_cost_usd": 0.12, "result": "> 92%\n\nSources: reference/metrics.md",
            "usage": {"input_tokens": 10, "cache_creation_input_tokens": 1000,
                      "cache_read_input_tokens": 5000, "output_tokens": 300}}
    base.update(kw)
    return event(**base)


def test_counts_distinct_files_read_relative_to_root():
    lines = [
        event(type="system", subtype="init"),
        tool("Read", file_path=ROOT + r"\reference\metrics.md"),
        tool("Read", file_path=ROOT + r"\reference\metrics.md", offset=10),
        tool("Read", file_path=ROOT.lower() + r"\CLAUDE.md"),
        tool("Grep", pattern="ESR"),
        tool("Glob", pattern="**/*.md"),
        result(),
    ]
    run = parse_stream(lines, ROOT)
    assert run.files_read == ["CLAUDE.md", "reference/metrics.md"]
    assert run.tool_calls == {"Read": 3, "Grep": 1, "Glob": 1}


def test_reads_totals_and_answer_from_result_event():
    run = parse_stream([result()], ROOT)
    assert run.context_tokens == 6010
    assert run.output_tokens == 300
    assert run.cost_usd == 0.12
    assert run.duration_ms == 4200
    assert run.turns == 3
    assert run.answer.startswith("> 92%")
    assert run.error is None


def test_missing_result_is_an_error():
    run = parse_stream([tool("Read", file_path=ROOT + r"\a.md")], ROOT)
    assert run.error == "no result event"
    assert run.files_read == ["a.md"]


def test_file_outside_root_keeps_absolute_path():
    run = parse_stream([tool("Read", file_path=r"C:\elsewhere\x.md"), result()], ROOT)
    assert run.files_read == ["C:/elsewhere/x.md"]


def test_cited_paths_come_from_the_final_sources_section():
    answer = (
        "The target is > 92% (see reference/old.md in passing).\n\n"
        "**Sources:**\n"
        "- `reference/metrics.md`\n"
        "- ./product-development/product/PRDs/ai-gen-v3-prd.md (Problem section)\n"
        "- product-development/product/customers/accounts/acme-corp/\n"
        "- reference/metrics.md\n"
    )
    assert cited_paths(answer) == [
        "reference/metrics.md",
        "product-development/product/PRDs/ai-gen-v3-prd.md",
        "product-development/product/customers/accounts/acme-corp/",
    ]


def test_no_sources_section_means_no_citations():
    assert cited_paths("The target is > 92%, per reference/metrics.md.") == []


def test_missing_citations_accepts_exact_suffix_and_folder_matches():
    manifest = {"reference/metrics.md", "product-development/product/PRDs/team-workspaces-prd.md",
                "product-development/product/customers/accounts/acme-corp/account-context.md"}
    cited = ["reference/metrics.md", "PRDs/team-workspaces-prd.md",
             "product-development/product/customers/accounts/acme-corp/", "reference/segments.md"]
    assert missing_citations(cited, manifest) == ["reference/segments.md"]


def tool_result(text, is_error=True):
    return event(type="user", message={"content": [
        {"type": "tool_result", "tool_use_id": "t1", "is_error": is_error, "content": text}]})


def test_counts_graph_calls_from_mcp_tools_and_graphify_bash():
    lines = [
        tool("mcp__graphify__query_graph", question="x"),
        tool("mcp__graphify__get_node", id="y"),
        tool("Bash", command='graphify query "what is esr"'),
        tool("Bash", command="  graphify explain esr"),
        tool("Bash", command="ls"),
        tool("Grep", pattern="ESR"),
        result(),
    ]
    run = parse_stream(lines, ROOT)
    assert run.graph_calls == 4
    assert run.tool_calls["Bash"] == 3


def test_no_graph_calls_by_default():
    assert parse_stream([tool("Read", file_path=ROOT + r"\a.md"), result()], ROOT).graph_calls == 0


def test_counts_denied_tool_calls():
    lines = [
        tool("Bash", command="ls"),
        tool_result("Claude requested permissions to use Bash, but you haven't granted it yet."),
        tool("Read", file_path=ROOT + r"\a.md"),
        tool_result("file contents", is_error=False),
        tool("Bash", command="cat x"),
        tool_result("Permission to use Bash with command cat x has been denied."),
        result(),
    ]
    assert parse_stream(lines, ROOT).denied_calls == 2


def test_ordinary_tool_errors_are_not_denials():
    lines = [tool("Read", file_path=ROOT + r"\nope.md"),
             tool_result("File does not exist."), result()]
    assert parse_stream(lines, ROOT).denied_calls == 0


def test_denied_calls_falls_back_to_result_permission_denials():
    denials = [{"tool_name": "Bash", "tool_use_id": "t1", "tool_input": {"command": "ls"}}]
    assert parse_stream([result(permission_denials=denials)], ROOT).denied_calls == 1
