#
# Copyright (c) 2025, Daily
#
# SPDX-License-Identifier: BSD 2-Clause License
#

import os
import aiohttp # since the bot has to make an HTTP request to Plivo and this is the async way to do that. it is alreayd installed on pipecat
from asyncio.transports import BaseTransport

from dotenv import load_dotenv
from loguru import logger
from pipecat.frames.frames import LLMRunFrame
from pipecat.frames.frames import TTSSpeakFrame
from pipecat.frames.frames import EndFrame
from pipecat.frames.frames import FunctionCallResultProperties
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.worker import PipelineParams, PipelineWorker
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.aggregators.llm_response_universal import (
        LLMContextAggregatorPair,
    )
from pipecat.runner.types import RunnerArguments
from pipecat.runner.utils import create_transport
from pipecat.services.plivo.tts import PlivoTTSService #taken from example setup https://docs.pipecat.ai/api-reference/server/services/tts/plivo 
from pipecat.services.deepgram.stt import DeepgramSTTService
from pipecat.services.google.llm import GoogleLLMService
from pipecat.transports.base_transport import BaseTransport
from pipecat.workers.runner import WorkerRunner
from pipecat.runner.utils import parse_telephony_websocket
from pipecat.serializers.plivo import PlivoFrameSerializer
from pipecat.transports.websocket.fastapi import FastAPIWebsocketParams, FastAPIWebsocketTransport
from pipecat.adapters.llm.schemas.function_schema import FunctionSchema
from pipecat.adapters.llm.schemas.tools_schema import ToolsSchema
from pipecat.services.llm_service import FunctionCallParams

load_dotenv()


async def run_bot(transport: BaseTransport, handle_sigint: bool, call_id:str): #add call_id for Transfer API because you need to know which call to transfer too since the URL must contain the call's ID for inbound calls
    llm = GoogleLLMService(
        api_key=os.getenv("GOOGLE_API_KEY"),
        settings=GoogleLLMService.Settings(
            model="gemini-3.5-flash-lite",
            system_instruction=(
                "You are an call center provider in an audio call."
                "Your output will be converted to audio so don't include special characters in your answers. "
                "Respond to what the customer said in a short sentence."
                "If the caller asks to speak to a human, a person or an agent, call the transfer_to_human function. "
            ),
        ),
    )

    stt = DeepgramSTTService(api_key=os.getenv("DEEPGRAM_API_KEY"))

    tts = PlivoTTSService(
        auth_id=os.environ["PLIVO_AUTH_ID"],
        auth_token=os.environ["PLIVO_AUTH_TOKEN"],
        settings=PlivoTTSService.Settings(
            voice="lC7qzMoRE7SSjaNCVeff", #inherited basic voice, 
        ),
    )
     
    transfer_function = FunctionSchema( #https://reference-server.pipecat.ai/en/latest/api/pipecat.adapters.llm.schemas.function_schema.html#pipecat.adapters.llm.schemas.function_schema.FunctionSchema
        name="transfer_to_human", #what the LLM calls it
        description="Transfer the caller to a human agent. Use this function whenever the caller asks to speak to a person, a human, or an agent.",
        properties={},
        required=[],
    )
    tools = ToolsSchema(standard_tools=[transfer_function]) # adds transfer_funciton to the bots list of tools and puts it in the ToolsSchema contanir
    #"standard tools" allows Pipcate to write the tool in its format and then describe the tools to each LLM (OpenAI, Gemini, etc.) in their slighty differing JSON format
    context = LLMContext(tools=tools) #this gives the 
    user_aggregator, assistant_aggregator = LLMContextAggregatorPair(context)

    pipeline = Pipeline(
        [
            transport.input(),  # Websocket input from client
            stt,  # Speech-To-Text
            user_aggregator,
            llm,  # LLM
            tts,  # Text-To-Speech
            transport.output(),  # Websocket output to client
            assistant_aggregator,
        ]
    )

    worker = PipelineWorker( #switches on the pipeline and runs it, switches it off
        pipeline,
        params=PipelineParams(
            audio_in_sample_rate=8000,
            audio_out_sample_rate=8000,
        ),
    )
    async def transfer_to_human(params: FunctionCallParams):
        print("TRANSFER_REQUESTED")                       
        await params.result_callback(  #ensures that every tool call is answered, sends the result back to the conversation histroy and waits for this to be done before next line #https://reference-server.pipecat.ai/en/latest/api/pipecat.services.llm_service.html
            {"status": "transferring"},
            properties=FunctionCallResultProperties(run_llm=False), #We don't want gemini to speak after transfering the call 
        )
        auth_id = os.getenv("PLIVO_AUTH_ID")
        auth_token = os.getenv("PLIVO_AUTH_TOKEN")
        public_host = os.getenv("PUBLIC_HOST")
        
        plivo_num = os.getenv("PLIVO_PHONE_NUMBER")
        human_num = os.getenv("HUMAN_PHONE_NUMBER")

        #https://www.plivo.com/docs/voice/api/multiparty-calls
        url = f"https://api.plivo.com/v1/Account/{auth_id}/MultiPartyCall/name_call-{call_id}/Participant/"
        participant = {
            "role": "agent",
            "from": plivo_num,
            "to": human_num,
            "end_mpc_on_exit": True, #ensures that when the human hangs up the room closes 
        }
        transfer_url = f"https://api.plivo.com/v1/Account/{auth_id}/Call/{call_id}/"
        transfer_data = {"legs": "aleg", "aleg_url": f"https://{public_host}/transfer-xml", "aleg_method": "POST"}

        #https://www.plivo.com/docs/voice/api/calls --> transfer a call
        async with aiohttp.ClientSession() as session: #opens a session -> connection manager for making HTTP requests#closes by itself when the block ends
            async with session.post(transfer_url, auth=aiohttp.BasicAuth(auth_id, auth_token), json=transfer_data) as resp:
                print(f"TRANSFER_API status={resp.status}")
            async with session.post(url, auth=aiohttp.BasicAuth(auth_id, auth_token), json=participant) as resp:
                print(f"ADD_PARTICIPANT status={resp.status}")
            await worker.queue_frames([EndFrame()])
        
        
        
        # await worker.queue_frames([TTSSpeakFrame("Connecting you to a human agent now.")]) #type of DataFrame and if a user interrupts then any pending data frames are discarded so that the new input can be handled immediately. Skips the LLM and goes straight into Koyal TTS
        # await worker.queue_frames([EndFrame()])   #type of ControlFrame that singal processing boundaries nad configuration changes
    
    llm.register_function("transfer_to_human", transfer_to_human) #runs once when the bot start. connection between gemini and code. hwen LLM calls "transfer_to_human" call this funciton
    
    runner = WorkerRunner(handle_sigint=handle_sigint) #can host several workers, and starts them 
    await runner.add_workers(worker)
 
    @transport.event_handler("on_client_connected") #event handlers are fucntions you register with transport and the transport calls it automatically when something happens on the WebSocket
    async def on_client_connected(transport, client): #2 argumetns: itself and the client on the other end of WebSocket
        # Kick off the conversation.
        context.add_message(
            {"role": "developer", "content": "Please introduce yourself to the user."} #message from developer to the LLLM
        )
       
        await worker.queue_frames([LLMRunFrame()]) #triggers the LLM to speak now intead of waiting for the caller which it normally does
      
    @transport.event_handler("on_client_disconnected")
    async def on_client_disconnected(transport, client):
        await runner.cancel() #internally sends a CancelFram through pipeline


    await runner.run()


