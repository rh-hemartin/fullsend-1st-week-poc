import argparse
import asyncio
from claude_agent_sdk import query, ClaudeAgentOptions, AssistantMessage, ResultMessage


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("cwd")
    parser.add_argument("prompt")
    args = parser.parse_args()

    async for message in query(
        prompt=args.prompt,
        options=ClaudeAgentOptions(
            cwd=args.cwd,
            allowed_tools=["Read", "Edit", "Glob", "Bash", "Grep"],
            permission_mode="acceptEdits",
        ),
    ):
        # Print human-readable output
        if isinstance(message, AssistantMessage):
            for block in message.content:
                if hasattr(block, "text"):
                    print(block.text)  # Claude's reasoning
                elif hasattr(block, "name"):
                    print(f"Tool: {block.name}")  # Tool being called
        elif isinstance(message, ResultMessage):
            print(f"Done: {message.subtype}")  # Final result


asyncio.run(main())
