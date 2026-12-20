class StereoEffects:
    def __init__(self, delay_mix=0, reverb_mix=0, chorus_mix=0):
        self.delay_mix = max(0, min(255, int(delay_mix)))
        self.reverb_mix = max(0, min(255, int(reverb_mix)))
        self.chorus_mix = max(0, min(255, int(chorus_mix)))
        self.delay_buffer = [(0, 0)] * 8000
        self.delay_position = 0
        self.reverb_buffers = [[(0, 0)] * size for size in (1493, 2111, 2683)]
        self.reverb_positions = [0, 0, 0]
        self.chorus_buffer = [(0, 0)] * 256
        self.chorus_position = 0
        self.chorus_phase = 0

    @staticmethod
    def _clamp(value):
        return max(-32768, min(32767, int(value)))

    def process(self, frames):
        if not (self.delay_mix or self.reverb_mix or self.chorus_mix):
            return frames
        output = []
        for left, right in frames:
            wet_left = 0
            wet_right = 0
            if self.delay_mix:
                delayed_left, delayed_right = self.delay_buffer[self.delay_position]
                self.delay_buffer[self.delay_position] = (
                    self._clamp(left + delayed_left * 112 // 255),
                    self._clamp(right + delayed_right * 112 // 255),
                )
                self.delay_position = (self.delay_position + 1) % len(self.delay_buffer)
                wet_left += delayed_left
                wet_right += delayed_right
            if self.reverb_mix:
                feedback_left = 0
                feedback_right = 0
                for index, buffer in enumerate(self.reverb_buffers):
                    position = self.reverb_positions[index]
                    echo_left, echo_right = buffer[position]
                    feedback_left += echo_left
                    feedback_right += echo_right
                    buffer[position] = (
                        self._clamp(left + echo_left * 150 // 255),
                        self._clamp(right + echo_right * 150 // 255),
                    )
                    self.reverb_positions[index] = (position + 1) % len(buffer)
                wet_left += feedback_left // 3
                wet_right += feedback_right // 3
            if self.chorus_mix:
                depth = 48
                triangle = self.chorus_phase if self.chorus_phase < 128 else 255 - self.chorus_phase
                delay = 16 + triangle * depth // 127
                read_position = (self.chorus_position - delay) % len(self.chorus_buffer)
                chorus_left, chorus_right = self.chorus_buffer[read_position]
                self.chorus_buffer[self.chorus_position] = (left, right)
                self.chorus_position = (self.chorus_position + 1) % len(self.chorus_buffer)
                self.chorus_phase = (self.chorus_phase + 1) & 255
                wet_left += chorus_left
                wet_right += chorus_right
            left_out = left + wet_left * max(self.delay_mix, self.reverb_mix, self.chorus_mix) // 255
            right_out = right + wet_right * max(self.delay_mix, self.reverb_mix, self.chorus_mix) // 255
            if self.delay_mix and self.reverb_mix and self.chorus_mix:
                left_out = left + (
                    (self.delay_buffer[(self.delay_position - 1) % len(self.delay_buffer)][0] * self.delay_mix)
                    + (wet_left * self.reverb_mix)
                    + (wet_right * 0)
                ) // 255
                right_out = right + (
                    (self.delay_buffer[(self.delay_position - 1) % len(self.delay_buffer)][1] * self.delay_mix)
                    + (wet_right * self.reverb_mix)
                ) // 255
            output.append((self._clamp(left_out), self._clamp(right_out)))
        return output
