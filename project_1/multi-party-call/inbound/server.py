#
# Copyright (c) 2025, Daily
#
# SPDX-License-Identifier: BSD 2-Clause License
#

"""An example server for Plivo to start WebSocket streaming to Pipecat Cloud."""

import base64
import json
import os

import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query, Request, WebSocket
from starlette.responses import Response
from bot import bot

# Load environment variables from .env file
load_dotenv()

app = FastAPI(title="Plivo XML Server", description="Serves XML for Plivo WebSocket streaming")


def get_websocket_url(host: str, body_data: dict = None):
    """Construct WebSocket URL based on environment variables with query parameters."""
    env = os.getenv("ENV", "local").lower()

    # Build query parameters
    query_params = []

    if env == "production":
        agent_name = os.getenv("AGENT_NAME")
        org_name = os.getenv("ORGANIZATION_NAME")

        if not agent_name or not org_name:
            raise ValueError(
                "AGENT_NAME and ORGANIZATION_NAME must be set in environment variables for production"
            )

        service_host = f"{agent_name}.{org_name}"
        query_params.append(f"serviceHost={service_host}")
        print("If deployed in a region other than us-west (default), update websocket url!")
        base_url = "wss://api.pipecat.daily.co/ws/plivo"
        # uncomment appropriate region url:
        # base_url = wss://us-east.api.pipecat.daily.co/ws/plivo
        # base_url = wss://eu-central.api.pipecat.daily.co/ws/plivo
        # base_url = wss://ap-south.api.pipecat.daily.co/ws/plivo
    else:
        base_url = f"wss://{host}/ws"

    # Add body data as query parameter
    if body_data:
        body_json = json.dumps(body_data)
        body_encoded = base64.b64encode(body_json.encode("utf-8")).decode("utf-8")
        query_params.append(f"body={body_encoded}")

    # Construct final URL
    if query_params:
        return f"{base_url}?{'&amp;'.join(query_params)}"
    else:
        return base_url


@app.get("/")
async def start_call(
    request: Request,
    # Optional Plivo parameters that are automatically passed by Plivo
    CallUUID: str = Query(None, description="Plivo call UUID"),
    From: str = Query(None, description="Caller's phone number"),
    To: str = Query(None, description="Called phone number"),
):
    """
    Returns XML for Plivo to start WebSocket streaming with call information

    Agent and organization names are configured via environment variables:
    - AGENT_NAME: Your deployed agent name
    - ORGANIZATION_NAME: Your Pipecat Cloud organization

    For local development, set ENV=local in your .env file.
    For production, set ENV=production with AGENT_NAME and ORGANIZATION_NAME.

    Optional parameters (automatically passed by Plivo):
    - CallUUID, From, To

    Example webhook URL: https://your-domain.com/
    """
    print("GET Plivo XML")

    # Create body data with phone numbers only
    body_data = {}

    # Always include phone numbers if available
    if From:
        body_data["from"] = From
    if To:
        body_data["to"] = To

    # Log call details
    if CallUUID:
        print(f"Plivo inbound call: {From} → {To}, UUID: {CallUUID}")
        if body_data:
            print(f"Body data: {body_data}")

    # Validate environment configuration
    env = os.getenv("ENV", "local").lower()
    if env == "production":
        if not os.getenv("AGENT_NAME") or not os.getenv("ORGANIZATION_NAME"):
            raise HTTPException(
                status_code=500,
                detail="AGENT_NAME and ORGANIZATION_NAME must be set for production deployment",
            )

    # Get request host and construct WebSocket URL with body data
    host = request.headers.get("host")
    if not host:
        raise HTTPException(status_code=400, detail="Unable to determine server host")

    websocket_url = get_websocket_url(host, body_data if body_data else None)
    plivo_num=os.getenv("PLIVO_PHONE_NUMBER")
    human_num=os.getenv("HUMAN_PHONE_NUMBER")
    
    # Build XML without extraHeaders (using query parameters instead)
    xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<Response>
    <Speak> The stream has started.</Speak>
    <Stream bidirectional="true" keepCallAlive="true" contentType="audio/x-mulaw;rate=8000">
        {websocket_url}
    </Stream>
    <Speak> The stream has ended.</Speak>
   
