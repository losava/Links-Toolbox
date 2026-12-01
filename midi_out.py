"""Plays notes for stepper motors or any synth (Windows): straight to a board's USB COM port as MIDI bytes (an
Arduino stepper sketch; no loopMIDI or Hairless needed), or to a MIDI output device. Only note on/off and
all-notes-off are sent."""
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


def serial_ports():
    """The COM ports Windows has now, as (name, kind): ('COM3', 'USBSER000'). [] off Windows."""
    if os.name != 'nt':
        return []
    import winreg
    out = []
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r'HARDWARE\DEVICEMAP\SERIALCOMM') as key:
            i = 0
            while True:
                try:
                    device, port, _type = winreg.EnumValue(key, i)
                except OSError:
                    break
                out.append((str(port), device.rsplit('\\', 1)[-1]))
                i += 1
    except OSError:
        pass
    names = usb_names()
    return sorted(((p, names.get(p, kind)) for p, kind in out), key=lambda p: (len(p[0]), p[0]))


def usb_names():
    """{'COM5': 'Arduino Uno (COM5)'}: the names Windows gives USB serial boards (Device Manager's)."""
    import winreg
    out = {}
    for bus in ('USB', 'FTDIBUS'):
        try:
            root = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, rf'SYSTEM\CurrentControlSet\Enum\{bus}')
        except OSError:
            continue
        with root:
            for i in range(winreg.QueryInfoKey(root)[0]):
                dev = winreg.EnumKey(root, i)
                try:
                    with winreg.OpenKey(root, dev) as d:
                        for j in range(winreg.QueryInfoKey(d)[0]):
                            inst = winreg.EnumKey(d, j)
                            try:
                                with winreg.OpenKey(d, inst + r'\Device Parameters') as p:
                                    port = winreg.QueryValueEx(p, 'PortName')[0]
                                with winreg.OpenKey(d, inst) as k:
                                    out[port] = winreg.QueryValueEx(k, 'FriendlyName')[0]
                            except OSError:
                                continue
                except OSError:
                    continue
    return out


class SerialPort:
    """A COM port sending MIDI bytes straight to a board (an Arduino stepper sketch reading MIDI at baud), as
    Hairless MIDI-Serial would. Opening it restarts most Arduinos, so the caller waits READY seconds first."""
    READY = 2.0

    def __init__(self, name, baud=115200):
        import ctypes
        from ctypes import wintypes
        self._k = ctypes.windll.kernel32
        self._k.CreateFileW.restype = wintypes.HANDLE
        handle = self._k.CreateFileW('\\\\.\\' + str(name), 0x40000000, 0, None, 3, 0, None)   # (write, open existing)
        if handle in (None, wintypes.HANDLE(-1).value):
            raise OSError(f'{name} could not be opened; is the board plugged in, or is another program '
                          '(Hairless, the Arduino IDE) using it?')
        self._handle = handle
        dcb = (ctypes.c_ubyte * 28)()                 # (a DCB; BuildCommDCB fills its bit fields)
        ctypes.c_uint32.from_buffer(dcb).value = 28
        if not (self._k.GetCommState(handle, dcb)
                and self._k.BuildCommDCBW(f'baud={int(baud)} parity=N data=8 stop=1', dcb)
                and self._k.SetCommState(handle, dcb)):
            self.close()
            raise OSError(f'{name} would not take {baud} baud')

    def send(self, status, a, b=0):
        import ctypes
        data = bytes([status, a]) if status & 0xF0 in (0xC0, 0xD0) else bytes([status, a, b])
        done = ctypes.c_ulong()
        self._k.WriteFile(self._handle, data, len(data), ctypes.byref(done), None)

    def silence(self):
        for channel in range(16):
            self.send(0xB0 | channel, 123, 0)

    def close(self):
        if self._handle:
            try:
                self.silence()
            finally:
                self._k.CloseHandle(self._handle)
                self._handle = None


