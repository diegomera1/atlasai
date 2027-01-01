# MCP tools

The official Python MCP SDK runs over stdio. No process is registered with an external client by these examples. Use commands from the project root.

```sh
uv run --frozen python -m atlas.tools
```

The default command waits for an MCP client. The following example starts a separate server process, initializes the session, lists the tools, asks a question and resolves its citation.

```sh
uv run --frozen python -m atlas.client
```

| Tool | Behavior |
| --- | --- |
| `ask_handbook` | Reader-scoped question. Structured response with status, evidence and trace. |
| `open_citation` | Read a permitted fragment from the immutable revision. |
| `request_review` | Available only when the operator explicitly sets `ATLAS_MCP_CAN_PROPOSE=1`. Records a pending internal proposal. |

To share the full local demo dataset, start the web service with `--local-models` first. Then use this command in another terminal.

```sh
ATLAS_DATA="$PWD/.local/hybrid" ATLAS_SEARCH=hybrid ATLAS_SELECTOR=qwen ATLAS_STORAGE=r2 uv run --frozen python -m atlas.client
```

No approve, HTTP fetch, arbitrary path lookup, delivery, shell or delete operation is exposed. The reader role cannot be changed by a tool argument. The integration tests run with and without the proposal capability in independent temporary directories.
