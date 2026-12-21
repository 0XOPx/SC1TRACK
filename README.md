# SC1TRACK

SC1TRACK is a Python desktop tracker for the Moonlight SC1 sound chip.

## Features

- 22-channel SC1 layout: pulse, triangle, sawtooth, PCM16, noise, and six 4-operator FM voices
- Adjustable 1–256-step patterns displayed as 16-step pages
- Pattern bank with create, clone, copy, paste, rename, and delete operations
- Pattern note editing with up to 200 undo and redo steps
- Song arrangement order with repeated pattern entries
- Per-channel volume, stereo pan, and pulse duty configuration
- Per-note event volume
- Per-event pitch offset, pan, volume, vibrato, tremolo, and arpeggio commands
- Integer stereo master delay, reverb, and chorus processing with adjustable mix levels
- Per-step channel volume and pan automation
- Eight FM algorithms
- Four independently configurable FM operators per instrument
- Per-operator multiplier, detune, output level, and ADSR envelope
- Multiple FM instruments with per-note instrument assignment
- PCM WAV import for dedicated channels 7–12
- PCM waveform display with clickable loop-point selection, trimming, integer normalization, and sample clearing
- 8-bit and 16-bit PCM WAV source import, converted to signed 16-bit sample data
- PCM sample-rate validation from 8 kHz through 32 kHz
- Optional PCM looping with editable loop start and end boundaries
- Noise trigger gating per tracker step
- On-screen note keyboard
- Queued double-buffer stereo playback through the Windows waveOut audio API
- WAV recording of completed audio buffers during playback
- JSON project save/load with the `.sc1t` extension
- Project validation for channel layouts, notes, instruments, automation, PCM data, and arrangement references
- Atomic project saves to protect existing files from interrupted or invalid saves
- 32 kHz stereo WAV export through the Moonlight SC1 emulator, streamed one pattern step at a time and written atomically to protect existing exports
- Tkinter desktop interface
- Standard-library application code apart from the SC1 emulator package

## Requirements

- Windows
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

## PCM workflow

The PCM toolbar also provides **Waveform**, **Trim to loop points**, **Normalize**, and **Clear sample**. The waveform editor lets you set loop start with the left mouse button and loop end with the right mouse button, then apply the points or trim to the selected range. Trimming destructively keeps the selected sample range. Normalization scales the sample peak to the signed 16-bit range. Clearing removes the sample and its current-pattern trigger events from the selected PCM channel.


1. Select a dedicated PCM channel from 7 through 12.
2. Import a WAV file with a sample rate between 8,000 and 32,000 Hz.
3. Enable looping if the sample should repeat.
4. Place events on the corresponding PCM channel row.
5. Export the song arrangement, play it, or use **Record WAV** to capture the audio as it finishes playing through the Windows output queue.

The importer currently accepts uncompressed 8-bit or 16-bit PCM WAV files. Stereo input is downmixed to mono for the SC1 PCM channel.

## FM instruments

Open **FM Instruments** to manage instruments. Each instrument has one of eight algorithms and four operators. Each operator has its own multiplier, detune, output level, attack, decay, sustain, and release values.

Select an FM instrument in the main toolbar before placing notes on channels 17–22. The selected instrument index is stored in each FM note event.

## Patterns and arrangement

Set pattern length from 1 to 256 steps. Use **New pattern** to create an empty pattern, **Clone pattern** to duplicate the current pattern, **Rename pattern** to rename it, and the pattern navigation buttons to switch between patterns. **Add to song** appends the current pattern to the arrangement. Repeated entries are supported. **Remove from song** removes the final arrangement entry.

WAV export and playback follow the song arrangement rather than exporting only the currently selected pattern.

## Master effects

Open **Master FX** to set delay, reverb, and chorus mix levels from 0 to 255. These are tracker-side stereo master effects applied to rendered WAV exports and playback. Their timing and feedback values are software effect defaults, not confirmed SC1 hardware register specifications.

## Event effects

Choose an event effect in the main toolbar before placing a note. `PITCH` applies a semitone offset from -127 to +127, `PAN` sets the event pan from 0 (left) to 255 (right), and `VOLUME` sets event volume from 0 to 255. `NONE` uses the event velocity and channel pan defaults.

## Automation

The Channel Setup window configures base channel volume, pan, and pulse duty. The Automation window sets per-step channel volume and pan values. Values are applied at the start of the selected step and return to the channel defaults at the next step unless another automation point is present.

## Project format

SC1TRACK projects are readable JSON files with the `.sc1t` extension. They store channel configuration, events, instruments, PCM sample data, automation, pattern data, and song arrangement order. Older single-pattern project files are loaded as a one-pattern arrangement. Project data is validated before use, rendering, and saving. Project saves and WAV exports write temporary files and replace their destinations only after the new data has been written successfully. WAV export processes one pattern step at a time to avoid buffering the entire song in memory.

## Current limitations

- Playback renders the arrangement before sending queued stereo blocks to the Windows audio device. Two device buffers are kept queued to reduce gaps between chunks; this is not live synthesis during sequencing. **Record WAV** writes each completed playback buffer to a WAV file. If playback is stopped early, only fully completed buffers are recorded.
- PCM editing includes a basic waveform display, clickable loop-point selection, destructive trimming, normalization, and sample clearing. It is not a full non-destructive audio editor.
- Automation currently supports per-step volume and pan values. Curves, interpolation, pitch automation, and recording automation are not implemented.
- Master delay, reverb, and chorus are tracker-side stereo processing, not per-channel SC1 hardware effects. Their parameters are software defaults rather than confirmed hardware specifications.
- FM6's special 4-bit PCM hardware quirk is not yet exposed in the tracker.
- Project replacement stops active playback before switching data. Failed project loads leave the current project intact.
- Tests are included and run through GitHub Actions on pushes and pull requests. A green run must be confirmed in the Actions tab before treating a change as verified.
