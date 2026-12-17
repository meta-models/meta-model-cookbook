# Copyright (c) Meta Platforms, Inc. and affiliates.
# All rights reserved.
#
# This source code is licensed under the license found in the
# LICENSE file in the root directory of this source tree.

"""Muse Realtime Voice on Pipecat: a voice bot with one weather tool.

    python pipecat_bot.py -t webrtc
    CLIENT_DELEGATION=1 python pipecat_bot.py -t webrtc

Open http://localhost:7860/client and connect. Both modes use MODEL_API_KEY.
By default, Muse Ember calls the tool through the Responses API. In client
mode a Pipecat worker calls Muse Ember through the Chat Completions API.
"""

import os

from loguru import logger
from pipecat.frames.frames import LLMRunFrame
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.worker import PipelineWorker, ProcessorUnusablePolicy
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.aggregators.llm_response_universal import (
    LLMContextAggregatorPair,
)
from pipecat.runner.types import RunnerArguments
from pipecat.runner.utils import create_transport
from pipecat.services.llm_service import FunctionCallParams
from pipecat.services.meta.realtime.llm import MetaRealtimeLLMService
from pipecat.services.openai.llm import OpenAILLMService
from pipecat.transports.base_transport import BaseTransport
from pipecat.workers.llm import BackendLLMWorker
from pipecat.workers.runner import WorkerRunner

CLIENT_DELEGATION = os.environ.get("CLIENT_DELEGATION") == "1"
MODEL = "muse-ember-1.1"

INSTRUCTIONS = (
    "You are a friendly voice assistant. Keep replies short and conversational, "
    "without lists."
)
GREETING = "Greet the user briefly and offer to check the weather."
BACKEND_INSTRUCTIONS = (
    "Use get_weather to answer the user's latest weather question. "
    "If the city is missing, ask which city they mean. "
    "The voice assistant has already acknowledged the request. "
    "Return the answer in one short sentence without another acknowledgment."
)
DELEGATION_INSTRUCTIONS = """## Delegated Backend Capabilities

The backend can use these tools:
- `get_weather`: Look up the weather in Paris, London or Tokyo."""

# A real app would call a weather service; here we use canned values.
WEATHER = {
    "paris": "18 degrees Celsius and sunny",
    "london": "12 degrees Celsius and raining",
    "tokyo": "9 degrees Celsius and clear",
}


async def get_weather(params: FunctionCallParams, city: str) -> None:
    """Get the weather in a city.

    Args:
        city: The city name, such as Paris.
    """
    conditions = WEATHER.get(city.strip().lower(), "no weather data for this city")
    await params.result_callback(f"{city}: {conditions}")


def create_llm_and_context() -> tuple[MetaRealtimeLLMService, LLMContext]:
    """Put the weather tool in the context of the model that calls it."""
    api_key = os.environ["MODEL_API_KEY"]
    messages = [{"role": "developer", "content": GREETING}]
    if CLIENT_DELEGATION:
        # The worker receives the transcript since the previous delegation.
        backend = BackendLLMWorker(
            llm=OpenAILLMService(
                api_key=api_key,
                base_url="https://api.meta.ai/v1",
                settings=OpenAILLMService.Settings(
                    model=MODEL,
                    system_instruction=(
                        "Each message is a transcript of the recent conversation. "
                        + BACKEND_INSTRUCTIONS
                    ),
                ),
            ),
            context=LLMContext(tools=[get_weather]),
        )
        delegation = MetaRealtimeLLMService.ClientDelegation(backend=backend)
        context = LLMContext(messages=messages)
    else:
        delegation = MetaRealtimeLLMService.ResponsesDelegation(
            model=MODEL, instructions=BACKEND_INSTRUCTIONS
        )
        context = LLMContext(messages=messages, tools=[get_weather])

    llm = MetaRealtimeLLMService(
        api_key=api_key,
        settings=MetaRealtimeLLMService.Settings(
            system_instruction=INSTRUCTIONS,
            voice="rain",
            delegation_instructions=DELEGATION_INSTRUCTIONS
            if CLIENT_DELEGATION
            else None,
        ),
        delegation=delegation,
    )
    return llm, context


async def run_bot(transport: BaseTransport, runner_args: RunnerArguments) -> None:
    llm, context = create_llm_and_context()
    user_aggregator, assistant_aggregator = LLMContextAggregatorPair(context)

    pipeline = Pipeline(
        [
            transport.input(),  # audio from the user
            user_aggregator,
            llm,  # Muse Realtime Voice
            transport.output(),  # audio to the user
            assistant_aggregator,
        ]
    )
    worker = PipelineWorker(
        pipeline,
        idle_timeout_secs=runner_args.pipeline_idle_timeout_secs,
        # End the session if the server refuses it (a bad key, say), instead of keeping
        # the user connected to a silent bot.
        processor_unusable_policy=ProcessorUnusablePolicy.END,
    )
    runner = WorkerRunner(handle_sigint=runner_args.handle_sigint)
    await runner.add_workers(worker)

    # The voice model transcribes both sides; log each turn as it lands in the context.
    @user_aggregator.event_handler("on_user_turn_message_added")
    async def on_user_turn(aggregator, message):
        logger.info(f"User: {message.content}")

    @assistant_aggregator.event_handler("on_assistant_turn_stopped")
    async def on_assistant_turn(aggregator, message):
        logger.info(f"Agent: {message.content}")

    @transport.event_handler("on_client_connected")
    async def on_client_connected(transport, client):
        # The first context frame opens the session. Earlier audio is dropped.
        await worker.queue_frames([LLMRunFrame()])

    @transport.event_handler("on_client_disconnected")
    async def on_client_disconnected(transport, client):
        await runner.cancel()

    await runner.run()


async def bot(runner_args: RunnerArguments) -> None:
    """The entry point Pipecat's development runner calls for each session."""
    transport = await create_transport(runner_args)
    await run_bot(transport, runner_args)


if __name__ == "__main__":
    from pipecat.runner.run import main

    main()
