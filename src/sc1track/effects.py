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
        self.chorus_clock = 0

    @staticmethod
    def _clamp(value):
        return max(-32768, min(32767, int(value)))

    def process(self, frames):
        if not (self.delay_mix or self.reverb_mix or self.chorus_mix):
            return frames
        output = []
        for left, right in frames:
            delay_left = delay_right = 0
            reverb_left = reverb_right = 0
            chorus_left = chorus_right = 0
            if self.delay_mix:
                delay_left, delay_right = self.delay_buffer[self.delay_position]
                self.delay_buffer[self.delay_position] = (
                    self._clamp(left + delay_left * 112 // 255),
                    self._clamp(right + delay_right * 112 // 255),
                )
                self.delay_position = (self.delay_position + 1) % len(self.delay_buffer)
            if self.reverb_mix:
                sum_left = sum_right = 0
                for index, buffer in enumerate(self.reverb_buffers):
                    position = self.reverb_positions[index]
                    echo_left, echo_right = buffer[position]
                    sum_left += echo_left
                    sum_right += echo_right
                    buffer[position] = (
                        self._clamp(left + echo_left * 150 // 255),
                        self._clamp(right + echo_right * 150 // 255),
                    )
                    self.reverb_positions[index] = (position + 1) % len(buffer)
                reverb_left = sum_left // 3
                reverb_right = sum_right // 3
            if self.chorus_mix:
                triangle = self.chorus_phase if self.chorus_phase < 128 else 255 - self.chorus_phase
                delay = 16 + triangle * 48 // 127
                read_position = (self.chorus_position - delay) % len(self.chorus_buffer)
                chorus_left, chorus_right = self.chorus_buffer[read_position]
                self.chorus_buffer[self.chorus_position] = (left, right)
                self.chorus_position = (self.chorus_position + 1) % len(self.chorus_buffer)
                self.chorus_clock += 1
                if self.chorus_clock >= 128:
                    self.chorus_clock = 0
                    self.chorus_phase = (self.chorus_phase + 1) & 255
            left_out = left + delay_left * self.delay_mix // 255 + reverb_left * self.reverb_mix // 255 + chorus_left * self.chorus_mix // 255
            right_out = right + delay_right * self.delay_mix // 255 + reverb_right * self.reverb_mix // 255 + chorus_right * self.chorus_mix // 255
            output.append((self._clamp(left_out), self._clamp(right_out)))
        return output
