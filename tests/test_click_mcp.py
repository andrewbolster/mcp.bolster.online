"""Tests for the click_mcp introspection harness using the fake CLI fixture."""

import click
import pytest
from fastmcp import Client, FastMCP
from fastmcp.exceptions import ToolError
from fastmcp.exceptions import ValidationError as FastMCPValidationError
from pydantic import TypeAdapter, ValidationError

from click_mcp import register_click_commands
from tests.fixtures.fake_cli.cli import cli as fake_cli
from validation_middleware import ToolValidationErrorMiddleware, _pydantic_error


@pytest.fixture
def mcp():
    server = FastMCP(name="test")
    register_click_commands(server, fake_cli, prefix="fake")
    return server


@pytest.fixture
def mcp_with_validation_middleware():
    server = FastMCP(name="test", middleware=[ToolValidationErrorMiddleware()])
    register_click_commands(server, fake_cli, prefix="fake")
    return server


@pytest.fixture
def mcp_no_prefix():
    server = FastMCP(name="test")
    register_click_commands(server, fake_cli)
    return server


@pytest.mark.asyncio
async def test_registers_expected_tools(mcp):
    async with Client(mcp) as client:
        tools = await client.list_tools()
        names = {t.name for t in tools}
    assert names == {"fake_greet", "fake_data_fetch", "fake_data_summary"}


@pytest.mark.asyncio
async def test_registers_tools_without_prefix(mcp_no_prefix):
    async with Client(mcp_no_prefix) as client:
        tools = await client.list_tools()
        names = {t.name for t in tools}
    assert names == {"greet", "data_fetch", "data_summary"}


@pytest.mark.asyncio
async def test_tool_schema_required_param(mcp):
    async with Client(mcp) as client:
        tools = await client.list_tools()
        greet = next(t for t in tools if t.name == "fake_greet")
    schema = greet.inputSchema
    # name is required
    assert "name" in schema.get("required", [])
    # count and shout are optional (not in required)
    assert "count" not in schema.get("required", [])
    assert "shout" not in schema.get("required", [])


@pytest.mark.asyncio
async def test_tool_schema_types(mcp):
    async with Client(mcp) as client:
        tools = await client.list_tools()
        greet = next(t for t in tools if t.name == "fake_greet")
    props = greet.inputSchema["properties"]
    assert props["name"]["type"] == "string"
    # count is int | None → anyOf
    count_schema = props["count"]
    types = {s.get("type") for s in count_schema.get("anyOf", [])}
    assert "integer" in types


@pytest.mark.asyncio
async def test_tool_schema_bool_flag(mcp):
    async with Client(mcp) as client:
        tools = await client.list_tools()
        greet = next(t for t in tools if t.name == "fake_greet")
    props = greet.inputSchema["properties"]
    shout_schema = props["shout"]
    # bool | None
    types = {s.get("type") for s in shout_schema.get("anyOf", [])}
    assert "boolean" in types


@pytest.mark.asyncio
async def test_greet_required_param(mcp):
    async with Client(mcp) as client:
        result = await client.call_tool("fake_greet", {"name": "World"})
    assert result.content[0].text == "Hello, World!"


@pytest.mark.asyncio
async def test_greet_with_count(mcp):
    async with Client(mcp) as client:
        result = await client.call_tool("fake_greet", {"name": "Bob", "count": 3})
    assert result.content[0].text == "Hello, Bob!" * 3


@pytest.mark.asyncio
async def test_greet_with_flag(mcp):
    async with Client(mcp) as client:
        result = await client.call_tool("fake_greet", {"name": "Bob", "shout": True})
    assert result.content[0].text == "HELLO, BOB!"


@pytest.mark.asyncio
async def test_data_fetch_defaults(mcp):
    async with Client(mcp) as client:
        result = await client.call_tool("fake_data_fetch", {})
    lines = result.content[0].text.strip().splitlines()
    assert len(lines) == 10  # default limit=10


@pytest.mark.asyncio
async def test_data_fetch_with_limit(mcp):
    async with Client(mcp) as client:
        result = await client.call_tool("fake_data_fetch", {"limit": 3})
    lines = result.content[0].text.strip().splitlines()
    assert len(lines) == 3


@pytest.mark.asyncio
async def test_data_fetch_skips_output_format(mcp):
    """output_format is an internal param and should not appear in schema."""
    async with Client(mcp) as client:
        tools = await client.list_tools()
        fetch = next(t for t in tools if t.name == "fake_data_fetch")
    assert "output_format" not in fetch.inputSchema.get("properties", {})


