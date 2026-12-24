from backends.base import Backend


class RknnBackend(Backend):
    def open_source(self, stream):
        # Connect the base's source at the pinned base.ref. It must return
        # original-resolution frames; if it cannot, add that to the base first.
        raise NotImplementedError

    def infer(self, model_id, image):
        raise NotImplementedError
