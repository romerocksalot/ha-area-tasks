# Notes for Claude

## Open points: check these first

Do this at the start of every request to change the app, also when the request is about something else. Tell the user in one or two sentences what changed. If nothing changed, do not mention it.

### Photos for the AI: waiting for Home Assistant

The AI tools in `llm.py` give only the number of photos, because the MCP server of Home Assistant turns every tool result into text. Decided on 31 December 2026: wait for Home Assistant, and do not build an MCP server of our own.

Check whether a tool result can hold an image by now:

```sh
curl -sf https://raw.githubusercontent.com/home-assistant/core/dev/homeassistant/helpers/llm.py | grep -A8 "^class ToolResult:"
curl -sf https://raw.githubusercontent.com/home-assistant/core/dev/homeassistant/components/mcp_server/server.py | grep -c "ImageContent"
```

On 31 December 2026 `ToolResult` had only `data` and `error`, and the count was 0. No output from the first command means that the check failed, not that nothing changed. Background:

- https://github.com/home-assistant/core/issues/191949 (images do not reach the AI)
- https://github.com/home-assistant/architecture/discussions/1479 (leaves room for pictures in a later proposal)

When it is possible:

1. Tell the user, and in which version of Home Assistant it is released. The `dev` branch is ahead of that.
2. Propose a tool that returns the photos of one task, with a switch of its own under AI access that is off by default: photos go to the maker of the AI.
3. After approval, also update `PROMPT` in `llm.py`, the texts under AI access, the README and the minimum version in `hacs.json`. Then remove this point.
