"""
FFmpeg ctypes bridge — Minimal bindings for avformat, avcodec, avutil, swscale, swresample.
Follows SRS Section 3.2: ctypes bridge to FFmpeg shared libraries.
"""
import ctypes
import ctypes.util
import os
import sys
import platform

# ---------------------------------------------------------------------------
# Library loading helpers
# ---------------------------------------------------------------------------

_LIBS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "libs")

def _find_lib(name):
    """Find a shared library by name, searching our bundled libs/ dir first."""
    # 1. Look in bundled libs/ directory
    if platform.system() == "Windows":
        candidates = [
            os.path.join(_LIBS_DIR, f"{name}.dll"),
            os.path.join(_LIBS_DIR, f"lib{name}.dll"),
        ]
        # Also check for versioned names like avcodec-61.dll
        for f in os.listdir(_LIBS_DIR) if os.path.isdir(_LIBS_DIR) else []:
            if f.lower().startswith(name.lower()) and f.endswith(".dll"):
                candidates.append(os.path.join(_LIBS_DIR, f))
    else:
        candidates = [
            os.path.join(_LIBS_DIR, f"lib{name}.so"),
        ]

    for path in candidates:
        if os.path.exists(path):
            return path

    # 2. Fallback to system path
    found = ctypes.util.find_library(name)
    return found


def _load_lib(name):
    """Load a shared library, raising a clear error if not found.""" 
    path = _find_lib(name)
    if path is None:
        raise FileNotFoundError(
            f"Cannot find {name} shared library. "
            f"Please place FFmpeg DLLs in: {_LIBS_DIR}"
        )
    return ctypes.CDLL(path)


# ---------------------------------------------------------------------------
# C struct definitions (minimal — only what we need)
# ---------------------------------------------------------------------------

class AVRational(ctypes.Structure):
    _fields_ = [("num", ctypes.c_int), ("den", ctypes.c_int)]

    def to_float(self):
        if self.den == 0:
            return 0.0
        return self.num / self.den


# Opaque pointers — we don't need to peek inside these structs,
# we only pass their pointers to FFmpeg functions.
class AVFormatContext(ctypes.Structure):
    pass

class AVCodecContext(ctypes.Structure):
    pass

class AVCodec(ctypes.Structure):
    pass

class AVFrame(ctypes.Structure):
    pass

class AVPacket(ctypes.Structure):
    pass

class AVStream(ctypes.Structure):
    pass

class SwsContext(ctypes.Structure):
    pass

class SwrContext(ctypes.Structure):
    pass


# Pointer types
AVFormatContextPtr = ctypes.POINTER(AVFormatContext)
AVCodecContextPtr = ctypes.POINTER(AVCodecContext)
AVCodecPtr = ctypes.POINTER(AVCodec)
AVFramePtr = ctypes.POINTER(AVFrame)
AVPacketPtr = ctypes.POINTER(AVPacket)
AVStreamPtr = ctypes.POINTER(AVStream)
SwsContextPtr = ctypes.POINTER(SwsContext)
SwrContextPtr = ctypes.POINTER(SwrContext)


# ---------------------------------------------------------------------------
# Constants from FFmpeg headers
# ---------------------------------------------------------------------------

AVMEDIA_TYPE_VIDEO = 0
AVMEDIA_TYPE_AUDIO = 1

AV_PIX_FMT_YUV420P = 0
AV_PIX_FMT_RGB24 = 2
AV_PIX_FMT_NV12 = 23

AV_SAMPLE_FMT_S16 = 1
AV_SAMPLE_FMT_FLT = 3
AV_SAMPLE_FMT_FLTP = 8

AVERROR_EOF = -541478725  # FFERRTAG(0xF8,'E','O','F')
AVERROR_EAGAIN = -11

AV_CH_LAYOUT_STEREO = 3
AV_TIME_BASE = 1000000


# ---------------------------------------------------------------------------
# FFmpeg library bindings
# ---------------------------------------------------------------------------

