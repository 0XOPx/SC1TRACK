import ctypes
import threading
import time
import wave


WHDR_DONE = 1
WAVE_MAPPER = 0xFFFFFFFF


class WAVEFORMATEX(ctypes.Structure):
    _fields_ = [
        ("wFormatTag", ctypes.c_ushort),
        ("nChannels", ctypes.c_ushort),
        ("nSamplesPerSec", ctypes.c_uint),
        ("nAvgBytesPerSec", ctypes.c_uint),
        ("nBlockAlign", ctypes.c_ushort),
        ("wBitsPerSample", ctypes.c_ushort),
        ("cbSize", ctypes.c_ushort),
    ]


class WAVEHDR(ctypes.Structure):
    _fields_ = [
        ("lpData", ctypes.c_void_p),
        ("dwBufferLength", ctypes.c_uint),
        ("dwBytesRecorded", ctypes.c_uint),
        ("dwUser", ctypes.c_size_t),
        ("dwFlags", ctypes.c_uint),
        ("dwLoops", ctypes.c_uint),
        ("lpNext", ctypes.c_void_p),
        ("reserved", ctypes.c_size_t),
    ]


def frames_to_pcm16(frames):
    payload = bytearray()
    for left, right in frames:
        payload.extend(max(-32768, min(32767, int(left))).to_bytes(2, "little", signed=True))
        payload.extend(max(-32768, min(32767, int(right))).to_bytes(2, "little", signed=True))
    return bytes(payload)


class WaveRecorder:
    def __init__(self, path, sample_rate=32000):
        self.file = wave.open(str(path), "wb")
        self.file.setnchannels(2)
        self.file.setsampwidth(2)
        self.file.setframerate(sample_rate)

    def write(self, payload):
        self.file.writeframesraw(payload)

    def close(self):
        if self.file is not None:
            self.file.close()
            self.file = None


