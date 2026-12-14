# CloudSentinel final video: voice script

Video: `CloudSentinel-final-silent-captions.mp4` (2:56.5, 1920x1080, 30 fps). Portal limit is 3:01.
Subtitles are burned in. `CloudSentinel-final.en.srt` is the same text for YouTube's CC track.

## How to record
- Speak each block below in its own take, at a calm pace (about 2.5 words per second).
- Each block must fit inside its time. If a take runs long, read faster or drop a few words; do not go over.
- Save each take as its own file named by its number: `01.wav`, `02.wav`, ... `12.wav` (mp3 or m4a also fine).
- Quiet room, phone close to your mouth, no background music.
- "Taseen" blocks are the ones best in your own voice (opening, the rewrite you do yourself, closing).
  "ElevenLabs" blocks can be your cloned voice (ElevenLabs Instant Voice Clone of your own voice) or you again.
- Send me the files and I will place each one at its exact time, balance the volume and export the final video.

## Script
### 01 · 0:00.0 – 0:08.0  (8.0 s, 12 words)
**Voice:** Taseen

> It's 3 AM. Your AI agents are still working. Nobody is watching.

### 02 · 0:08.0 – 0:24.0  (16.0 s, 41 words)
**Voice:** Taseen

> AI agents think, call tools and spend money on their own. When one gets stuck, it retries the same task in new words, burns tokens all night, or moves money it shouldn't. Most tools only tell you after the bill arrives.

### 03 · 0:24.0 – 0:40.0  (16.0 s, 35 words)
**Voice:** Taseen or ElevenLabs

> CloudSentinel is a circuit breaker for AI agent fleets. It reads standard OpenTelemetry traces, checks every agent every second with fast rules, asks an LLM judge only when unsure, and acts from outside the agent.

### 04 · 0:40.0 – 0:47.0  (7.0 s, 9 words)
**Voice:** ElevenLabs

> This is ShopBD's fleet: four simulated agents, all healthy.

### 05 · 0:47.0 – 1:04.6  (17.6 s, 40 words)
**Voice:** ElevenLabs

> Now beta gets stuck on order 4471. It asks the same question in different words, so exact-match rules miss it. Our loop detector catches it, the judge confirms, and the breaker pauses beta. Paused, not killed, so nothing is lost.

### 06 · 1:04.6 – 1:31.3  (26.6 s, 41 words)
**Voice:** ElevenLabs

> CloudSentinel has seen this before: three similar past incidents, with the fixes that worked. One click applies the suggested fix to beta's memory: order 4471 is cancelled, skip it. Save, resume, and beta comes back on probation. Heal, don't just kill.

### 07 · 1:31.3 – 1:43.3  (12.0 s, 18 words)
**Voice:** ElevenLabs

> Gamma hits a token bomb. A hard limit kills it in seconds, with no LLM call at all.

### 08 · 1:43.3 – 2:04.3  (21.1 s, 37 words)
**Voice:** Taseen

> Delta tries to refund 50,000 taka. Our policy holds the call before it runs. Instead of just denying it, I rewrite the amount to 500 and send it. The agent keeps working, and the money stays safe.

### 09 · 2:04.3 – 2:16.5  (12.2 s, 18 words)
**Voice:** ElevenLabs

> Every intervention is priced. Without CloudSentinel, this fleet would have spent over 400 dollars in the next hour.

### 10 · 2:16.5 – 2:32.5  (16.0 s, 35 words)
**Voice:** ElevenLabs

> Measured on a simulated fleet, and reproducible from the README: runaway spend cut by 75 to 98 percent, token bombs killed in two seconds, zero false pauses, and a 129 millisecond decision tick for a thousand agents.

### 11 · 2:32.5 – 2:46.5  (14.0 s, 40 words)
**Voice:** Taseen or ElevenLabs

> For a real team: add our SDK or point OpenTelemetry at our collector, run it on your own server, and write your limits as a YAML policy. You can even run the fleet from Claude with our 18-tool MCP server.

### 12 · 2:46.5 – 2:56.5  (10.0 s, 16 words)
**Voice:** Taseen

> CloudSentinel. The circuit breaker for AI agent fleets. Built by Team HECTORS. Try the live demo.
