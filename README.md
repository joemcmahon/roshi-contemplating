# Roshi

Roshi is a Zen master who lives in RadioSpiral's Discord. He replies only in haiku: exactly
5-7-5 syllables, every time. His images come from two worlds side by side: classical Zen
(moon, frost, crane, cedar, temple bell, empty bowl, the seasons) and RadioSpiral's own
(drone, static, long tones, the needle, the night stream, headphones, listeners in the dark).
Brian Eno's Oblique Strategies are part of his vocabulary.

He answers when he's addressed: an @mention, a DM, or a message that starts with his name.
If his name only comes up in passing, he sometimes answers. Ask him for an "oblique strategy"
and one will turn up in the haiku.

## How the haiku are made

No LLM is involved. Words live in YAML (`data/lexicon/*.yml`), with their forms, theme tags,
and what each noun can do. Line shapes (`data/shapes.yml`) are slot patterns such as
`the {noun} {verb} {place}`, and the generator fills each line to exactly 5 or 7 syllables,
counted with the CMU Pronouncing Dictionary (`data/overrides.yml` covers words it lacks).
Words in a message nudge the haiku toward matching themes, and recent lines are not reused.

To see how large the space of possible haiku is:

    python tools/space.py

To add words, edit the YAML and run the tests: a word with no known syllable count fails
loudly at load time, so add it to `data/overrides.yml` with the count you'd say aloud.

# Running Roshi

Create a Discord bot. It should have
 - Public bot
 - Presence intent
 - Message content intent

Copy its token into `.env` as the value of `DISCORD_BOT_TOKEN` (see `.env.example`), and do
`docker compose up --build` to launch him. Invite him to your Discord and he'll sit quietly
in every channel until someone speaks to him.

Logging defaults to INFO: startup, Roshi's replies and errors. Set `LOG_LEVEL=DEBUG` in `.env`
only while debugging, because it logs every message Roshi can see. Docker keeps at most about
30 MB of logs (`docker-compose.yml`).

For development:

    python -m venv .venv
    .venv/bin/python -m pip install -r requirements-dev.txt
    .venv/bin/python -m pytest -q

# A word of advice

A bot like this sees every message, and every user can address him. Keep what he does
small and predictable. You probably shouldn't, for instance, hook him up to an LLM and
allow arbitrary queries.
