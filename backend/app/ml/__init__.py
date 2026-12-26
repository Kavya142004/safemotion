"""ONNX Runtime can send usage statistics to Microsoft. This must be off before it is imported."""

import os

os.environ["ORT_DISABLE_TELEMETRY"] = "1"
