import tempfile
import unittest
import wave
from pathlib import Path

from sc1track.audio_output import WaveRecorder, WindowsAudioOutput, frames_to_pcm16


class AudioOutputTests(unittest.TestCase):
    def test_frames_are_interleaved_little_endian_signed_16_bit(self):
        payload = frames_to_pcm16([(1, -2), (32767, -32768)])
        self.assertEqual(payload, b"\x01\x00\xfe\xff\xff\x7f\x00\x80")

    def test_frames_are_clamped_to_signed_16_bit_range(self):
        payload = frames_to_pcm16([(50000, -50000)])
        self.assertEqual(payload, b"\xff\x7f\x00\x80")

    def test_wave_recorder_writes_stereo_pcm16(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "recording.wav"
            recorder = WaveRecorder(path, 32000)
            recorder.write(frames_to_pcm16([(1000, -1000), (2000, -2000)]))
            recorder.close()
            with wave.open(str(path), "rb") as recorded:
                self.assertEqual(recorded.getnchannels(), 2)
                self.assertEqual(recorded.getsampwidth(), 2)
                self.assertEqual(recorded.getframerate(), 32000)
                self.assertEqual(recorded.getnframes(), 2)
                self.assertEqual(recorded.readframes(2), frames_to_pcm16([(1000, -1000), (2000, -2000)]))

    def test_audio_output_requires_two_buffers(self):
        with self.assertRaises(ValueError):
            WindowsAudioOutput(buffer_count=1)

    def test_audio_output_validates_chunk_size(self):
        with self.assertRaises(ValueError):
            WindowsAudioOutput(chunk_frames=0)

    def test_audio_output_validates_sample_rate(self):
        with self.assertRaises(ValueError):
            WindowsAudioOutput(sample_rate=0)


if __name__ == "__main__":
    unittest.main()