class WindowsAudioOutput:
    def __init__(self, sample_rate=32000, chunk_frames=4096, buffer_count=2):
        if sample_rate <= 0:
            raise ValueError("Sample rate must be positive")
        if chunk_frames < 1:
            raise ValueError("Chunk size must be at least one frame")
        if buffer_count < 2:
            raise ValueError("At least two audio buffers are required")
        self.sample_rate = sample_rate
        self.chunk_frames = chunk_frames
        self.buffer_count = buffer_count
        self.stop_event = threading.Event()
        self.finished_event = threading.Event()
        self.thread = None
        self.error = None
        self.winmm = None
        self.handle = ctypes.c_void_p()
        self.record_path = None

    @property
    def is_playing(self):
        return self.thread is not None and self.thread.is_alive() and not self.finished_event.is_set()

    def play(self, frames, record_path=None):
        self.stop()
        self.stop_event.clear()
        self.finished_event.clear()
        self.error = None
        self.record_path = record_path
        self.thread = threading.Thread(target=self._run, args=(frames,), daemon=True)
        self.thread.start()

    def _configure_api(self):
        self.winmm = ctypes.WinDLL("winmm")
        self.winmm.waveOutOpen.argtypes = [
            ctypes.POINTER(ctypes.c_void_p),
            ctypes.c_uint,
            ctypes.POINTER(WAVEFORMATEX),
            ctypes.c_size_t,
            ctypes.c_size_t,
            ctypes.c_uint,
        ]
        self.winmm.waveOutOpen.restype = ctypes.c_uint
        self.winmm.waveOutPrepareHeader.argtypes = [ctypes.c_void_p, ctypes.POINTER(WAVEHDR), ctypes.c_uint]
        self.winmm.waveOutPrepareHeader.restype = ctypes.c_uint
        self.winmm.waveOutWrite.argtypes = [ctypes.c_void_p, ctypes.POINTER(WAVEHDR), ctypes.c_uint]
        self.winmm.waveOutWrite.restype = ctypes.c_uint
        self.winmm.waveOutUnprepareHeader.argtypes = [ctypes.c_void_p, ctypes.POINTER(WAVEHDR), ctypes.c_uint]
        self.winmm.waveOutUnprepareHeader.restype = ctypes.c_uint
        self.winmm.waveOutReset.argtypes = [ctypes.c_void_p]
        self.winmm.waveOutReset.restype = ctypes.c_uint
        self.winmm.waveOutClose.argtypes = [ctypes.c_void_p]
        self.winmm.waveOutClose.restype = ctypes.c_uint

    def _submit_buffer(self, frames, start, pending):
        chunk = frames[start:start + self.chunk_frames]
        if not chunk:
            return start
        payload = frames_to_pcm16(chunk)
        buffer = ctypes.create_string_buffer(payload)
        header = WAVEHDR(ctypes.cast(buffer, ctypes.c_void_p), len(payload), 0, 0, 0, 0, None, 0)
        size = ctypes.sizeof(WAVEHDR)
        result = self.winmm.waveOutPrepareHeader(self.handle, ctypes.byref(header), size)
        if result:
            raise OSError(f"Windows audio buffer preparation failed (code {result})")
        pending.append((header, buffer, payload))
        result = self.winmm.waveOutWrite(self.handle, ctypes.byref(header), size)
        if result:
            raise OSError(f"Windows audio buffer submission failed (code {result})")
        return start + len(chunk)

    def _run(self, frames):
        pending = []
        reset_required = False
        recording = None
        try:
            if self.record_path is not None:
                recording = WaveRecorder(self.record_path, self.sample_rate)
            self._configure_api()
            audio_format = WAVEFORMATEX(1, 2, self.sample_rate, self.sample_rate * 4, 4, 16, 0)
            result = self.winmm.waveOutOpen(
                ctypes.byref(self.handle),
                WAVE_MAPPER,
                ctypes.byref(audio_format),
                0,
                0,
                0,
            )
            if result:
                raise OSError(f"Windows audio output could not open (code {result})")
            position = 0
            for _ in range(self.buffer_count):
                if self.stop_event.is_set():
                    break
                position = self._submit_buffer(frames, position, pending)
            while pending and not self.stop_event.is_set():
                header, buffer, payload = pending[0]
                if header.dwFlags & WHDR_DONE:
                    result = self.winmm.waveOutUnprepareHeader(
                        self.handle,
                        ctypes.byref(header),
                        ctypes.sizeof(WAVEHDR),
                    )
                    if result:
                        raise OSError(f"Windows audio buffer release failed (code {result})")
                    pending.pop(0)
                    if recording is not None:
                        recording.write(payload)
                    if position < len(frames) and not self.stop_event.is_set():
                        position = self._submit_buffer(frames, position, pending)
                else:
                    time.sleep(0.002)
        except Exception as error:
            self.error = error
            reset_required = True
        finally:
            if self.stop_event.is_set() and not reset_required and recording is not None:
                for header, buffer, payload in pending:
                    if header.dwFlags & WHDR_DONE:
                        try:
                            recording.write(payload)
                        except Exception as error:
                            if self.error is None:
                                self.error = error
                            break
                    else:
                        break
            if self.handle and self.winmm is not None:
                if self.stop_event.is_set() or reset_required:
                    try:
                        result = self.winmm.waveOutReset(self.handle)
                        if result:
                            raise OSError(f"Windows audio reset failed (code {result})")
                    except Exception as error:
                        if self.error is None:
                            self.error = error
                for header, buffer, payload in pending:
                    try:
                        result = self.winmm.waveOutUnprepareHeader(
                            self.handle,
                            ctypes.byref(header),
                            ctypes.sizeof(WAVEHDR),
                        )
                        if result:
                            raise OSError(f"Windows audio buffer cleanup failed (code {result})")
                    except Exception as error:
                        if self.error is None:
                            self.error = error
                try:
                    result = self.winmm.waveOutClose(self.handle)
                    if result:
                        raise OSError(f"Windows audio output could not close (code {result})")
                except Exception as error:
                    if self.error is None:
                        self.error = error
                self.handle = ctypes.c_void_p()
            if recording is not None:
                try:
                    recording.close()
                except Exception as error:
                    if self.error is None:
                        self.error = error
            self.finished_event.set()

    def stop(self):
        self.stop_event.set()
        if self.thread is not None and self.thread.is_alive():
            self.thread.join()
        self.thread = None
