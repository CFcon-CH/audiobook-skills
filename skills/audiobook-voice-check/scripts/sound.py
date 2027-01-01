"""Read a speech WAV with 16, 24 or 32 bit or 32-bit float. Needs scipy."""
import warnings

from scipy.io import wavfile


def read(path):
    """First channel on the scale of 16 bit, and the sample rate. Raises ValueError for anything else."""
    with warnings.catch_warnings():
        # markers and other extra data are no problem
        warnings.simplefilter("ignore", wavfile.WavFileWarning)
        rate, x = wavfile.read(path)
    scale = {"int16": 1, "int32": 2 ** -16, "float32": 2 ** 15}.get(x.dtype.name)
    if scale is None:
        raise ValueError("not a WAV with 16, 24 or 32 bit, or 32-bit float")
    return (x if x.ndim == 1 else x[:, 0]) * float(scale), rate