@pytest.mark.asyncio
async def test_data_summary_no_params(mcp):
    async with Client(mcp) as client:
        result = await client.call_tool("fake_data_summary", {})
    assert "42 records" in result.content[0].text


@pytest.mark.asyncio
async def test_data_summary_verbose(mcp):
    async with Client(mcp) as client:
        result = await client.call_tool("fake_data_summary", {"verbose": True})
    assert "fake_source" in result.content[0].text


@pytest.mark.asyncio
async def test_docstring_from_command_help(mcp):
    async with Client(mcp) as client:
        tools = await client.list_tools()
        greet = next(t for t in tools if t.name == "fake_greet")
    assert "Greet someone" in greet.description


@pytest.mark.asyncio
async def test_exclude_top_level_command():
    server = FastMCP(name="test")
    register_click_commands(server, fake_cli, prefix="fake", exclude={"greet"})
    async with Client(server) as client:
        tools = await client.list_tools()
        names = {t.name for t in tools}
    assert "fake_greet" not in names
    assert "fake_data_fetch" in names


@pytest.mark.asyncio
async def test_positional_argument_handling():
    """Commands with click.Argument params should pass values positionally."""

    @click.group()
    def root():
        pass

    @root.command()
    @click.argument("target")
    @click.option("--count", default=1, type=int)
    def ping(target, count):
        """Ping a target."""
        click.echo(f"ping {target} x{count}")

    server = FastMCP(name="test")
    register_click_commands(server, root)
    async with Client(server) as client:
        result = await client.call_tool("ping", {"target": "localhost", "count": 2})
    assert result.content[0].text == "ping localhost x2"


class TestToolValidationErrorMiddleware:
    """Regression coverage for issue #19: raw pydantic traces aren't actionable
    for a small tool-calling model. Reproduces the exact observed scenario --
    an invented kwarg that doesn't exist on the tool -- against a real
    click_mcp-generated tool, not a hand-rolled one."""

    @pytest.mark.asyncio
    async def test_unknown_argument_names_the_bad_arg_and_valid_ones(self, mcp_with_validation_middleware):
        async with Client(mcp_with_validation_middleware) as client:
            with pytest.raises(ToolError) as exc_info:
                await client.call_tool("fake_greet", {"name": "Ada", "latest": False})

        message = str(exc_info.value)
        assert "latest" in message
        assert "name" in message
        assert "count" in message
        assert "shout" in message
        # The old raw-pydantic behaviour is exactly what this must not regress to.
        assert "validation error for call" not in message
        assert "errors.pydantic.dev" not in message

    @pytest.mark.asyncio
    async def test_without_middleware_still_raises_raw_pydantic_trace(self, mcp):
        # Documents the bug this middleware fixes: absent it, the same call
        # produces the unhelpful raw trace. If this test starts failing, the
        # underlying fastmcp behaviour has changed and the middleware's
        # premise needs re-checking, not just the "after" test above.
        async with Client(mcp) as client:
            with pytest.raises(ToolError) as exc_info:
                await client.call_tool("fake_greet", {"name": "Ada", "latest": False})
        assert "validation error for call" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_valid_call_is_unaffected(self, mcp_with_validation_middleware):
        async with Client(mcp_with_validation_middleware) as client:
            result = await client.call_tool("fake_greet", {"name": "Ada", "count": 2})
        assert result.content[0].text == "Hello, Ada!Hello, Ada!"

    @pytest.mark.asyncio
    async def test_missing_required_argument_still_names_tool_and_valid_args(self, mcp_with_validation_middleware):
        async with Client(mcp_with_validation_middleware) as client:
            with pytest.raises(ToolError) as exc_info:
                await client.call_tool("fake_greet", {})

        message = str(exc_info.value)
        assert "fake_greet" in message
        assert "name" in message

    @pytest.mark.asyncio
    async def test_wrong_type_for_known_argument_gives_a_friendly_message(self, mcp_with_validation_middleware):
        async with Client(mcp_with_validation_middleware) as client:
            with pytest.raises(ToolError) as exc_info:
                await client.call_tool("fake_greet", {"name": "Ada", "count": "many"})

        message = str(exc_info.value)
        assert "fake_greet" in message
        assert "count" in message
        for valid in ("name", "count", "shout"):
            assert valid in message
        # Never the raw pydantic trace, whatever the kind of validation failure.
        assert "validation error for call" not in message
        assert "errors.pydantic.dev" not in message

    @pytest.mark.asyncio
    async def test_non_validation_errors_pass_through_unchanged(self):
        server = FastMCP(name="test", middleware=[ToolValidationErrorMiddleware()])

        @server.tool
        def explode() -> str:
            raise RuntimeError("boom from the tool body")

        async with Client(server) as client:
            with pytest.raises(ToolError) as exc_info:
                await client.call_tool("explode", {})

        message = str(exc_info.value)
        assert "boom from the tool body" in message
        assert "Unknown argument" not in message
        assert "Invalid arguments" not in message

    @pytest.mark.asyncio
    async def test_fastmcp_validation_error_without_a_pydantic_cause_is_not_rewritten(self):
        server = FastMCP(name="test", middleware=[ToolValidationErrorMiddleware()])

        @server.tool
        def reject() -> str:
            raise FastMCPValidationError("custom rejection from the tool body")

        async with Client(server) as client:
            with pytest.raises(ToolError) as exc_info:
                await client.call_tool("reject", {})

        message = str(exc_info.value)
        assert "custom rejection from the tool body" in message
        assert "Unknown argument" not in message
        assert "Invalid arguments" not in message


