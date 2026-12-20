import unittest

from sc1track.audio_output import WindowsAudioOutput, frames_to_pcm16


class AudioOutputTests(unittest.TestCase):
    def test_frames_are_interleaved_little_endian_signed_16_bit(self):
        payload = frames_to_pcm16([(1, -2), (32767, -32768)])
        self.assertEqual(payload, b"\x01\x00\xfe\xff\xff\x7f\x00\x80")

    def test_frames_are_clamped_to_signed_16_bit_range(self):
        payload = frames_to_pcm16([(50000, -50000)])
        self.assertEqual(payload, b"\xff\x7f\x00\x80")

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
