# Garage Gossip – car skit factory

Makes vertical YouTube Shorts: cartoon cars, voiced dialogue (Kokoro TTS, runs locally, free),
word-by-word captions, original procedural music and sound effects. Nothing needs licensing.

## Setup (once)
    pip install kokoro-onnx soundfile cairocffi numpy    # also needs ffmpeg installed
    mkdir -p models
    curl -L -o models/kokoro.onnx https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.int8.onnx
    curl -L -o models/voices.bin  https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin

## Make an episode
    python3 render.py episodes/ep01_ev_vs_300k.json          # -> out/ep01_ev_vs_300k.mp4
    python3 render.py episodes/ep01_ev_vs_300k.json --still 5 # preview one frame at 5s
    CHANNEL_TAG=@YourHandle python3 render.py ...             # change the on-screen handle

## Episode file format
    {
      "title": "Text in the top banner",
      "scene": "parking_lot | snow_lot | garage | street | car_wash | gas_station",
      "props": ["speedbump"],              (optional)
      "wear": {"rusty": ["bow"]},          (optional) per-car accessories: bow, snowcap, snowpile, platecover
      "cast": ["rusty", "volt"],           1-3 on-screen cars, left to right
      "music": "funky | chill | sneaky | bouncy | winter",
      "music_seed": 11,                    change for a different tune
      "start_emotions": {"volt": "smug"},
      "lines": [
        {"who": "volt", "emotion": "smug", "text": "...",
         "sfx_before": "rev", "sfx_after": "stall", "react": {"rusty": "shocked"}, "pause": 0.3,
         "wear_off": {"rusty": ["bow"]}, "wear_on": {}}   (optional: take accessories off / put on when the line starts)
      ]
    }
Emotions: neutral smug angry shocked sad happy panic tired dead proud
SFX: rev horn crank start stall scrape screech beep boing powerdown chime spray thud
Cast (edit in cast.py): rusty, volt, dave, brenda, turbo, al (Nissan Altima), joe (off-screen mechanic), ai (off-screen car assistant)
Car extras: rust dent lightbar roofbar bullbar roofrack babysign spoiler stripes splitter tint donut

## Keeping it monetizable
YouTube demonetizes "generic, repetitive or template-based" channels. Protect yourself:
- Every episode needs a NEW premise and punchline. Don't just reword old ones.
- Let characters develop: running gags (Gary the mushroom, Brenda's goat, Rusty's zip ties).
- Read comments and write episodes from what viewers ask for. That's your human input.
- Add a new scene or character every few weeks.

## Voices and look (v2)
- Voices in cast.py can be blends: `"am_michael*0.7+am_fenrir*0.3"`, plus a `pitch` in semitones.
- Each line's `emotion` also shapes delivery (pitch and speed), and excited lines get extra energy.
  Write excited lines with "!" and interjections ("Wait!", "Bro!", "Oh no!") for the liveliest read.
- Cars use 3D shading (glossy bodies, tyres, soft shadows); backgrounds have depth blur and camera parallax.
