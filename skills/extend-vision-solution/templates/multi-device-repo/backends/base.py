"""What a backend provides: frames and inference, nothing else."""
from abc import ABC, abstractmethod


class Frame(ABC):
    image = None  # the full frame at camera resolution

    @abstractmethod
    def crop(self, box):
        """Pixels of a normalised (x0, y0, x1, y1) box, cut from the original frame."""


class Backend(ABC):
    @abstractmethod
    def open_source(self, stream):
        """Return the base's frame source for this stream; do not open the URL here."""

    @abstractmethod
    def infer(self, model_id, image):
        """Preprocess for this model, run it, return the raw outputs."""
