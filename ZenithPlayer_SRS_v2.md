# Software Requirements Specification (SRS)
## ZenithPlayer — Python-C++ Hybrid Desktop Media Player

| Field | Details |
|---|---|
| **Project Name** | ZenithPlayer |
| **Document Version** | 2.0 |
| **Status** | Requirements Confirmed |
| **Prepared By** | Product Manager (AI-Assisted) |
| **Last Updated** | 2026 |
| **Target Platform** | Windows 10/11, macOS 12+, Linux (Ubuntu 22.04+) |
| **License** | MIT License |

---

## Table of Contents

1. [Introduction](#1-introduction)
2. [Overall Description](#2-overall-description)
3. [Technical Architecture](#3-technical-architecture)
4. [Functional Requirements](#4-functional-requirements)
5. [Non-Functional Requirements](#5-non-functional-requirements)
6. [User Interface Requirements](#6-user-interface-requirements)
7. [Settings Panel](#7-settings-panel)
8. [Subtitle System](#8-subtitle-system)
9. [Audio System](#9-audio-system)
10. [Video Rendering & HDR](#10-video-rendering--hdr)
11. [Hardware Acceleration](#11-hardware-acceleration)
12. [OS Integration & System Tray](#12-os-integration--system-tray)
13. [Configuration & State Persistence](#13-configuration--state-persistence)
14. [Error Handling](#14-error-handling)
15. [Media Info Panel](#15-media-info-panel)
16. [Testing & QA Strategy](#16-testing--qa-strategy)
17. [Deployment Strategy](#17-deployment-strategy)
18. [Licensing & Legal](#18-licensing--legal)
19. [Development Roadmap & Milestones](#19-development-roadmap--milestones)
20. [PM Improvement Recommendations (v1.1+)](#20-pm-improvement-recommendations-v11)
21. [Risks & Mitigations](#21-risks--mitigations)
22. [Glossary](#22-glossary)

---

## 1. Introduction

### 1.1 Purpose

This document defines the complete software requirements for **ZenithPlayer**, a high-performance desktop media player. It is the authoritative reference for all architecture decisions, feature scope, UI design, deployment strategy, and development milestones. All decisions in this document have been confirmed through a structured product discovery process.

### 1.2 Project Vision

ZenithPlayer aims to combine:
- The **codec universality and engine robustness** of VLC Media Player
- The **visual richness and feature-dense UI** of KMPlayer / PotPlayer
- **8K Ultra-HD playback** on consumer hardware using GPU hardware acceleration
- A **completely free** development, build, and distribution pipeline

### 1.3 Scope

This SRS covers the **desktop application** for Windows, macOS, and Linux. Mobile deployment (Android/iOS) is explicitly out of scope for v1.0 but is noted for future reference.

### 1.4 Intended Audience

- Lead Developer / Engine Architect
- UI/UX Designer
- QA Engineer
- Open Source Contributors

---

## 2. Overall Description

### 2.1 Product Perspective

ZenithPlayer is a fully standalone, portable desktop application. It does not depend on any external service, subscription, internet connection, or cloud backend. All video decoding, rendering, subtitle processing, and audio output occur entirely on the user's local machine.

### 2.2 Product Functions Summary

- Open and play virtually any video/audio format via file dialog, drag-and-drop, or CLI argument
- Hardware-accelerated decoding for resolutions up to 8K (7680x4320)
- Stylized subtitle rendering (.srt, .ass, .ssa) via libass
- Full audio pipeline with 10-band equalizer, surround sound, and bitstream passthrough
- Real-time video filters: brightness, contrast, saturation, hue, deinterlacing
- Playlist management with right sidebar panel
- KMPlayer-style dark UI with blue accent and QSS skinning support
- Dual window mode: Standard (title bar) and Borderless Fullscreen
- Fully portable — runs from a USB drive with no installation

### 2.3 Target Users

| User Type | Description |
|---|---|
| General User | Plays personal video files, movies, TV series |
| Power User | Uses frame-stepping, A-B repeat, equalizer, custom skins, subtitle sync |
| Developer / Contributor | Builds plugins or custom themes using the plugin API |

### 2.4 Minimum Hardware Specification

| Component | Minimum Requirement |
|---|---|
| CPU | Intel Core i5-10210U @ 1.60GHz or equivalent |
| RAM | 6 GB |
| GPU | Any GPU with OpenGL 4.5 support (integrated or dedicated) |
| Storage | 500 MB free space for the application |
| OS | Windows 10 (64-bit), macOS 12+, Ubuntu 22.04+ |

> A dedicated GPU is not required. All features must function on integrated graphics using software decoding as a fallback. Hardware acceleration is an enhancement, not a hard dependency.

### 2.5 Assumptions & Dependencies

- FFmpeg shared libraries, libass, SDL2, and all other C dependencies are bundled inside the app — the user installs nothing
- Python 3.12+ is used at the controller layer but compiled via Nuitka — end users do not need Python installed
- The app is distributed as a pre-compiled binary; users never interact with source code

---

## 3. Technical Architecture

### 3.1 Architecture Overview

ZenithPlayer uses a three-layer decoupled architecture ensuring the UI thread is never blocked by video decoding operations.

```
+----------------------------------------------------------+
|                   UI Layer (PyQt6)                       |
|  Controls, Playlist Sidebar, Skins, OSD Overlay          |
|  Settings Dialog, Media Info Panel, Context Menu         |
+-------------------------+--------------------------------+
                          | Qt Signals / Slots
+-------------------------v--------------------------------+
|           Controller Layer (Python 3.12+)               |
|  Playlist Logic, Metadata, User Input Handling          |
|  Async Event Loop, HW Selection, State Persistence      |
|  Config (settings.json), History (history.db)           |
+-------------------------+--------------------------------+
                          | ctypes / Cython Bridge
+-------------------------v--------------------------------+
|         Data Plane / Engine (C++ / FFmpeg)              |
|  libavcodec, libavformat, libavutil, libswresample      |
|  NVDEC (NVIDIA), D3D11VA (Windows), VAAPI (AMD/Intel)  |
|  libass (Subtitle Rendering)                            |
|  ModernGL / OpenGL 4.5 (Zero-Copy Texture Rendering)   |
|  SDL2 (Cross-platform Audio Output)                    |
+----------------------------------------------------------+
```

### 3.2 Technology Stack

| Layer | Technology | Justification |
|---|---|---|
| UI Framework | PyQt6 / PySide6 | QSS skinning, High-DPI support, mature ecosystem |
| Controller | Python 3.12+ | Rapid logic development, async support |
| C++ Bridge | ctypes or Cython | Direct linkage to FFmpeg shared libraries (.dll / .so) |
| Demuxing & Decoding | FFmpeg 8.x | Handles every major codec — H.264, HEVC, AV1, VP9, ProRes |
| Video Rendering | ModernGL (OpenGL 4.5+) | Hardware-accelerated GPU texture mapping, shader support |
| Subtitle Engine | libass | Industry standard for .ass/.ssa rendering (used by VLC, MPV) |
| Audio Output | SDL2 | Cross-platform abstraction over WASAPI, CoreAudio, PipeWire, ALSA |
| State Storage | JSON + SQLite | settings.json for preferences, history.db for playback history |
| Compiler / Packager | Nuitka | Translates Python to C++ machine code; faster and more secure |
| Distribution | GitHub Releases | Free, reliable CDN for binary downloads |

### 3.3 Zero-Copy Rendering (Critical Requirement)

The engine must implement a Zero-Copy rendering pipeline. Decoded video frames from FFmpeg/NVDEC are kept as GPU textures and are never transferred back to system RAM. Python's controller layer only sends a "swap texture" command per frame.

Naively pulling each decoded frame from GPU to Python RAM and back to GPU would consume 30+ GB/s of memory bandwidth at 8K 60fps — an immediate bottleneck that makes 8K playback impossible in pure Python.

### 3.4 Threading Model

| Thread | Responsibility |
|---|---|
| Main Thread | UI rendering and Qt event loop |
| Decoder Thread | FFmpeg demuxing + hardware / software video decoding |
| Audio Thread | Audio packet decoding, resampling, equalizer, SDL2 output |
| Subtitle Thread | libass rendering into overlay RGBA texture per frame |

All cross-thread communication uses Qt's signal/slot mechanism or lock-free queues. No blocking calls are permitted on the Main Thread.

---

## 4. Functional Requirements

### 4.1 Core Playback

| ID | Requirement | Priority |
|---|---|---|
| FR-001 | Open video files via File Dialog or Drag-and-Drop onto the window | Must Have |
| FR-002 | Open video files via CLI argument: zenithplayer.exe movie.mkv | Must Have |
| FR-003 | Support containers: MP4, MKV, AVI, MOV, FLV, WMV, WebM, TS, M2TS | Must Have |
| FR-004 | Support codecs: H.264, HEVC (H.265), AV1, VP9, ProRes, MPEG-2 | Must Have |
| FR-005 | Play / Pause / Stop controls | Must Have |
| FR-006 | Seek bar with elapsed and total time display | Must Have |
| FR-007 | Variable playback speed 0.1x to 16x without audio pitch distortion | Must Have |
| FR-008 | Frame-accurate seeking: step forward / backward one frame at a time | Must Have |
| FR-009 | A-B Repeat: user sets loop start and end timestamps | Must Have |
| FR-010 | Resume playback from last position when reopening a previously played file | Must Have |
| FR-011 | Support 8K (7680x4320) playback without frame loss via hardware decode | Must Have |
| FR-012 | HDR10 and HLG passthrough to HDR-capable monitors | Must Have |

### 4.2 Playlist Management

| ID | Requirement | Priority |
|---|---|---|
| FR-013 | Right sidebar playlist panel, collapsible | Must Have |
| FR-014 | Add single files or entire folders to playlist | Must Have |
| FR-015 | Drag-and-drop reordering of items inside playlist | Must Have |
| FR-016 | Save and load playlist files (.m3u, .pls) | Should Have |
| FR-017 | Auto-play next file in playlist when current file ends | Must Have |
| FR-018 | Shuffle mode and Repeat (single / all) modes | Must Have |
| FR-019 | Auto-skip failed/corrupt files and proceed to next in playlist | Must Have |

### 4.3 Subtitle Requirements

| ID | Requirement | Priority |
|---|---|---|
| FR-020 | Load external subtitle files (.srt, .ass, .ssa) manually | Must Have |
| FR-021 | Auto-detect subtitle files matching the video filename in the same folder | Must Have |
| FR-022 | Render stylized .ass subtitles (fonts, colors, positioning) via libass | Must Have |
| FR-023 | Real-time subtitle delay offset adjustment via keyboard shortcut | Must Have |
| FR-024 | Real-time subtitle font size scaling | Must Have |
| FR-025 | Subtitle toggle button in control bar | Must Have |

### 4.4 Audio Requirements

| ID | Requirement | Priority |
|---|---|---|
| FR-026 | Multi-track audio switching for MKV files with multiple audio streams | Must Have |
| FR-027 | Audio track selector in control bar | Must Have |
| FR-028 | 10-band graphic audio equalizer with presets | Must Have |
| FR-029 | Volume boost up to 200% of original level | Must Have |
| FR-030 | Audio delay offset adjustment | Must Have |
| FR-031 | User-selectable audio output device | Must Have |
| FR-032 | Stereo (2.0), Surround (5.1), Surround (7.1) channel support | Must Have |
| FR-033 | Dolby / DTS bitstream passthrough to AV receivers | Must Have |

### 4.5 Video Filters

| ID | Requirement | Priority |
|---|---|---|
| FR-034 | Real-time brightness adjustment via OpenGL shader uniform | Must Have |
| FR-035 | Real-time contrast adjustment via OpenGL shader uniform | Must Have |
| FR-036 | Real-time saturation adjustment via OpenGL shader uniform | Must Have |
| FR-037 | Hue rotation | Should Have |
| FR-038 | Deinterlacing for interlaced content | Should Have |
| FR-039 | Screenshot: save current frame as PNG or JPG | Must Have |

### 4.6 Aspect Ratio & Zoom

| ID | Requirement | Priority |
|---|---|---|
| FR-040 | Aspect ratio presets: 16:9, 4:3, 21:9 (Ultrawide), Stretch to window, Original | Must Have |
| FR-041 | Zoom in / Zoom out via mouse scroll wheel on the video area | Must Have |
| FR-042 | Aspect ratio selectable from right-click context menu and View menu | Must Have |

---

## 5. Non-Functional Requirements

### 5.1 Performance

| ID | Requirement |
|---|---|
| NFR-001 | UI thread must maintain 60fps responsiveness at all times, even during 8K decoding |
| NFR-002 | Time from file open to first frame displayed must be under 1 second for standard HD files |
| NFR-003 | Idle RAM usage with no file loaded must be under 150 MB |
| NFR-004 | Seeking in a 4K file must complete and display a new frame within 200ms |
| NFR-005 | Audio/video sync drift must not exceed +/- 20ms during normal playback |
| NFR-006 | CPU usage during 4K HEVC hardware-decoded playback must be under 15% on minimum spec hardware |

### 5.2 Compatibility

| ID | Requirement |
|---|---|
| NFR-007 | Must run on Windows 10 / 11 (64-bit) |
| NFR-008 | Must run on macOS 12+ (x64 and Apple Silicon via Universal Binary) |
| NFR-009 | Must run on Ubuntu 22.04+ and other major Linux distributions via AppImage |
| NFR-010 | Must function on machines with no dedicated GPU using multi-threaded software decoding fallback |

### 5.3 Portability & Distribution

| ID | Requirement |
|---|---|
| NFR-011 | Application must be fully portable — runnable from a USB drive with no installation |
| NFR-012 | All dependencies (FFmpeg, libass, SDL2, PyQt6) must be bundled; nothing installed on the user's system |
| NFR-013 | Total application size must be under 200 MB on Windows |
| NFR-014 | Configuration and data files stored inside the app folder, not in OS system directories |

### 5.4 Security & Privacy

| ID | Requirement |
|---|---|
| NFR-015 | No telemetry, analytics, or usage data sent to any server |
| NFR-016 | No network access required for any core playback feature |
| NFR-017 | Nuitka compilation obfuscates Python source to prevent trivial reverse engineering |

### 5.5 Accessibility

| ID | Requirement |
|---|---|
| NFR-018 | UI must scale correctly at 125%, 150%, and 200% Windows display scaling (High-DPI support) |
| NFR-019 | Every button and control must be reachable via Tab + Enter keyboard navigation |
| NFR-020 | All buttons and controls must display tooltip labels on mouse hover |

---

## 6. User Interface Requirements

### 6.1 Overall Layout

```
+----------------------------------------------------------+
|  [App Icon]  filename.mkv                  [_ [] X]      |  <- Title bar
+----------------------------------------------------------+
|  File  View  Playback  Audio  Subtitle  Tools  Help      |  <- Menu bar (auto-hide)
+--------------------------------------------+------------+
|                                            |            |
|                                            | PLAYLIST   |
|           VIDEO AREA                       | SIDEBAR    |
|         (black background)                 | (right)    |
|                                            |            |
+--------------------------------------------+------------+
|  [<<] [Play] [Stop] [>>]  [===Seek Bar===]  00:12/01:45 |
|  [Vol ----]  [SUB] [AUDIO] [Fullscreen] [Camera] [Gear] |  <- Control bar
+----------------------------------------------------------+
```

### 6.2 Title Bar

- Displays the file name of the currently playing file (e.g., movie.mkv)
- When no file is loaded: displays ZenithPlayer
- Standard OS window controls: Minimize, Maximize, Close

### 6.3 Menu Bar

- Visibility: Auto-hides when the mouse moves away; reappears when the mouse moves to the top edge or the user presses Alt
- Menus: File, View, Playback, Audio, Subtitle, Tools, Help

| Menu | Key Items |
|---|---|
| File | Open File, Open Folder, Recent Files, Exit |
| View | Playlist toggle, Fullscreen, Aspect Ratio submenu, Zoom submenu, Theme selector |
| Playback | Play/Pause, Stop, Next, Previous, Speed submenu, A-B Repeat |
| Audio | Audio Track submenu, Volume Boost, Equalizer, Output Device |
| Subtitle | Load Subtitle, Subtitle Track submenu, Delay, Font Size |
| Tools | Media Info (Ctrl+I), Settings, Screenshot |
| Help | About, Check for Updates, Open Log File |

### 6.4 Video Area

- Black background when no file is loaded
- Video renders as a GPU texture via OpenGL surface embedded in the PyQt6 window
- Aspect ratio maintained by default; configurable via menu or context menu

**Mouse Behavior on Video Area:**

| Action | Result |
|---|---|
| Double-click | Toggle fullscreen |
| Middle-click | Play / Pause |
| Scroll wheel up/down | Volume +5% / -5% |
| Click and drag (borderless mode) | Move the application window |
| Right-click | Open context menu |

### 6.5 Right-Click Context Menu

```
Open File
--------------------------
Play / Pause
Stop
--------------------------
Audio Track    > (submenu: lists all available audio tracks)
Subtitle       > (submenu: None / track list / Load external file)
Aspect Ratio   > (submenu: 16:9 / 4:3 / 21:9 / Stretch / Original)
Zoom           > (submenu: 50% / 75% / 100% / 125% / 150% / Fit)
```

### 6.6 Control Bar

- Position: Bottom of the window, overlaid on the video area
- Visibility: Auto-hides after 3 seconds of mouse inactivity; reappears instantly on mouse movement
- In Standard mode: reappears whenever the mouse moves to the bottom of the window

**Control Bar Layout (left to right):**
```
[Prev] [Play/Pause] [Stop] [Next]
[========= Seek Bar =========]  [00:12 / 01:45]
[Vol -----] [SUB] [AUDIO] [Fullscreen] [Screenshot] [Settings]
```

**Seek Bar:** Click to jump, drag to scrub. Displays elapsed and total time as text. No hover thumbnail preview.

### 6.7 OSD (On-Screen Display)

When a setting is changed via keyboard shortcut, a translucent text overlay briefly appears on the video:
- Position: Top-left corner of the video area
- Style: Semi-transparent dark rounded rectangle with white text
- Duration: Fades out after 2 seconds
- Examples: `Volume: 75%`, `Speed: 1.5x`, `Muted`, `A-B: Loop Set`

### 6.8 Playlist Sidebar

- Position: Right side of the window
- Default state: Visible, collapsible via toggle button or `P` keyboard shortcut
- Contents: List of queued files with filename and duration
- Interactions: Click to play, drag to reorder, right-click for remove/move options
- Now Playing indicator: highlighted row with a play icon for the active file

### 6.9 Window Modes

#### Standard Mode (Default)
- Native OS title bar, resizable window (minimum 640x480)
- Playlist sidebar visible on the right
- Control bar auto-hides after 3 seconds, reappears on mouse movement
- Menu bar auto-hides, reappears on mouse move to top or Alt key press

#### Borderless Fullscreen Mode
- Triggered by F key or double-clicking the video area
- All window decorations removed; video fills the entire screen
- Control bar auto-hides after 3 seconds, reappears on mouse movement
- Menu bar hidden; options accessible via right-click context menu
- Escape or F or double-click returns to Standard Mode

### 6.10 Visual Theme

| Element | Value |
|---|---|
| Background | Near-black #1A1A1A |
| Panel / sidebar background | Dark grey #242424 |
| Control bar background | Dark grey with slight transparency #2A2A2Aee |
| Accent color | Blue #1E90FF (KMPlayer style) |
| Text (primary) | White #FFFFFF |
| Text (secondary / timestamps) | Light grey #AAAAAA |
| Seek bar fill | Blue accent |
| Button hover state | Slightly lighter with blue accent border |
| Font | System default sans-serif (Segoe UI on Windows, SF Pro on macOS, Ubuntu on Linux) |

### 6.11 Skinning System

- All visual styling defined via QSS (Qt Style Sheets)
- Default dark theme ships as /themes/default.qss
- Users drop custom .qss files into the /themes folder
- Active theme selected from Settings -> Theme tab
- Theme change applies instantly without restart

### 6.12 Keyboard Shortcuts

| Key | Action |
|---|---|
| Space | Play / Pause |
| F | Toggle Fullscreen |
| Escape | Exit Fullscreen |
| Right / Left arrow | Seek +5s / -5s |
| Shift + Right / Left | Seek +30s / -30s |
| Up / Down arrow | Volume +5% / -5% |
| M | Mute toggle |
| Period / Comma | Step one frame forward / backward |
| [ / ] | Set A / B loop points |
| + / - | Increase / Decrease playback speed |
| G | Open subtitle delay dialog |
| P | Toggle playlist sidebar |
| Ctrl+I | Open Media Info panel |
| Ctrl+O | Open File dialog |
| Ctrl+S | Take screenshot |
| Alt | Show menu bar |
| Tab | Move focus to next control |
| Enter | Activate focused control |

> All keyboard shortcuts are fully customizable from Settings -> Keyboard Shortcuts tab.

---

## 7. Settings Panel

### 7.1 Access

- Settings button in the control bar
- Tools -> Settings in the menu bar
- Opens as a tabbed dialog box (KMPlayer style) — a modal window with tabs

### 7.2 Tabs & Contents

#### General Tab
- Language selection (English only in v1.0)
- Startup behavior: app launches minimized to system tray when no file argument is provided
- Recent files list: maximum number of entries to keep (default: 20)

#### Playback Tab
- Default playback speed on file open (default: 1.0x)
- Hardware acceleration: enable/disable toggle
- Decoder priority order (drag to reorder: NVDEC, D3D11VA, VAAPI, Software)
- Default repeat mode: None / Repeat One / Repeat All
- Auto-play next file in playlist: toggle

#### Video Tab
- Default aspect ratio on file open (default: Original)
- Deinterlacing: Auto / Always / Never
- Upscaler selection: None / Anime4K / AMD FSR (v1.1 feature)
- HDR passthrough: enable/disable

#### Audio Tab
- Default output device selector (lists all system audio devices)
- Default volume on startup
- Equalizer preset management (save, load, delete presets)
- Volume boost cap (default: 200%)

#### Subtitles Tab
- Default subtitle font (font picker)
- Default subtitle font size
- Default subtitle encoding / charset (UTF-8 default)
- Auto-load subtitles matching filename: toggle
- Default subtitle delay (default: 0ms)

#### Keyboard Shortcuts Tab
- Table of all actions and their assigned key combinations
- Click any row to reassign the shortcut
- Reset all to defaults button

#### Theme Tab
- Dropdown list of available .qss files from the /themes folder
- Live preview panel showing accent color and background
- Open themes folder button (opens OS file explorer)

#### File Associations Tab
- Register ZenithPlayer as default player for: MP4, MKV, AVI, MOV, FLV, WMV, WebM, TS, M2TS
- Add / Remove "Open with ZenithPlayer" from OS right-click context menu
- Per-format toggle checkboxes
- Note: requires elevated permissions on Windows

---

## 8. Subtitle System

### 8.1 libass Integration — Learning Path

Since the developer wants to understand how the subtitle system works, here is the full integration path:

**Stage 1 — Understand the concept:**
libass is a C library that accepts a subtitle script and a target resolution (video width x height). For each video frame timestamp, it renders all visible subtitle events into a transparent RGBA bitmap. You then composite this bitmap on top of the video frame in the GPU shader.

**Stage 2 — Python ctypes bridge:**
Use ctypes to load libass.dll (Windows) or libass.so (Linux). Write a Python wrapper class that:
1. Calls ass_library_init() to get a library handle
2. Calls ass_renderer_init() and sets the frame size
3. Calls ass_read_file() to load the subtitle track
4. Calls ass_render_frame(renderer, track, timestamp, changed) per frame to get the overlay image list
5. Uploads each image in the list as an OpenGL texture

**Stage 3 — GLSL shader compositing:**
In the OpenGL fragment shader, blend the video texture and the subtitle overlay using standard alpha compositing:
```glsl
vec4 video = texture(videoTex, uv);
vec4 subs  = texture(subsTex, uv);
fragColor  = mix(video, subs, subs.a);
```

This teaches C memory management from Python, GPU texture uploads from CPU-side bitmaps, and real-time alpha compositing — all foundational engine skills.

### 8.2 Supported Subtitle Formats

| Format | Rendering Method | Notes |
|---|---|---|
| .srt | libass | Plain text with timestamps |
| .ass | libass | Full styling: fonts, colors, positioning, motion |
| .ssa | libass | Predecessor to .ass; fully supported |
| Embedded MKV subtitles | libass via FFmpeg demux | Extracted from stream and passed to libass |

---

## 9. Audio System

### 9.1 Audio Pipeline

```
FFmpeg libavcodec (decode compressed audio)
        |
libswresample (resample to device native sample rate)
        |
IIR Equalizer Filter (10-band, real-time biquad filters)
        |
Volume / Boost Stage (up to 200%)
        |
SDL2 Audio Subsystem
        |
OS Audio API (WASAPI / CoreAudio / PipeWire / ALSA)
        |
User-selected Output Device
```

### 9.2 Audio Output APIs (via SDL2)

SDL2 abstracts all platform audio APIs automatically at runtime. No additional libraries needed beyond SDL2.

| API | Platform | Role |
|---|---|---|
| WASAPI | Windows (primary) | Lowest latency, exclusive or shared mode |
| DirectSound | Windows (fallback) | Legacy compatibility |
| CoreAudio | macOS | Native macOS audio |
| PipeWire | Linux (primary) | Modern Linux audio server |
| ALSA | Linux (fallback) | Low-level Linux audio |

### 9.3 Equalizer

- 10-band graphic equalizer: 31Hz, 62Hz, 125Hz, 250Hz, 500Hz, 1kHz, 2kHz, 4kHz, 8kHz, 16kHz
- Implemented as real-time IIR biquad filters in the audio thread
- Presets: Flat, Bass Boost, Treble Boost, Vocal, Movie, Custom
- User can save and name custom presets stored in settings.json

### 9.4 Channel Support

| Mode | Description |
|---|---|
| Stereo (2.0) | Standard two-channel output |
| Surround (5.1) | Six-channel output for home theater setups |
| Surround (7.1) | Eight-channel output for advanced setups |
| Bitstream Passthrough | Dolby Digital / DTS stream sent directly to AV receiver without decoding |

---

## 10. Video Rendering & HDR

### 10.1 OpenGL Rendering Pipeline

```
1. YUV Texture Upload (from FFmpeg decoded frame)
        |
2. YUV to RGB Conversion Shader (mandatory — video is stored in YUV, not RGB)
        |
3. Color Space Transform (BT.601 / BT.709 / BT.2020 per video metadata)
        |
4. HDR Tone Mapping (if HDR content on SDR display)
        |
5. Video Filter Uniforms (brightness / contrast / saturation / hue)
        |
6. Aspect Ratio / Zoom Transform
        |
7. Subtitle Texture Composite (alpha blend over video)
        |
8. Final Output to Screen Surface
```

### 10.2 YUV to RGB Conversion

Since virtually all compressed video is stored in YUV color space, the engine must convert to RGB for OpenGL display. This is handled in the fragment shader:

```glsl
// BT.709 YUV to RGB (standard for HD/4K content)
vec3 yuv = vec3(texture(yTex, uv).r,
                texture(uTex, uv).r - 0.5,
                texture(vTex, uv).r - 0.5);
vec3 rgb = mat3(1.0,  0.0,    1.5748,
                1.0, -0.1873, -0.4681,
                1.0,  1.8556,  0.0) * yuv;
fragColor = vec4(rgb, 1.0);
```

### 10.3 HDR Support

| HDR Format | Support Level |
|---|---|
| HDR10 | Full passthrough to HDR monitor |
| HLG (Hybrid Log-Gamma) | Full passthrough to HDR monitor |
| Dolby Vision | Not supported in v1.0 |

HDR Passthrough Requirements:
- OpenGL surface created with 10-bit color buffer (GL_RGB10_A2)
- HDR metadata (MaxCLL, MaxFALL, color primaries) read from video stream via FFmpeg and passed to the OS display compositor
- If the OS does not have HDR mode enabled, the engine falls back to BT.2020 to BT.709 tone mapping automatically

### 10.4 VSync & Frame Pacing

- VSync enabled by default to prevent screen tearing
- Frames presented at the exact PTS (Presentation Timestamp) from the video stream
- If the decoder falls behind, the engine skips to the next keyframe rather than presenting stale frames

---

## 11. Hardware Acceleration

### 11.1 Supported Acceleration APIs

| API | Platform | GPU | Priority |
|---|---|---|---|
| NVDEC (cuvid) | Windows / Linux | NVIDIA MX, GTX, RTX | High |
| D3D11VA | Windows | All (NVIDIA, AMD, Intel) | High |
| VAAPI | Linux | AMD, Intel | Medium |
| VideoToolbox | macOS | Apple Silicon, AMD | Medium |
| DXVA2 | Windows (Legacy) | All | Low |
| Software (CPU) | All | N/A | Fallback |

### 11.2 Hardware Selection Logic at Startup

```
1. Query available hardware decoders via FFmpeg
2. If NVIDIA GPU detected      -> prefer NVDEC
3. Else if Windows             -> use D3D11VA
4. Else if Linux               -> use VAAPI
5. Else if macOS               -> use VideoToolbox
6. If all hardware fails       -> multi-threaded software decode
```

### 11.3 NVIDIA MX Series Notes

- H.264: hardware decode up to 4K
- HEVC / H.265: hardware decode up to 8K (model-dependent)
- AV1: not supported in hardware — falls back to multi-threaded CPU decode
- For 8K AV1 on the MX GPU, OSD displays: `AV1 8K: Software Decode Active`

### 11.4 VRAM Exhaustion Handling

If GPU runs out of VRAM during playback:
1. Engine immediately switches to software decoding
2. OSD warning: `GPU Memory Exhausted — Switching to Software Decode`
3. Playback continues without interruption

### 11.5 Adaptive Chroma Subsampling

If the GPU decoder signals it is overloaded (frame queue falling behind), the engine automatically reduces chroma subsampling from 4:4:4 to 4:2:2 to 4:2:0 to maintain frame rate. A small status indicator in the control bar notifies the user.

---

## 12. OS Integration & System Tray

### 12.1 System Tray

When running, a ZenithPlayer icon appears in the system tray.

- Left-click: Show / Hide the player window
- Right-click opens the tray context menu:

```
Show / Hide ZenithPlayer
--------------------------
Play / Pause
Stop
Previous Track
Next Track
Mute Toggle
--------------------------
Exit
```

### 12.2 Startup Behavior

- No file argument: app starts minimized to system tray, no window shown
- With file argument (e.g., zenithplayer.exe movie.mkv): window opens immediately and begins playback

### 12.3 Close Button Behavior

Clicking the window X button exits the application completely. The process terminates and the tray icon is removed.

### 12.4 OS Integration Features

| Feature | Platform | Notes |
|---|---|---|
| Register as default player for MP4, MKV, AVI, MOV, FLV, WMV, WebM, TS, M2TS | Windows / macOS / Linux | Configurable from Settings -> File Associations |
| "Open with ZenithPlayer" in OS right-click context menu | Windows / Linux | Added on first run or from Settings |
| Accept file path as CLI argument | All | zenithplayer [filepath] |
| Windows taskbar thumbnail controls (Play/Pause, Prev, Next) | Windows 10/11 | Via Windows Shell API thumbnail toolbar |

---

## 13. Configuration & State Persistence

### 13.1 Storage Location

All configuration and data files are stored inside the application folder — making the app fully portable and USB-drive compatible. No files are written to system directories.

```
/ZenithPlayer/
|-- zenithplayer.exe
|-- /data/
|   |-- settings.json        <- All user preferences
|   |-- history.db           <- SQLite: playback history and resume positions
|   |-- zenithplayer.log     <- Error and event log
|-- /themes/
|   |-- default.qss
|   |-- (user .qss files)
|-- /plugins/                <- (v1.1) User plugin scripts
|-- /libs/                   <- Bundled FFmpeg, libass, SDL2 shared libraries
|-- /licenses/               <- License files for all bundled libraries
```

### 13.2 settings.json

Stores all user preferences as a JSON object. Human-readable so advanced users can edit it manually.

Persisted settings include:
- Last volume level
- Last window size and position
- Last equalizer preset and all 10 band values
- Last subtitle settings (font, size, encoding, delay)
- Last aspect ratio and zoom level
- Active theme filename
- Hardware acceleration preference
- All keyboard shortcut overrides
- Recent files list (up to 20 entries)

### 13.3 history.db SQLite Schema

```sql
-- Resume positions per file
CREATE TABLE resume (
    filepath    TEXT PRIMARY KEY,
    position_ms INTEGER,
    last_opened DATETIME
);

-- Playback history
CREATE TABLE history (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    filepath    TEXT,
    played_at   DATETIME,
    duration_ms INTEGER
);

-- Bookmarks (v1.1)
CREATE TABLE bookmarks (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    filepath    TEXT,
    position_ms INTEGER,
    label       TEXT,
    created_at  DATETIME
);
```

### 13.4 State Restored on Launch

| State | Behavior |
|---|---|
| Last played file path | Available in recent files list; not auto-played |
| Resume position | Offered as "Resume from 12:34?" dialog on file open |
| Volume level | Restored silently |
| Window size and position | Restored silently |
| Equalizer preset | Restored silently |
| Subtitle settings | Restored silently |
| Aspect ratio | Restored silently |

---

## 14. Error Handling

### 14.1 File Open Failure

If a file fails to open (corrupt, unsupported, missing, permissions error):
- A popup error dialog appears with the specific error message from FFmpeg
- Dialog includes: error title, error description, and an OK button
- The video area remains black; no crash occurs

### 14.2 Playlist Failure Handling

When a file in the playlist fails:
- Error popup auto-dismisses after 4 seconds (or on user click)
- Player automatically skips to the next file in the playlist
- Failed file remains in playlist but is marked with a warning icon

### 14.3 VRAM Exhaustion

- Detected via FFmpeg error callbacks
- Engine auto-switches to software decoding without stopping playback
- OSD displays: `GPU Memory Exhausted — Switching to Software Decode`

### 14.4 Subtitle Encoding Error

If a subtitle file has undetectable character encoding:
- Engine attempts UTF-8, then Windows-1252, then Latin-1
- If all fail: non-blocking banner shows `Subtitle encoding could not be detected. Set encoding manually in Subtitle settings.`

### 14.5 Audio Device Disconnection

If the selected audio output device is disconnected during playback:
- Engine switches to the OS default audio device automatically
- OSD displays: `Audio device disconnected. Switched to default output.`
- Video playback is uninterrupted

### 14.6 Error Logging

- All errors logged to /data/zenithplayer.log with timestamps
- Log capped at 5 MB and rotated automatically
- Accessible from Help -> Open Log File

---

## 15. Media Info Panel

### 15.1 Access

- Keyboard shortcut: Ctrl+I
- Menu: Tools -> Media Info
- Opens as a non-modal dialog (user can keep it open while video plays; values update in real time)

### 15.2 Contents

| Section | Fields Displayed |
|---|---|
| File | File path, file size, container format (e.g. Matroska / MKV) |
| Video | Codec (e.g. H.265 / HEVC), resolution (e.g. 3840x2160), frame rate (e.g. 60 fps), bitrate (e.g. 45 Mbps), color space (e.g. BT.2020), HDR format (e.g. HDR10) |
| Audio | Codec (e.g. DTS), channel layout (e.g. 5.1), sample rate (e.g. 48000 Hz), bitrate (e.g. 1536 kbps), number of audio tracks |
| Subtitles | Number of subtitle tracks, format, language tags |
| Playback | Duration, active decoder (Hardware: NVDEC / Software), current playback speed |

### 15.3 Behavior

- Updates in real time as the file plays
- If no file is loaded, all fields display a dash
- Includes a Copy to Clipboard button that copies all info as plain text

---

## 16. Testing & QA Strategy

### 16.1 Testing Types

| Type | Tool | Scope |
|---|---|---|
| Unit Tests | pytest | Python controller logic: playlist management, settings read/write, state persistence, hardware selection logic |
| Integration Tests | Custom test harness | Verifies ctypes bridge correctly calls FFmpeg and returns valid frame data |
| UI Automation Tests | pytest-qt | Simulates button clicks, keyboard shortcuts, menu navigation; validates UI state changes |
| Performance Benchmarks | Custom Python benchmarking script | Measures frame drop %, CPU %, GPU %, RAM during standardized test files |
| Manual QA | Structured checklist | Executed before every release |

### 16.2 Performance Benchmark Test Suite

| Test Case | Pass Criteria |
|---|---|
| H.264 1080p @ 30fps (baseline) | 0% frame drop, CPU under 5%, RAM under 200MB |
| H.265 4K @ 60fps — hardware decode | 0% frame drop, CPU under 15%, GPU decode confirmed active |
| AV1 4K @ 60fps — software decode | Under 2% frame drop, CPU under 80% |
| H.265 8K @ 30fps — maximum stress | Under 1% frame drop, GPU decode confirmed active |
| MKV with 5.1 audio + .ass subtitles simultaneously | 0% frame drop, audio/video sync under +/- 20ms |
| Corrupt / incomplete file | Error dialog shown, no crash, no hang |

### 16.3 Minimum Spec Validation

All benchmark tests must pass on:
- CPU: Intel Core i5-10210U @ 1.60GHz
- RAM: 6 GB
- GPU: Intel UHD 620 integrated (software fallback path must be tested)

### 16.4 CI/CD Integration

GitHub Actions pipelines run unit tests and integration tests automatically on every push to main and on every pull request. Performance benchmarks are run manually before release tagging.

---

## 17. Deployment Strategy

### 17.1 Packaging Tools

| Platform | Tool | Output |
|---|---|---|
| Windows | Nuitka | .exe standalone binary |
| Windows (Optional) | Enigma Virtual Box | Single .exe with all DLLs embedded |
| macOS | Nuitka + py2app | .app bundle inside .dmg disk image |
| Linux | Nuitka + AppImage | Single .AppImage file (runs on any distro) |

**Why Nuitka over PyInstaller:** Nuitka compiles Python to C++ machine code, resulting in approximately 30-50% faster startup, harder reverse engineering, and better ctypes/C extension compatibility.

### 17.2 Bundled Dependencies

These must be included in the app folder and must not rely on the user's system:
- FFmpeg shared libraries: avcodec, avformat, avutil, swresample, swscale
- libass shared library
- SDL2 shared library
- PyQt6 runtime libraries
- ModernGL / OpenGL loader
- Python standard library (compiled by Nuitka)

### 17.3 Distribution

GitHub Releases is the sole distribution channel. GitHub Actions builds binaries for all three platforms automatically on version tag. Users download and run — no installer required.

### 17.4 Auto-Update Mechanism (v1.1)

At startup, the app queries the GitHub Releases API. If a newer version is found, a non-intrusive banner appears: `ZenithPlayer v1.1.0 is available. Download`. No automatic installation — user clicks to download the new binary manually.

### 17.5 Total Cost of Deployment

| Component | Tool | Cost |
|---|---|---|
| Compiler | Nuitka (Open Source) | $0 |
| Code Repository | GitHub | $0 |
| Binary Distribution | GitHub Releases | $0 |
| Auto-Update Checker | GitHub Releases API | $0 |
| CI/CD Build Automation | GitHub Actions | $0 |
| Total | | $0 |

---

## 18. Licensing & Legal

### 18.1 Project License

ZenithPlayer's own source code is released under the **MIT License**. Anyone may use, copy, modify, merge, publish, distribute, sublicense, or sell copies of the software without restriction.

### 18.2 Bundled Library Licenses

| Library | License | Obligation |
|---|---|---|
| FFmpeg | LGPL 2.1+ | Include LGPL.txt, keep as replaceable shared .dll/.so |
| libass | LGPL 2.1+ | Include LGPL.txt, keep as replaceable shared .dll/.so |
| SDL2 | zlib License | Include SDL2-LICENSE.txt (attribution only, very permissive) |
| PyQt6 | GPL / Commercial | Compatible with open-source distribution under GPL. Commercial license required if ever selling the app. |
| ModernGL | MIT | Include MIT.txt |

LGPL is fully compatible with ZenithPlayer's MIT license provided the LGPL libraries remain as separate replaceable shared files (not statically linked).

### 18.3 License Files Distribution

A /licenses/ folder must be included in every distribution package:
```
/licenses/
|-- ZenithPlayer-MIT.txt
|-- FFmpeg-LGPL.txt
|-- libass-LGPL.txt
|-- SDL2-zlib.txt
|-- ModernGL-MIT.txt
|-- PyQt6-GPL.txt
```

---

## 19. Development Roadmap & Milestones

### Milestone 1 — ctypes Bridge & Basic Playback
Goal: Open and play an MP4 file using FFmpeg shared libraries via Python ctypes. No UI. Confirms C bridge and Nuitka compatibility.

Deliverables:
- Python module dynamically loading FFmpeg .dll/.so files at runtime via ctypes
- Decode video frames and print frame timestamps and resolution to console
- Decode and play audio via SDL2
- Nuitka compilation of ctypes module confirmed working

### Milestone 2 — OpenGL Texture Rendering
Goal: Display decoded video frames in a PyQt6 window using ModernGL with Zero-Copy pipeline.

Deliverables:
- PyQt6 window with embedded QOpenGLWidget surface
- YUV to RGB conversion shader implemented
- Video frames uploaded as GPU textures per frame
- Zero-Copy pipeline from FFmpeg decoder output to screen confirmed
- VSync and frame pacing implemented

### Milestone 3 — Hardware Acceleration & HDR
Goal: Enable NVDEC on developer's NVIDIA MX GPU. Confirm software fallback. Implement HDR passthrough.

Deliverables:
- Hardware decoder selection logic cascade (NVDEC -> D3D11VA -> VAAPI -> Software)
- 4K HEVC plays at full frame rate via NVDEC; CPU usage under 15%
- VRAM exhaustion detection and auto-fallback working
- HDR10 passthrough working on HDR display
- SDR tone-mapping fallback working on non-HDR display
- 10-bit OpenGL surface (GL_RGB10_A2) implemented

### Milestone 4 — Full PyQt6 UI
Goal: Complete KMPlayer-style UI with all controls, layout, and theming.

Deliverables:
- Standard window mode with title bar, auto-hide menu bar, control bar
- Borderless fullscreen mode with auto-hiding controls
- Playlist right sidebar (add files, drag reorder, auto-play next)
- All control bar elements implemented
- OSD translucent overlay for hotkey feedback
- Right-click context menu with all items
- Default dark blue QSS theme applied
- High-DPI scaling at 125%, 150%, 200% confirmed
- Full keyboard navigation (Tab + Enter) and tooltips on all controls

### Milestone 5 — Subtitle & Video Filters
Goal: Full subtitle support via libass and real-time video filters.

Deliverables:
- libass integrated via ctypes; .ass, .ssa, .srt all render correctly
- Subtitle auto-detection by matching filename working
- Subtitle delay and font size adjustable in real time
- Brightness, contrast, saturation, hue sliders working via OpenGL shader uniforms
- Deinterlacing filter working

### Milestone 6 — Full Audio System
Goal: Complete audio pipeline with equalizer, surround sound, and device selection.

Deliverables:
- Multi-track audio switching working
- 10-band IIR equalizer with preset save/load
- Volume boost up to 200% without clipping
- Audio delay offset working
- Output device selector populated and functional
- 5.1 and 7.1 channel routing working
- Dolby/DTS bitstream passthrough working

### Milestone 7 — Settings, OS Integration & Persistence
Goal: All settings panels, OS hooks, and state persistence implemented.

Deliverables:
- Full tabbed Settings dialog (all 8 tabs) working
- settings.json read/write for all preferences
- history.db SQLite for resume positions and history
- System tray icon with right-click menu
- File association registration (Windows)
- "Open with ZenithPlayer" OS context menu integration
- Windows taskbar thumbnail controls
- CLI file argument handling
- Error logging to zenithplayer.log

### Milestone 8 — Media Info, Error Handling & QA
Goal: Polish, Media Info panel, all error dialogs, and full test suite.

Deliverables:
- Media Info panel (Ctrl+I) with all fields updating in real time
- All error dialogs and fallback behaviors implemented
- Full unit, integration, UI automation, and performance benchmark suite passing
- All benchmark test cases passing on minimum hardware spec (i5-10210U, 6GB RAM)

### Milestone 9 — Nuitka Build & GitHub Release v1.0.0
Goal: Distributable binaries for Windows, macOS, and Linux.

Deliverables:
- Nuitka build scripts for all three platforms
- /licenses/ folder included in distribution
- GitHub Actions CI/CD pipeline builds and uploads binaries on version tag
- v1.0.0 published to GitHub Releases with Windows .exe, macOS .dmg, Linux .AppImage

---

## 20. PM Improvement Recommendations (v1.1+)

### 20.1 Super-Resolution Upscaling Shader
Real-time upscaling in the OpenGL pipeline:
- Anime4K — open-source, optimized for anime; runs in real time on the MX GPU
- AMD FSR 1.0 — spatial upscaler for any GPU; improves 1080p on 4K displays

User selects algorithm from Settings -> Video -> Upscaler.

### 20.2 Plugin System
Allow Python scripts to extend the player without recompiling the engine:
- /plugins folder scanned at startup
- Each plugin is a .py file with a register(player_api) entry point
- player_api exposes: get_timestamp(), add_toolbar_button(), subscribe_to_event()

### 20.3 Compact / Mini Player Mode
Floating, always-on-top micro window (~300x170px) showing only the video. Accessible from View menu. Useful for multitasking.

### 20.4 Chapter Navigation
For MKV files with embedded chapters:
- Chapter list displayed in the playlist sidebar
- Click a chapter to jump to its timestamp
- Chapter markers shown on the seek bar as tick marks

### 20.5 History & Bookmarks
- Per-file bookmarks: user marks a timestamp with a label and returns to it later
- Bookmarks accessible from the Playback menu
- Stored in the existing bookmarks table in history.db

### 20.6 Auto-Update Mechanism
Query GitHub Releases API at startup and display a non-intrusive update banner if a new version is available.

---

## 21. Risks & Mitigations

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| 8K AV1 software decoding too slow on i5-10210U | High | Medium | Document limitation clearly; display OSD warning; ensure HEVC 8K hardware path works |
| Python GIL blocking decoder thread | Medium | High | All heavy decoding on C++ side of ctypes bridge; Python controller only sends commands |
| libass ctypes integration complexity | Medium | Medium | Dedicated learning phase in Milestone 5; .srt plain-text fallback if blocked |
| Nuitka compilation breaking ctypes dynamic library loading | Low | High | Test Nuitka builds from Milestone 1; use --include-package and --include-data-files flags |
| HDR 10-bit OpenGL surface compatibility on older drivers | Medium | Medium | Test on multiple GPU drivers; provide SDR-only fallback mode toggle in Settings |
| Binary size exceeding 200 MB | Medium | Low | Strip unused FFmpeg encoders from shared libs; audit all bundled assets |
| PyQt6 GPL license conflict if project ever commercializes | Low | High | Document clearly; consider switching to PySide6 (LGPL) before any commercial release |
| SDL2 audio latency on Linux PipeWire | Low | Medium | Test on Ubuntu 22.04; provide ALSA fallback option in Audio settings |

---

## 22. Glossary

| Term | Definition |
|---|---|
| FFmpeg | Free open-source multimedia framework for decoding, encoding, muxing, and streaming any audio/video format |
| libass | Portable C library for SSA/ASS subtitle rendering; used as the industry standard by VLC and MPV |
| NVDEC | NVIDIA's dedicated hardware video decoder engine present on MX, GTX, and RTX GPUs |
| D3D11VA | Microsoft Direct3D 11 Video Acceleration API; hardware decoding on any DirectX 11 GPU on Windows |
| VAAPI | Video Acceleration API; Linux standard for hardware-accelerated video decoding on AMD and Intel GPUs |
| VideoToolbox | Apple's hardware video decode framework on macOS and Apple Silicon |
| Zero-Copy | Rendering technique where decoded video stays on the GPU and is never transferred back to system RAM |
| Nuitka | Python compiler that translates Python source to C++ and compiles to native machine-code executable |
| QSS | Qt Style Sheets; CSS-like language for styling PyQt6/PySide6 UI elements; enables custom themes |
| ctypes | Python standard library module for calling functions in C shared libraries (.dll / .so) from Python |
| AppImage | Linux packaging format that bundles all dependencies into a single portable file |
| ModernGL | Python wrapper for OpenGL 4.5+ simplifying GPU texture management and shader programming |
| A-B Repeat | Playback feature that continuously loops between two user-defined timestamps |
| Chroma Subsampling | Encoding colour at reduced resolution to save bandwidth; 4:4:4 is full quality, 4:2:0 is half |
| IIR Filter | Infinite Impulse Response filter; efficient real-time digital filter used for the audio equalizer |
| OSD | On-Screen Display; translucent overlay showing feedback messages such as volume level or speed |
| PTS | Presentation Timestamp; value embedded in each video frame by FFmpeg indicating when it should be shown |
| HDR10 | High Dynamic Range format using static metadata; supported for passthrough in v1.0 |
| HLG | Hybrid Log-Gamma; broadcast HDR format; supported for passthrough in v1.0 |
| WASAPI | Windows Audio Session API; Microsoft's low-latency audio output API |
| SDL2 | Simple DirectMedia Layer 2; cross-platform C library providing audio, input, and windowing abstractions |
| LGPL | Lesser GNU Public License; allows bundling in non-GPL software provided the library remains replaceable as a shared file |
| Bitstream Passthrough | Sending a Dolby/DTS encoded audio stream directly to an AV receiver without software decoding |
| YUV | Color encoding format used by virtually all compressed video; must be converted to RGB for OpenGL display |
| BT.709 | Standard color space for HD and 4K video content |
| BT.2020 | Wide color gamut standard used for HDR and 8K video content |

---

*End of Document — ZenithPlayer SRS v2.0*
*All decisions confirmed through structured product discovery — Rounds 1 through 4*
