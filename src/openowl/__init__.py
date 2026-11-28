"""Open Eyes by Move Weight: desktop vision/control and homelab operations over MCP."""

import os as _os

__version__ = "0.3.2"

# numpy/OpenCV are only used for rare annotate/OCR paths. A default OpenBLAS
# pool reserves a buffer per CPU thread (hundreds of MB in a long-lived MCP
# server); one thread is plenty for the small images Open Eyes processes.
for _var in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    _os.environ.setdefault(_var, "1")
