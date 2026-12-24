"""Detect, crop from the original frame, run the second model.

Knows nothing about the chip: everything hardware-specific is behind `backend`.
"""


class Pipeline:
    def __init__(self, backend, decode_boxes, decode_item):
        self.backend = backend
        self.decode_boxes = decode_boxes  # (outputs, frame) -> [(x0, y0, x1, y1)] in 0..1
        self.decode_item = decode_item    # (outputs) -> dict of result fields

    def process(self, frame):
        boxes = self.decode_boxes(self.backend.infer("detector", frame.image), frame)
        items = []
        for slot, box in enumerate(boxes):
            crop = frame.crop(box)
            fields = self.decode_item(self.backend.infer("recognizer", crop))
            items.append({"slot": slot, "box": list(box), **fields})
        return {"items": items}