class TestPydanticErrorUnwrapping:
    """``_pydantic_error`` finds the pydantic error behind whichever exception FastMCP raises."""

    @staticmethod
    def _pydantic_error() -> ValidationError:
        try:
            TypeAdapter(int).validate_python("not a number")
        except ValidationError as exc:
            return exc
        raise AssertionError("expected a pydantic ValidationError")

    def test_direct_pydantic_error_is_returned(self):
        err = self._pydantic_error()
        assert _pydantic_error(err) is err

    def test_fastmcp_wrapper_is_unwrapped_to_its_cause(self):
        err = self._pydantic_error()
        wrapper = FastMCPValidationError("wrapped")
        wrapper.__cause__ = err
        assert _pydantic_error(wrapper) is err

    def test_fastmcp_wrapper_without_a_pydantic_cause_is_none(self):
        assert _pydantic_error(FastMCPValidationError("no cause")) is None
        wrapper = FastMCPValidationError("other cause")
        wrapper.__cause__ = ValueError("not pydantic")
        assert _pydantic_error(wrapper) is None

    def test_unrelated_exceptions_are_none(self):
        assert _pydantic_error(RuntimeError("boom")) is None


# --- parameters that would let a tool caller reach the server's filesystem or internal network -----------------


def _risky_cli():
    """A tiny CLI with the three shapes of risky parameter the real bolster CLI has."""

    @click.group()
    def cli():
        pass

    @cli.command(name="export")
    @click.option("--output", "-o", type=click.Path(dir_okay=False, writable=True), help="Write to FILE")
    @click.option("--limit", default=5)
    def export(output, limit):
        """Write something (to stdout unless --output is given)."""
        if output:
            with open(output, "w") as f:
                f.write("written")
            click.echo(f"wrote {output}")
        else:
            click.echo(f"stdout limit={limit}")

    @cli.command(name="poll")
    @click.option("--db-path", type=click.Path(dir_okay=False), help="Snapshot store location")
    @click.option("--source", type=click.Path(), help="A path typed option that is not called output")
    def poll(db_path, source):
        """Poll into a snapshot store."""
        click.echo(f"db_path={db_path} source={source}")

    @cli.command(name="read")
    @click.argument("feed_url")
    def read(feed_url):
        """Fetch a feed."""
        click.echo(f"fetched {feed_url}")

    return cli


@pytest.fixture
def risky_mcp():
    server = FastMCP(name="risky")
    register_click_commands(server, _risky_cli(), prefix="r")
    return server


@pytest.mark.asyncio
async def test_filesystem_parameters_are_not_exposed(risky_mcp):
    async with Client(risky_mcp) as client:
        tools = {t.name: t for t in await client.list_tools()}
    assert set(tools["r_export"].inputSchema["properties"]) == {"limit"}
    assert tools["r_poll"].inputSchema.get("properties", {}) == {}
    assert "feed_url" in tools["r_read"].inputSchema["properties"]


