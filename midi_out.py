"""Plays notes on a MIDI output device (Windows), for stepper motors or any synth: for example a loopMIDI port that
Hairless MIDI-Serial forwards to an Arduino. Only note on/off and all-notes-off are sent."""
import os
import threading
import time


def devices():
    """The MIDI output devices' names, in Windows' order (their index opens them). [] where there is no winmm."""
    if os.name != 'nt':
        return []                     # shortcut: Windows only; ALSA/rtmidi would be the Linux route if asked for
    import ctypes
    from ctypes import wintypes

    class Caps(ctypes.Structure):
        _fields_ = [('wMid', wintypes.WORD), ('wPid', wintypes.WORD), ('vDriverVersion', wintypes.UINT),
                    ('szPname', wintypes.WCHAR * 32), ('wTechnology', wintypes.WORD), ('wVoices', wintypes.WORD),
                    ('wNotes', wintypes.WORD), ('wChannelMask', wintypes.WORD), ('dwSupport', wintypes.DWORD)]
    winmm = ctypes.windll.winmm
    out = []
    for i in range(winmm.midiOutGetNumDevs()):
        caps = Caps()
        if winmm.midiOutGetDevCapsW(i, ctypes.byref(caps), ctypes.sizeof(caps)) == 0:
            out.append(caps.szPname)
    return out


class Port:
    """One open MIDI output device."""

    def __init__(self, index):
        import ctypes
        self._winmm = ctypes.windll.winmm
        self._handle = ctypes.c_void_p()
        err = self._winmm.midiOutOpen(ctypes.byref(self._handle), int(index), None, None, 0)
        if err:
            raise OSError(f'the MIDI device could not be opened (Windows error {err}); is another program using it?')

    def send(self, status, a, b=0):
        self._winmm.midiOutShortMsg(self._handle, status | (a << 8) | (b << 16))

    def silence(self):
        for channel in range(16):
            self.send(0xB0 | channel, 123, 0)        # (all notes off)

    def close(self):
        if self._handle:
            self.silence()
            self._winmm.midiOutReset(self._handle)
            self._winmm.midiOutClose(self._handle)
            self._handle = None


def play(port, events, stop, clock=time.perf_counter, sleep=time.sleep):
    """Sends events [(seconds, status, a, b)], in time order, until done or stop (a threading.Event) is set; then
    lets go of every note."""
    start = clock()
    try:
        for at, status, a, b in events:
            while not stop.is_set():
                wait = start + at - clock()
                if wait <= 0:
                    break
                sleep(min(wait, 0.05))
            if stop.is_set():
                break
            port.send(status, a, b)
    finally:
        port.silence()


def play_in_background(index, events, done=None):
    """Opens device index and plays events on a thread. Returns the stop Event (set it to stop). done(error or None)
    is called on that thread at the end."""
    stop = threading.Event()

    def work():
        error = None
        try:
            port = Port(index)
            try:
                play(port, events, stop)
            finally:
                port.close()
        except OSError as err:
            error = err
        if done:
            done(error)
    threading.Thread(target=work, daemon=True).start()
    return stop