class FFmpegBridge:
    """Minimal ctypes bindings for FFmpeg shared libraries."""

    def __init__(self):
        # Add libs directory to DLL search path on Windows
        if platform.system() == "Windows" and os.path.isdir(_LIBS_DIR):
            os.add_dll_directory(_LIBS_DIR)
            os.environ["PATH"] = _LIBS_DIR + os.pathsep + os.environ.get("PATH", "")

        self.avutil = _load_lib("avutil")
        self.avcodec = _load_lib("avcodec")
        self.avformat = _load_lib("avformat")
        self.swscale = _load_lib("swscale")
        self.swresample = _load_lib("swresample")

        self._setup_avutil()
        self._setup_avformat()
        self._setup_avcodec()
        self._setup_swscale()
        self._setup_swresample()

    # -- avutil --
    def _setup_avutil(self):
        lib = self.avutil

        lib.av_frame_alloc.restype = AVFramePtr
        lib.av_frame_alloc.argtypes = []

        lib.av_frame_free.restype = None
        lib.av_frame_free.argtypes = [ctypes.POINTER(AVFramePtr)]

        lib.av_frame_unref.restype = None
        lib.av_frame_unref.argtypes = [AVFramePtr]

        lib.av_malloc.restype = ctypes.c_void_p
        lib.av_malloc.argtypes = [ctypes.c_size_t]

        lib.av_free.restype = None
        lib.av_free.argtypes = [ctypes.c_void_p]

        lib.av_image_get_buffer_size.restype = ctypes.c_int
        lib.av_image_get_buffer_size.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int]

        lib.av_image_fill_arrays.restype = ctypes.c_int
        lib.av_image_fill_arrays.argtypes = [
            ctypes.POINTER(ctypes.c_void_p),  # dst_data[4]
            ctypes.POINTER(ctypes.c_int),      # dst_linesize[4]
            ctypes.c_void_p,                   # src
            ctypes.c_int,                      # pix_fmt
            ctypes.c_int, ctypes.c_int,        # width, height
            ctypes.c_int,                      # align
        ]

    # -- avformat --
    def _setup_avformat(self):
        lib = self.avformat

        lib.avformat_open_input.restype = ctypes.c_int
        lib.avformat_open_input.argtypes = [
            ctypes.POINTER(AVFormatContextPtr),
            ctypes.c_char_p,
            ctypes.c_void_p,
            ctypes.c_void_p,
        ]

        lib.avformat_find_stream_info.restype = ctypes.c_int
        lib.avformat_find_stream_info.argtypes = [AVFormatContextPtr, ctypes.c_void_p]

        lib.avformat_close_input.restype = None
        lib.avformat_close_input.argtypes = [ctypes.POINTER(AVFormatContextPtr)]

        lib.av_find_best_stream.restype = ctypes.c_int
        lib.av_find_best_stream.argtypes = [
            AVFormatContextPtr,
            ctypes.c_int,       # type
            ctypes.c_int,       # wanted_stream_nb
            ctypes.c_int,       # related_stream
            ctypes.POINTER(AVCodecPtr),  # decoder_ret
            ctypes.c_int,       # flags
        ]

        lib.av_read_frame.restype = ctypes.c_int
        lib.av_read_frame.argtypes = [AVFormatContextPtr, AVPacketPtr]

        lib.av_seek_frame.restype = ctypes.c_int
        lib.av_seek_frame.argtypes = [AVFormatContextPtr, ctypes.c_int, ctypes.c_int64, ctypes.c_int]

    # -- avcodec --
    def _setup_avcodec(self):
        lib = self.avcodec

        lib.avcodec_alloc_context3.restype = AVCodecContextPtr
        lib.avcodec_alloc_context3.argtypes = [AVCodecPtr]

        lib.avcodec_free_context.restype = None
        lib.avcodec_free_context.argtypes = [ctypes.POINTER(AVCodecContextPtr)]

        lib.avcodec_parameters_to_context.restype = ctypes.c_int
        lib.avcodec_parameters_to_context.argtypes = [AVCodecContextPtr, ctypes.c_void_p]

        lib.avcodec_open2.restype = ctypes.c_int
        lib.avcodec_open2.argtypes = [AVCodecContextPtr, AVCodecPtr, ctypes.c_void_p]

        lib.avcodec_send_packet.restype = ctypes.c_int
        lib.avcodec_send_packet.argtypes = [AVCodecContextPtr, AVPacketPtr]

        lib.avcodec_receive_frame.restype = ctypes.c_int
        lib.avcodec_receive_frame.argtypes = [AVCodecContextPtr, AVFramePtr]

        lib.av_packet_alloc.restype = AVPacketPtr
        lib.av_packet_alloc.argtypes = []

        lib.av_packet_free.restype = None
        lib.av_packet_free.argtypes = [ctypes.POINTER(AVPacketPtr)]

        lib.av_packet_unref.restype = None
        lib.av_packet_unref.argtypes = [AVPacketPtr]

    # -- swscale --
    def _setup_swscale(self):
        lib = self.swscale

        lib.sws_getContext.restype = SwsContextPtr
        lib.sws_getContext.argtypes = [
            ctypes.c_int, ctypes.c_int, ctypes.c_int,  # src w, h, fmt
            ctypes.c_int, ctypes.c_int, ctypes.c_int,  # dst w, h, fmt
            ctypes.c_int,       # flags (SWS_BILINEAR = 2)
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
        ]

        lib.sws_scale.restype = ctypes.c_int
        lib.sws_scale.argtypes = [
            SwsContextPtr,
            ctypes.POINTER(ctypes.c_void_p),  # srcSlice
            ctypes.POINTER(ctypes.c_int),      # srcStride
            ctypes.c_int, ctypes.c_int,        # srcSliceY, srcSliceH
            ctypes.POINTER(ctypes.c_void_p),  # dst
            ctypes.POINTER(ctypes.c_int),      # dstStride
        ]

        lib.sws_freeContext.restype = None
        lib.sws_freeContext.argtypes = [SwsContextPtr]

    # -- swresample --
    def _setup_swresample(self):
        lib = self.swresample

        lib.swr_alloc_set_opts.restype = SwrContextPtr
        lib.swr_alloc_set_opts.argtypes = [
            SwrContextPtr,
            ctypes.c_int64,  # out_ch_layout
            ctypes.c_int,    # out_sample_fmt
            ctypes.c_int,    # out_sample_rate
            ctypes.c_int64,  # in_ch_layout
            ctypes.c_int,    # in_sample_fmt
            ctypes.c_int,    # in_sample_rate
            ctypes.c_int,    # log_offset
            ctypes.c_void_p, # log_ctx
        ]

        lib.swr_init.restype = ctypes.c_int
        lib.swr_init.argtypes = [SwrContextPtr]

        lib.swr_convert.restype = ctypes.c_int
        lib.swr_convert.argtypes = [
            SwrContextPtr,
            ctypes.POINTER(ctypes.c_void_p),  # out
            ctypes.c_int,                      # out_count
            ctypes.POINTER(ctypes.c_void_p),  # in
            ctypes.c_int,                      # in_count
        ]

        lib.swr_free.restype = None
        lib.swr_free.argtypes = [ctypes.POINTER(SwrContextPtr)]


# ---------------------------------------------------------------------------
# High-level helpers
# ---------------------------------------------------------------------------

# Offsets into opaque structs — these are ABI-dependent and match FFmpeg 7.x/8.x
# We read fields via ctypes pointer arithmetic since we declared opaque structs.
# A safer alternative is to use av_frame_get_* accessors, but many don't exist.

def _read_int(ptr, byte_offset):
    """Read a c_int at a byte offset from a ctypes pointer."""
    addr = ctypes.cast(ptr, ctypes.c_void_p).value + byte_offset
    return ctypes.c_int.from_address(addr).value

def _read_int64(ptr, byte_offset):
    addr = ctypes.cast(ptr, ctypes.c_void_p).value + byte_offset
    return ctypes.c_int64.from_address(addr).value

def _read_ptr(ptr, byte_offset):
    addr = ctypes.cast(ptr, ctypes.c_void_p).value + byte_offset
    return ctypes.c_void_p.from_address(addr).value


# Singleton bridge instance
_bridge = None

def get_bridge():
    """Get or create the global FFmpeg bridge instance."""
    global _bridge
    if _bridge is None:
        _bridge = FFmpegBridge()
    return _bridge
