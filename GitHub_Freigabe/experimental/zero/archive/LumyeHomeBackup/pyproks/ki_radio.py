import math
import random
import wave
import struct
import os
import time
import json
from pydub import AudioSegment

SAMPLE_RATE = 44100
SAMPLE_FOLDER = "samples"

# -------- Lade Konfiguration --------
def load_config():
    with open("radio_config.json", "r") as f:
        return json.load(f)

# -------- Lade zufälliges Sample --------
def load_random_sample():
    files = [f for f in os.listdir(SAMPLE_FOLDER) if f.endswith((".wav", ".mp3"))]
    if not files:
        return None

    file = random.choice(files)
    path = os.path.join(SAMPLE_FOLDER, file)
    print(f"🎧 Sample geladen: {file}")

    audio = AudioSegment.from_file(path)

    # maximal 15 Sekunden
    if len(audio) > 15000:
        start = random.randint(0, len(audio) - 15000)
        audio = audio[start:start+15000]

    # Gesang dämpfen (Mitten raus)
    audio = audio.low_pass_filter(300).high_pass_filter(3000)

    audio = audio.set_channels(1)
    audio = audio.set_frame_rate(SAMPLE_RATE)

    return audio

# -------- Synth Generator --------
def generate_synth(duration, config):
    frames = []

    scale = config["scale"]
    volume = config["volume"]

    base = random.choice(scale) / 2
    lead = random.choice(scale)

    for i in range(int(SAMPLE_RATE * duration)):
        t = i / SAMPLE_RATE

        bass = math.sin(2 * math.pi * base * t) * 0.4
        melody = math.sin(2 * math.pi * lead * t) * 0.6

        value = (bass + melody) * volume
        frames.append(int(value * 32767))

    return frames

# -------- Mix & Export --------
def generate_track(filename, config):
    duration = 6
    synth_frames = generate_synth(duration, config)

    sample = load_random_sample()

    wav = wave.open(filename, "w")
    wav.setparams((1, 2, SAMPLE_RATE, 0, "NONE", "not compressed"))

    for i in range(len(synth_frames)):
        sample_value = 0

        if sample and i < len(sample.get_array_of_samples()):
            sample_value = sample.get_array_of_samples()[i] * 0.4

        mixed = synth_frames[i] + int(sample_value)
        mixed = max(-32767, min(32767, mixed))

        wav.writeframes(struct.pack("h", mixed))

    wav.close()

# -------- Player --------
def play_audio(filename):
    os.system(f"termux-media-player play {filename}")

# -------- Main Loop --------
def main():
    print("📻 KI-Radio mit Sample-Engine gestartet")

    track_id = 0

    while True:
        config = load_config()
        filename = f"track_{track_id}.wav"

        generate_track(filename, config)
        play_audio(filename)

        track_id += 1
        time.sleep(0.5)

if __name__ == "__main__":
    main()