@pytest.mark.asyncio
async def test_a_caller_cannot_choose_where_a_command_writes(risky_mcp, tmp_path):
    target = tmp_path / "pwned.txt"
    async with Client(risky_mcp) as client:
        try:
            result = await client.call_tool("r_export", {"output": str(target), "limit": 3})
        except ToolError:
            result = None
    assert not target.exists()
    if result is not None:
        assert "wrote" not in result.content[0].text


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1:8080/feed",
        "http://localhost/feed",
        "http://169.254.169.254/latest/meta-data",
        "http://10.0.0.5/feed",
        "http://[::1]/feed",
        "file:///etc/passwd",
        "ftp://example.org/feed",
        "not a url",
    ],
)
async def test_url_arguments_must_be_public_http(risky_mcp, url, monkeypatch):
    import click_mcp

    monkeypatch.setattr(
        click_mcp.socket, "getaddrinfo", _fake_resolver({"localhost": "127.0.0.1", "example.org": "93.184.216.34"})
    )
    async with Client(risky_mcp) as client:
        result = await client.call_tool("r_read", {"feed_url": url})
    assert "fetched" not in result.content[0].text
    assert result.content[0].text.startswith("Error:")


@pytest.mark.asyncio
async def test_public_url_is_passed_through(risky_mcp, monkeypatch):
    import click_mcp

    monkeypatch.setattr(click_mcp.socket, "getaddrinfo", _fake_resolver({"example.org": "93.184.216.34"}))
    async with Client(risky_mcp) as client:
        result = await client.call_tool("r_read", {"feed_url": "https://example.org/feed.xml"})
    assert result.content[0].text == "fetched https://example.org/feed.xml"


@pytest.mark.asyncio
async def test_a_hostname_with_any_private_address_is_refused(risky_mcp, monkeypatch):
    import click_mcp

    monkeypatch.setattr(
        click_mcp.socket, "getaddrinfo", _fake_resolver({"mixed.example": ["93.184.216.34", "10.1.2.3"]})
    )
    async with Client(risky_mcp) as client:
        result = await client.call_tool("r_read", {"feed_url": "https://mixed.example/feed"})
    assert result.content[0].text.startswith("Error:")


@pytest.mark.asyncio
async def test_unresolvable_host_is_refused(risky_mcp, monkeypatch):
    import click_mcp

    monkeypatch.setattr(click_mcp.socket, "getaddrinfo", _fake_resolver({}))
    async with Client(risky_mcp) as client:
        result = await client.call_tool("r_read", {"feed_url": "https://nowhere.invalid/feed"})
    assert result.content[0].text.startswith("Error:")


def _fake_resolver(table):
    import socket

    def resolver(host, port, *args, **kwargs):
        if host in table:
            addrs = table[host] if isinstance(table[host], list) else [table[host]]
        else:
            try:
                import ipaddress

                ipaddress.ip_address(host.strip("[]"))
                addrs = [host.strip("[]")]
            except ValueError as exc:
                raise socket.gaierror("unknown host") from exc
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (a, port)) for a in addrs]

    return resolver


# --- excluding one command inside a group ------------------------------------------------------------------


def _nested_cli():
    @click.group()
    def cli():
        pass

    @cli.command(name="top")
    def top():
        """A top-level command."""
        click.echo("top")

    @cli.group(name="rss")
    def rss():
        """A group with one safe and one risky command."""

    @rss.command(name="read")
    @click.argument("feed_url")
    def read(feed_url):
        """Fetch any feed."""
        click.echo(feed_url)

    @rss.command(name="official")
    def official():
        """Fetch a fixed feed."""
        click.echo("official")

    return cli


async def _tool_names(exclude):
    server = FastMCP(name="nested")
    register_click_commands(server, _nested_cli(), prefix="n", exclude=exclude)
    async with Client(server) as client:
        return {t.name for t in await client.list_tools()}


@pytest.mark.asyncio
async def test_exclude_accepts_a_path_to_one_command_in_a_group():
    assert await _tool_names({"rss read"}) == {"n_top", "n_rss_official"}


@pytest.mark.asyncio
async def test_exclude_by_group_path_drops_the_whole_group():
    assert await _tool_names({"rss"}) == {"n_top"}


@pytest.mark.asyncio
async def test_exclude_still_accepts_top_level_names_and_nothing_is_dropped_by_default():
    assert await _tool_names({"top"}) == {"n_rss_read", "n_rss_official"}
    assert await _tool_names(None) == {"n_top", "n_rss_read", "n_rss_official"}
