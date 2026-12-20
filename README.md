# SC1TRACK

SC1TRACK is a Python desktop tracker for the Moonlight SC1 sound chip.

## Current foundation

- 22-channel SC1 layout
- 16-step pattern page with 64-step patterns
- Pulse, triangle, sawtooth, noise, and 4-operator FM sequencing
- Per-channel volume and stereo pan
- Eight FM algorithms and editable operator parameters in the playback engine
- JSON project save/load
- 32 kHz stereo WAV export through the Moonlight SC1 emulator
- Windows desktop interface built with Tkinter
- Dedicated PCM channels are reserved in the project format; sample editing and playback integration are planned for a later milestone

## Requirements

- Python 3.10 or newer
- Tkinter
- Moonlight SC1 package

Install from the repository root:

```powershell
python -m pip install -e .
```

Launch:

```powershell
sc1track
```

The Moonlight SC1 package is installed from the SC1 emulator repository as a project dependency.

## Project format

SC1TRACK projects use readable JSON files with the `.sc1t` extension. They store tempo, pattern length, channel settings, note events, and FM operator settings.

## Status

SC1TRACK is under active development. The initial application foundation provides pattern editing, project files, and WAV rendering. Audio-device streaming, sample editing, advanced effects, automation lanes, and full instrument management are not yet implemented.
