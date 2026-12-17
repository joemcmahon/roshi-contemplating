# Roshi

Roshi is a Zen master who lives in RadioSpiral's Discord. He speaks mostly in haiku: his own,
made fresh at exactly 5-7-5 syllables, or ones Mike has written for him. Now and then he
answers with a Spud-flavored one-liner instead. His images come from two worlds side by side: classical Zen
(moon, frost, crane, cedar, temple bell, empty bowl, the seasons) and RadioSpiral's own
(drone, static, long tones, the needle, the night stream, headphones, listeners in the dark).
Brian Eno's Oblique Strategies are part of his vocabulary.

He answers when he's addressed: an @mention, a DM, or a message that starts with his name.
If his name only comes up in passing, he sometimes answers. Ask him for an "oblique strategy"
and one will turn up in the haiku.

## For Mike: writing for Roshi

Three files in `data/` decide what Roshi says when he's addressed:

- **`haiku.txt`**: your haiku, one per line, with ` / ` between the three lines:

      old pond / a frog jumps in / sound of water

  Each one is used exactly as you write it: capitals, punctuation, syllable count. If one
  doesn't scan 5-7-5 by the dictionary, the log just notes it. Blank lines and lines
  starting with `#` are ignored.
- **`replies.txt`**: one-line replies, one per line, in Spud's spirit.
- **`mix.yml`**: how often each kind comes up. Starting point: generated haiku 50, your
  haiku 30, one-liners 20. The weights are relative, so change them freely. To add a new
  pool, add a line such as `- {kind: lines, file: goodnight.txt, weight: 5}` and create the file.

Haiku and replies are dealt like a shuffled deck: each one comes up once before any repeats.
A file with nothing in it gives its share to the others. A mistake in any of these files
never stops Roshi: the bad line is skipped and the log says which one.

Before a deploy, check your changes:

    python tools/check_pools.py

It lists any line Roshi will skip, notes haiku that don't scan, and shows each source with
its count and weight. Changes go live on the next deploy.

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