</Response>"""
    print(f"Generated XML: {xml}")
    return Response(content=xml, media_type="application/xml")

@app.post("/transfer-xml")
async def transfer_xml(request: Request): #you get the raw websocket data same as start_call
    host = request.headers.get("host")
    form = await request.form()          
    
    
    #https://www.plivo.com/docs/voice/xml/multiparty-call
    #call_uuid is the room's name and it must be unique
    #we're defining the role as customer
    #endMCP on Exit closes the room if the caller hangs up 
    call_uuid = form.get("CallUUID")
    
    xml = f"""<?xml version="1.0" encoding="UTF-8"?>
    <Response> 
        <Speak>Transferring your call now.</Speak>
        <MultiPartyCall role="customer" stayAlone="true" endMpcOnExit="true" statusCallbackUrl="https://{host}/mpc-events" statusCallbackEvents="mpc-state-changes,participant-state-changes">call-{call_uuid}</MultiPartyCall>
    </Response>"""
    return Response(content=xml, media_type="application/xml")

@app.get("/fake-human")
async def fakehuman(
    request: Request,
    # Optional Plivo parameters that are automatically passed by Plivo
    CallUUID: str = Query(None, description="Plivo call UUID"),
    From: str = Query(None, description="Caller's phone number"),
    To: str = Query(None, description="Called phone number"),
):
    """
    Returns XML for Plivo to start WebSocket streaming with call information

    Agent and organization names are configured via environment variables:
    - AGENT_NAME: Your deployed agent name
    - ORGANIZATION_NAME: Your Pipecat Cloud organization

    For local development, set ENV=local in your .env file.
    For production, set ENV=production with AGENT_NAME and ORGANIZATION_NAME.

    Optional parameters (automatically passed by Plivo):
    - CallUUID, From, To

    Example webhook URL: https://your-domain.com/
    """
    print("GET Plivo XML")

    # Create body data with phone numbers only
    body_data = {}

    # Always include phone numbers if available
    if From:
        body_data["from"] = From
    if To:
        body_data["to"] = To

    # Log call details
    if CallUUID:
        print(f"Plivo inbound call: {From} → {To}, UUID: {CallUUID}")
        if body_data:
            print(f"Body data: {body_data}")

    # Validate environment configuration
    env = os.getenv("ENV", "local").lower()
    if env == "production":
        if not os.getenv("AGENT_NAME") or not os.getenv("ORGANIZATION_NAME"):
            raise HTTPException(
                status_code=500,
                detail="AGENT_NAME and ORGANIZATION_NAME must be set for production deployment",
            )

    # Get request host and construct WebSocket URL with body data
    host = request.headers.get("host")
    
    if not host:
        raise HTTPException(status_code=400, detail="Unable to determine server host")

    websocket_url = get_websocket_url(host, body_data if body_data else None)
    plivo_num=os.getenv("PLIVO_PHONE_NUMBER")
    human_num=os.getenv("HUMAN_PHONE_NUMBER")
    
    # Build XML without extraHeaders (using query parameters instead)
    xml = f"""<?xml version="1.0" encoding="UTF-8"?>
    <Response>
        <Speak> Hi this is the human agent. This simulates a human speaking. There will be a pause before the agent hangs up.</Speak>
        <Wait length = "10"/>
        <Speak> Human agent hanging up now. </Speak>
    </Response>"""
    print(f"Generated XML: {xml}")
    return Response(content=xml, media_type="application/xml")

@app.post("/mpc-events")
async def mpc_events(request: Request):
    form = await request.form()
    # print(f"MPC_EVENT {dict(form)}") #prints every field plivo sends
    return Response()

@app.post("/dial-action")
async def dial_action(
    request : Request # tells API to give you the full request object
):    
   
    
    status = form.get("DialStatus") #the Dial Action URL Parameters defined in https://www.plivo.com/docs/voice/xml/routing
    rang = form.get("DialRingStatus")
    hangupCause = form.get("DialHangupCause")
    ALegUUID = form.get("DialALegUUID")
    BLegUUID = form.get("DialBLegUUID")
    
    if status == "completed":
        xml = f"""<?xml version="1.0" encoding="UTF-8"?>
            <Response> 
                <Speak> The call is ending. Thank you. </Speak>
            </Response>"""
    else:
        xml = f"""<?xml version="1.0" encoding="UTF-8"?>
            <Response> 
                <Speak> Sorry something has gone wrong. Ending the call. </Speak>
            </Response>"""
    return Response(content = xml, media_type="application/xml")

@app.post("/dial-events")
async def dial_status(
    request : Request # tells API to give you the full request object
):    
    form = await request.form() # form data converted into dictionary-like object, and wait for this to finish 
    
    action = form.get("DialStatus") #the Dial Action URL Parameters defined in https://www.plivo.com/docs/voice/xml/routing
    BStatus = form.get("DialBLegStatus")
    ALegUUID = form.get("DialALegUUID")
    BLegUUID = form.get("DialBLegUUID")
    BDuration = form.get("DialBLegDuration")
    BBillDuration = form.get("DialBLegBillDuration")
    BFrom = form.get("DialBLegFrom")
    BTo = form.get("DialBLegTo")
    BHangupCauseName = form.get("DialBLegHangupCauseName")
    BHangupCauseCode = form.get("DialBLegHangupCauseCode")
    BHangupSource = form.get("DialBLegHangupSource")
     
    print(f"DIAL_EVENT action={action} BStatus={BStatus} ALegUUID={ALegUUID} BLegUUID={BLegUUID} BDuration={BDuration} BBillDuration={BBillDuration} BFrom={BFrom} BTo={BTo} BHangupCauseName={BHangupCauseName} BHangupCauseCode={BHangupCauseCode} BHangupSource={BHangupSource}")
    
    return Response() #return Reponse without an xml 
        
@app.websocket("/ws")
async def websocket_endpoint(
    websocket: WebSocket,
    body: str = Query(None),
    serviceHost: str = Query(None),
):
    """Handle WebSocket connections for inbound calls."""
    await websocket.accept()
    print("WebSocket connection accepted for inbound call")

    print(f"Received query params - body: {body}, serviceHost: {serviceHost}")

    # Decode body parameter if provided
    body_data = {}
    if body:
        try:
            # Base64 decode the JSON (it was base64-encoded in the webhook handler)
            decoded_json = base64.b64decode(body).decode("utf-8")
            body_data = json.loads(decoded_json)
            print(f"Decoded body data: {body_data}")
        except Exception as e:
            print(f"Error decoding body parameter: {e}")
    else:
        print("No body parameter received")

    try:
        # Import the bot function from the bot module
        from pipecat.runner.types import WebSocketRunnerArguments

        from bot import bot

        # Create runner arguments and run the bot
        runner_args = WebSocketRunnerArguments(websocket=websocket)
        runner_args.handle_sigint = False

        # TODO: When WebSocketRunnerArguments supports body, add it here:
        # runner_args = WebSocketRunnerArguments(websocket=websocket, body=body_data)

        await bot(runner_args) #runs the runner and gives it the raw WebSocket arguments

    except Exception as e:
        print(f"Error in WebSocket endpoint: {e}")
        await websocket.close()


if __name__ == "__main__":
    # Run the server on port 7860
    # Use with ngrok: ngrok http 7860
    uvicorn.run(app, host="0.0.0.0", port=7860)
