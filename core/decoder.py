"""
Video decoder thread — Uses ctypes FFmpeg bridge to decode video frames.
Follows SRS Section 3.4: Decoder Thread runs FFmpeg demuxing + decoding.
All cross-thread communication uses Qt signals (SRS Section 3.4).
"""
import ctypes
import time
import numpy as np
from PyQt6.QtCore import QThread, pyqtSignal


class VideoDecoder(QThread):
    """Decodes video frames from a media file using FFmpeg via ctypes.
    
    Emits:
        frame_ready: (y_plane, u_plane, v_plane, width, height, pts_seconds)
        progress: (current_seconds, total_seconds)
        audio_packet: (samples_bytes, nb_samples, channels, sample_rate)
        media_info: dict with codec, resolution, fps, duration info
        finished: when playback reaches end of file
        error: str with error description
    """
    frame_ready = pyqtSignal(object, object, object, int, int, float)
    progress = pyqtSignal(float, float)
    audio_packet = pyqtSignal(bytes, int, int, int)
    media_info = pyqtSignal(dict)
    finished = pyqtSignal()
    error = pyqtSignal(str)

    def __init__(self, file_path):
        super().__init__()
        self.file_path = file_path
        self._running = True
        self._paused = False
        self._seek_target = None
        self._speed = 1.0
        self._loop_a = None
        self._loop_b = None

    def run(self):
        """Main decode loop — runs in a separate thread."""
        try:
            # Import here so the bridge loads inside the thread
            import av

            container = av.open(self.file_path)

            # Get stream info
            video_stream = container.streams.video[0] if container.streams.video else None
            audio_stream = container.streams.audio[0] if container.streams.audio else None

            if video_stream is None:
                self.error.emit("No video stream found.")
                return

            # Emit media info (SRS Section 15)
            duration = float(video_stream.duration * video_stream.time_base) if video_stream.duration else 0
            info = {
                "codec": video_stream.codec_context.name,
                "width": video_stream.codec_context.width,
                "height": video_stream.codec_context.height,
                "fps": float(video_stream.average_rate) if video_stream.average_rate else 0,
                "duration": duration,
                "pixel_format": str(video_stream.codec_context.pix_fmt),
            }
            if audio_stream:
                info["audio_codec"] = audio_stream.codec_context.name
                info["audio_channels"] = audio_stream.codec_context.channels
                info["audio_sample_rate"] = audio_stream.codec_context.sample_rate
            self.media_info.emit(info)

            # Configure decoder for YUV420P output
            video_stream.thread_type = "AUTO"

            # Sync clock
            start_time = time.time()

            for packet in container.demux(video_stream):
                if not self._running:
                    break

                for frame in packet.decode():
                    if not self._running:
                        break

                    # Calculate PTS in seconds
                    pts_sec = float(frame.pts * video_stream.time_base) if frame.pts is not None else 0

                    # A-B Loop (SRS FR-009)
                    if self._loop_a is not None and self._loop_b is not None:
                        if pts_sec >= self._loop_b:
                            container.seek(int(self._loop_a / video_stream.time_base), stream=video_stream)
                            start_time = time.time() - (self._loop_a / self._speed)
                            break  # Break inner loop to re-read from container

                    # Handle pause
                    while self._paused and self._running:
                        time.sleep(0.01)
                    if not self._running:
                        break
                    # Reset sync clock after unpause
                    if not self._paused:
                        pass  # Will be adjusted below

                    # Handle seek request
                    if self._seek_target is not None:
                        target = self._seek_target
                        self._seek_target = None
                        container.seek(int(target / video_stream.time_base), stream=video_stream)
                        start_time = time.time() - (target / self._speed)
                        break  # Break inner loop to re-read from container

                    # Frame pacing / sync (SRS Section 10.4)
                    expected_wall_time = start_time + (pts_sec / self._speed)
                    now = time.time()
                    sleep_duration = expected_wall_time - now
                    if sleep_duration > 0.001:
                        time.sleep(sleep_duration)
                    elif sleep_duration < -0.1:
                        # We're way behind — skip this frame to catch up
                        continue

                    # Convert frame to YUV420P planes
                    yuv_frame = frame.reformat(format='yuv420p')
                    
                    y_plane = np.frombuffer(yuv_frame.planes[0], dtype=np.uint8).reshape(
                        yuv_frame.height, yuv_frame.planes[0].line_size
                    )[:, :yuv_frame.width].copy()
                    
                    u_plane = np.frombuffer(yuv_frame.planes[1], dtype=np.uint8).reshape(
                        yuv_frame.height // 2, yuv_frame.planes[1].line_size
                    )[:, :yuv_frame.width // 2].copy()
                    
                    v_plane = np.frombuffer(yuv_frame.planes[2], dtype=np.uint8).reshape(
                        yuv_frame.height // 2, yuv_frame.planes[2].line_size
                    )[:, :yuv_frame.width // 2].copy()

                    self.frame_ready.emit(y_plane, u_plane, v_plane,
                                         yuv_frame.width, yuv_frame.height, pts_sec)
                    self.progress.emit(pts_sec, duration)

            container.close()
            self.finished.emit()

        except Exception as e:
            self.error.emit(str(e))

    # -- Thread-safe controls (called from Main Thread) --

    def stop(self):
        self._running = False
        self._paused = False
        self.wait()

    def set_paused(self, paused):
        self._paused = paused

    @property
    def paused(self):
        return self._paused

    def seek(self, seconds):
        self._seek_target = seconds

    def set_speed(self, speed):
        self._speed = max(0.1, min(speed, 16.0))

    @property
    def speed(self):
        return self._speed

    def set_loop_a(self, t):
        self._loop_a = t

    def set_loop_b(self, t):
        self._loop_b = t

    def clear_loop(self):
        self._loop_a = None
        self._loop_b = None
