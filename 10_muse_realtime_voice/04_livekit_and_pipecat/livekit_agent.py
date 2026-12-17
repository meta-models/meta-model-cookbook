# Copyright (c) Meta Platforms, Inc. and affiliates.
# All rights reserved.
#
# This source code is licensed under the license found in the
# LICENSE file in the root directory of this source tree.

"""Muse Realtime Voice on LiveKit Agents: a voice agent with one tool.

    python livekit_agent.py console   # talk through this computer's mic and speakers
    python livekit_agent.py dev       # serve LiveKit rooms, for browser and app users

    CLIENT_DELEGATION=1 python livekit_agent.py console   # your own code answers

Muse Realtime Voice hears the user, detects the end of each turn, and speaks
the reply, so the session needs no separate speech-to-text, text-to-speech or VAD.

By default the agent's tool runs through server-side delegation: a Muse model
decides to call get_weather, LiveKit runs it, and the voice model speaks the
answer. With CLIENT_DELEGATION=1, the agent's only tool is `delegate`, which
switches the session to client-side delegation: the voice model hands each
request to `delegate`, and your code answers.
"""

import os

from livekit.agents import (
    Agent,
    AgentServer,
    AgentSession,
    JobContext,
    RunContext,
    cli,
    function_tool,
)
from livekit.plugins.meta.realtime import RealtimeModel

CLIENT_DELEGATION = os.environ.get("CLIENT_DELEGATION") == "1"

INSTRUCTIONS = (
    "You are a friendly voice assistant. Keep replies short and conversational, "
    "without lists."
)

# The greeting says the conversation is new, so the first reply doesn't refer to
# anything earlier.
GREETING = (
    "This is the start of a new conversation, and nothing has been said yet. "
    "Greet the user briefly and offer to check the weather. "
    "Don't refer to anything earlier."
)

# A real app would call a weather service; here we use canned values.
WEATHER = {
    "paris": "18 degrees Celsius and sunny",
    "london": "12 degrees Celsius and raining",
    "tokyo": "9 degrees Celsius and clear",
}


def answer(request: str) -> str:
    """Your own code's answer to a request: find a city it knows."""
    for city, conditions in WEATHER.items():
        if city in request.lower():
            return f"{city.title()}: {conditions}"
    return "Ask the user which city they mean: Paris, London or Tokyo."


class VoiceAgent(Agent):
    """The instructions and greeting, shared by both delegation modes."""

    def __init__(self) -> None:
        super().__init__(instructions=INSTRUCTIONS)

    async def on_enter(self) -> None:
        # The agent speaks first. The greeting goes in as a developer instruction.
        self.session.generate_reply(instructions=GREETING)


class ServerSideAgent(VoiceAgent):
    """Server-side delegation: a Muse model decides when to call get_weather."""

    @function_tool
    async def get_weather(self, context: RunContext, city: str) -> str:
        """Get the current weather in a city.

        Args:
            city: The city name, such as Paris.
        """
        conditions = WEATHER.get(city.strip().lower(), "no weather data for this city")
        return f"{city}: {conditions}"


class ClientSideAgent(VoiceAgent):
    """Client-side delegation: the voice model hands each request to `delegate`."""

    @function_tool
    async def delegate(self, context: RunContext, request: str) -> str:
        """Look up the current weather in Paris, London or Tokyo.

        Args:
            request: What the user asked, in the voice model's transcript.
        """
        return answer(request)


def create_agent() -> Agent:
    return ClientSideAgent() if CLIENT_DELEGATION else ServerSideAgent()


server = AgentServer()


@server.rtc_session()
async def entrypoint(ctx: JobContext) -> None:
    # RealtimeModel reads your key from MODEL_API_KEY. The tool's name and
    # docstring describe what can be delegated.
    session = AgentSession(llm=RealtimeModel(voice="rain", responses_model="muse-ember-1.1"))
    await session.start(agent=create_agent(), room=ctx.room)


if __name__ == "__main__":
    cli.run_app(server)
