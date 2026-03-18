# ZenithPlayer MVP (Native)

This workspace contains a high-performance ZenithPlayer implementation built using the native architecture specified in the SRS.

## Technical Stack
- **UI Framework**: PyQt6
- **Video Engine**: PyAV (FFmpeg bindings)
- **Rendering**: ModernGL (OpenGL 4.5+) for hardware-accelerated YUV-to-RGB conversion.

## Features
- **Modern Dark UI**: Native Windows application with QSS styling.
- **Playback Controls**: Play, Pause, Stop, Seek.
- **Variable Speed**: 0.5x to 4.0x playback support.
- **A-B Repeat**: Set loop points for precise playback analysis.
- **Playlist Sidebar**: Manage your media queue with a native sidebar.
- **Screenshots**: Capture high-resolution PNGs directly from the GPU framebuffer.

## Run

Ensure your virtual environment is activated, then run:

```powershell
python main.py
```

## Structure
- `/core`: Video decoding and rendering logic.
- `/ui`: PyQt6 window definitions and QSS styles.
- `main.py`: Application entry point.