def open_output(target):
    """target: ('midi', device index) or ('serial', 'COM3', baud). Returns (port, seconds to wait before playing)."""
    if target[0] == 'serial':
        return SerialPort(target[1], target[2]), SerialPort.READY
    return Port(target[1]), 0.0


# A stepper board (MidiSynth-style sketches) has one motor per MIDI channel 1-4, each playing one note: a second note
# on a channel replaces the first, any note-off on it stops the motor, and notes above B5 may not start (the motor binds).
MOTORS = 4
STEPPER_LOW, STEPPER_HIGH = 36, 83          # C2 to B5: what the sketch plays without stalling
# The notes the owner's motors play cleanly, measured by microphone on a C2-B5 scale with the board's improved
# MidiSynth sketch (stall mode in tune): all but C2 C#2 D#2 F#2 G2 G#2 D3 and C#4-E4 (they shake or growl; two tests).
# shortcut: one board's measurement in code; make it a setting (with a scale test button) if other boards need it.
STEPPER_CLEAN = frozenset(range(36, 84)) - {36, 37, 39, 42, 43, 44, 50, 61, 62, 63, 64}


def song_shift(pitches, clean=STEPPER_CLEAN):
    """The whole-song move, in semitones (-24 to 24), that puts the most of pitches on clean notes; the smallest move
    wins a tie, so a song that already fits stays where it is."""
    return max(range(-24, 25), key=lambda k: (sum(p + k in clean for p in pitches), -abs(k), k))


def fit_pitch(pitch, low, high, clean=None):
    """pitch moved by octaves into low..high, and onto the nearest clean octave of it when there is one."""
    while pitch < low:
        pitch += 12
    while pitch > high:
        pitch -= 12
    if clean and pitch not in clean:
        octaves = [p for p in range(pitch % 12, high + 1, 12) if p >= low and p in clean]
        if octaves:
            pitch = min(octaves, key=lambda p: abs(p - pitch))
    return pitch


def for_steppers(events, motors=MOTORS, low=STEPPER_LOW, high=STEPPER_HIGH, clean=STEPPER_CLEAN):
    """events [(seconds, status, pitch, velocity)] (in time order) remade for a stepper board: the song moved as a whole
    onto the motors' clean notes (song_shift), each note then moved by octaves into low..high (and off a rough note when
    an octave of it is clean), each note on a free motor (channels 1 to motors; when all are busy, the one playing
    longest is taken over), and its note-off only to the motor still playing it. clean=None: octaves into range only."""
    shift = song_shift([p for _t, st, p, v in events if st & 0xF0 == 0x90 and v], clean) if clean else 0
    playing = [None] * motors                # per motor: (the note's own channel and pitch, its start, pitch played)
    out = []
    for at, status, pitch, velocity in events:
        key = (status & 0x0F, pitch)
        if status & 0xF0 == 0x90 and velocity:
            pitch = fit_pitch(pitch + shift, low, high, clean)
            free = [m for m in range(motors) if playing[m] is None]
            motor = free[0] if free else min(range(motors), key=lambda m: playing[m][1])
            playing[motor] = (key, at, pitch)
            out.append((at, 0x90 | motor, pitch, velocity))
        elif status & 0xF0 in (0x80, 0x90):
            for motor in range(motors):
                if playing[motor] and playing[motor][0] == key:
                    out.append((at, 0x80 | motor, playing[motor][2], 0))
                    playing[motor] = None
                    break
    return out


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


def play_in_background(target, events, done=None):
    """Opens target (see open_output) and plays events on a thread. Returns the stop Event (set it to stop).
    done(error or None) is called on that thread at the end."""
    stop = threading.Event()

    def work():
        error = None
        try:
            port, ready = open_output(target)
            try:
                if not stop.wait(ready):
                    play(port, events, stop)
            finally:
                port.close()
        except OSError as err:
            error = err
        if done:
            done(error)
    threading.Thread(target=work, daemon=True).start()
    return stop
