# Plivo Project 1: hand a bot call to a human

A voice bot that answers a Plivo call. If you ask for a person, it passes the call to a human.

It uses Pipecat, Deepgram (speech to text), Google Gemini (the brain) and Koyal (the voice). You can interrupt it while it talks.

The handoff is built three ways, one folder each:

- `dial-xml`: a new `<Dial>`
- `transfer-api`: the Transfer API
- `multi-party-call`: a MultiPartyCall

`plivo-chatbot-example` is the bot with no handoff. The `-hindi` folders use a Hindi voice.

## You need

- Python 3.11+ and [uv](https://docs.astral.sh/uv/)
- [ngrok](https://ngrok.com/download)
- A Plivo account with two numbers: one for the bot, one for the "human"
- Deepgram and Google API keys

## Set up

```sh
cd project_1/transfer-api/inbound
uv sync
cp env.example .env
```

Fill in `.env`:

```
DEEPGRAM_API_KEY=
GOOGLE_API_KEY=
PLIVO_AUTH_ID=
PLIVO_AUTH_TOKEN=
PLIVO_PHONE_NUMBER=     # the bot's number
HUMAN_PHONE_NUMBER=     # the human's number
PUBLIC_HOST=            # your ngrok address, without https://
ENV=local
```

Don't commit `.env`.

## Run

1. Start ngrok:

   ```sh
   ngrok http 7860
   ```

2. Start the server in another terminal:

   ```sh
   uv run server.py
   ```

3. In the Plivo console, make an application with the Answer URL `https://<ngrok address>/` (GET) and link the bot's number to it.

4. For the human, use your own second phone, or make a second application with the Answer URL `https://<ngrok address>/fake-human` (GET) and link the second number to it.

5. Call the bot's number. Chat with it, then say "let me talk to a person".

## If something breaks

- Call fails right away: check that ngrok and the server are running and the Answer URL is right.
- Changed the code: restart the server.
- New ngrok address: update it in Plivo and in `.env`.