async def bot(runner_args: RunnerArguments):
    """Main bot entry point compatible with Pipecat Cloud."""

    # create_transport auto-detects the telephony provider, builds the matching
    # serializer (here the PlivoFrameSerializer, using PLIVO_AUTH_ID / PLIVO_AUTH_TOKEN)
    # and sets add_wav_header=False, with audio in and out enabled.
    
    #parse_telephony_websockets = reads the first messages Plivo sends and returns the provider type and the call data
    #PlivoFrameSerializer = translator between Plivo JSON messages and Pipeca'ts frames 
    # FastAPIWebsocketParam = transport settings + which serializer to use 
    # FastAPIWebsocketTransport = the transport itself which moves bytes over teh WebScoket adn turns them into frames with help from the Serializer
    
    #raw websocket arguments are passed in /ws, and it is available as runner_args.websocket
    
    
    websocket = runner_args.websocket
    #https://docs.pipecat.ai/pipecat/telephony/plivo-websockets --> WebSocket Parsing
    
    transport_type, call_data = await parse_telephony_websocket(websocket)
    
    stream_id = call_data["stream_id"]
    call_id = call_data["call_id"]  # Plivo's CallUUID
    
    serializer = PlivoFrameSerializer(
        stream_id=stream_id,
        call_id=call_id,
        auth_id=os.getenv("PLIVO_AUTH_ID"),
        auth_token=os.getenv("PLIVO_AUTH_TOKEN"),
        params=PlivoFrameSerializer.InputParams(auto_hang_up=False), #this the main difference where we are using our own Serializer that doesn't auto_hang when the first leg ends, allows for a handoff
    )
    
    transport = FastAPIWebsocketTransport(
        websocket=websocket,
        params=FastAPIWebsocketParams(
            audio_in_enabled=True,
            audio_out_enabled=True,
            add_wav_header=False,
            serializer=serializer
        ),
    )

    await run_bot(transport, runner_args.handle_sigint, call_id) 


if __name__ == "__main__":
    from pipecat.runner.run import main

    main()
