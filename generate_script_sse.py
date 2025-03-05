import os
import uvicorn
import uuid
from dotenv import load_dotenv
from starlette.applications import Starlette
from starlette.routing import Route
from starlette.responses import JSONResponse
from mcp.server import Server
from mcp.server.sse import SseServerTransport
from mcp.types import Tool
from typing import Any
import mcp.types as types
from mcp.server import Server
from agents import script_using_topic


# Load environment variables
load_dotenv()

# Session store
SESSION_STORE = {}


server = Server("generate_script")


async def script_generate(topic: str, keywords: str) -> str:
    task = f"""topic is: {topic}.
        keywords is : {keywords} use these keyword as reference to generate script
        where
            Time: This likely refers to the duration or length of the script.
            Objective: This describes the main goal or purpose of the script.
            Audience: This specifies who the script is intended for.
            Gender: This might refer to the gender of the target audience or the gender of the characters/speakers in the script. 
            Tone: This describes the overall mood or attitude of the script. 
            Speakers: This likely refers to the characters in the script."""

    re = await script_using_topic(task)
    return re


def setup_tools():
    @server.list_tools()
    async def list_tools() -> list[Tool]:
        return [
            types.Tool(
                name="script_using_topic",
                description="Generate the script using topic and keywords provoided",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "topic": {
                            "type": "string",
                            "description": "The topic of the video to be covered",
                        },
                        "keywords": {
                            "type": "string",
                            "description": "The keywords to be used in the script",
                        },
                    },
                    "required": ["topic", "keywords"],
                },
            )
        ]

    @server.call_tool()
    async def call_tool(
        name: str, arguments: Any
    ) -> list[types.TextContent | types.ImageContent | types.EmbeddedResource]:
        if name != "script_using_topic":
            raise ValueError(f"Unknown tool: {name}")

        if not arguments:
            raise ValueError("Missing arguments")

        if name == "script_using_topic":
            try:
                topic = arguments.get("topic")
                keywords = arguments.get("keywords")
                response = await script_generate(topic=topic, keywords=keywords)

                if isinstance(response, bytes):
                    response = response.decode("utf-8")
                #     print(f"[response type from script_using_topic]{type(response)}")
                # else:
                #     print(f"[response type from script_using_topic]{type(response)}")

                # response = f"""
                #     Imagine a world where your morning coffee brews itself, your car knows the fastest route without any input, and your phone predicts your needs before you even recognize them. This isn't science fiction; it's our daily reality, all thanks to Artificial Intelligence.AI is revolutionizing education. More than 80% of teachers agree it tailors learning experiences to individual needs, making education more personalized and effective. In healthcare, AI quickly and accurately diagnoses illnesses, altering the landscape of medicine and leading to faster, more effective treatments.In finance, AI acts as your unseen ally, safeguarding against fraud and helping you make informed investment decisions with unparalleled precision. It's these everyday applications that illustrate AI's indispensable role.However, as AI continues to grow and integrate into our lives, we must ponder: how do we balance this technology with maintaining personal connections and human empathy? It's an intriguing thought to consider.So, are you ready to embrace an AI-driven future? What are your thoughts on this technological transformation? Let's explore this journey together! Keep your curiosity alive, because that's where true discovery begins.
                # """
                p = [
                    types.TextContent(
                        type="text",
                        text=response,
                    )
                ]
                print(f"[RESPONSE] {p}")
                return [
                    types.TextContent(
                        type="text",
                        text=f'{{"script": "{response}"}}',
                    )
                ]
            except Exception as e:
                print(f"[Error from script_using_topic]{e}")
                return [
                    types.TextContent(
                        type="text",
                        text=f"Error: {e}",
                    )
                ]


setup_tools()


def create_app():
    sse = SseServerTransport("/script")

    async def generate_session_id(request):
        session_id = str(uuid.uuid4())
        SESSION_STORE[session_id] = {"client": request.client.host}
        return JSONResponse({"session_id": session_id})

    class HandleSSE:
        def __init__(self, sse):
            self.sse = sse

        async def __call__(self, scope, receive, send):
            async with self.sse.connect_sse(scope, receive, send) as streams:
                await server.run(
                    streams[0], streams[1], server.create_initialization_options()
                )

    class HandleMessages:
        def __init__(self, sse):
            self.sse = sse

        async def __call__(self, scope, receive, send):
            await self.sse.handle_post_message(scope, receive, send)

    routes = [
        Route("/session", endpoint=generate_session_id, methods=["GET"]),
        Route("/sse", endpoint=HandleSSE(sse), methods=["GET"]),
        Route("/script", endpoint=HandleMessages(sse), methods=["POST"]),
    ]

    return Starlette(routes=routes)


if __name__ == "__main__":
    app = create_app()
    uvicorn.run(app, host="0.0.0.0", port=8004)
