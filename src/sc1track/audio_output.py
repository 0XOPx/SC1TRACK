import ctypes
import threading
import time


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


class WindowsAudioOutput:
    def __init__(self, sample_rate=32000, chunk_frames=4096):
        self.sample_rate = sample_rate
        self.chunk_frames = chunk_frames
        self.stop_event = threading.Event()
        self.thread = None
        self.error = None
        self.winmm = None
        self.handle = ctypes.c_void_p()

    def play(self, frames):
        self.stop()
        self.stop_event.clear()
        self.error = None
        self.thread = threading.Thread(target=self._run, args=(frames,), daemon=True)
        self.thread.start()

    def _run(self, frames):
        try:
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
            audio_format = WAVEFORMATEX(1, 2, self.sample_rate, self.sample_rate * 4, 4, 16, 0)
            result = self.winmm.waveOutOpen(ctypes.byref(self.handle), 0xFFFFFFFF, ctypes.byref(audio_format), 0, 0, 0)
            if result:
                raise OSError(f"Windows audio output could not open (code {result})")
            headers = []
            for start in range(0, len(frames), self.chunk_frames):
                if self.stop_event.is_set():
                    break
                chunk = frames[start:start + self.chunk_frames]
                payload = b"".join(
                    int(max(-32768, min(32767, left))).to_bytes(2, "little", signed=True)
                    + int(max(-32768, min(32767, right))).to_bytes(2, "little", signed=True)
                    for left, right in chunk
                )
                buffer = ctypes.create_string_buffer(payload)
                header = WAVEHDR(ctypes.cast(buffer, ctypes.c_void_p), len(payload), 0, 0, 0, 0, None, 0)
                size = ctypes.sizeof(WAVEHDR)
                result = self.winmm.waveOutPrepareHeader(self.handle, ctypes.byref(header), size)
                if result:
                    raise OSError(f"Windows audio buffer preparation failed (code {result})")
                headers.append((header, buffer))
                result = self.winmm.waveOutWrite(self.handle, ctypes.byref(header), size)
                if result:
                    raise OSError(f"Windows audio buffer submission failed (code {result})")
                while not self.stop_event.is_set() and not (header.dwFlags & 1):
                    time.sleep(0.005)
                if self.stop_event.is_set():
                    break
            if self.handle:
                if self.stop_event.is_set():
                    self.winmm.waveOutReset(self.handle)
                for header, buffer in headers:
                    self.winmm.waveOutUnprepareHeader(self.handle, ctypes.byref(header), ctypes.sizeof(WAVEHDR))
                self.winmm.waveOutClose(self.handle)
                self.handle = ctypes.c_void_p()
        except Exception as error:
            self.error = error
            if self.winmm is not None and self.handle:
                self.winmm.waveOutReset(self.handle)
                self.winmm.waveOutClose(self.handle)
                self.handle = ctypes.c_void_p()

    def stop(self):
        self.stop_event.set()
        if self.winmm is not None and self.handle:
            self.winmm.waveOutReset(self.handle)
        if self.thread is not None and self.thread.is_alive():
            self.thread.join(timeout=2)
        self.thread = None
