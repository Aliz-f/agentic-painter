"""Run-local Painter safeguards, applied to normalized operations under the tool lock."""

from io import BytesIO

from PIL import Image, ImageChops

from app.domain.painting import RunRequest
from app.infrastructure.agents.vision import snapshot_sha256
from app.infrastructure.canvas import Canvas, CanvasValidationError

MAX_CONSECUTIVE_ERRORS = 5
MAX_STAGNANT_REQUESTS = 3
MAX_REPEAT_REQUESTS = 2


def significant_change(before: bytes, after: bytes) -> float:
    """Fraction of pixels with at least one RGB channel changed by more than 20."""
    with Image.open(BytesIO(before)) as first, Image.open(BytesIO(after)) as second:
        red, green, blue = ImageChops.difference(first, second).split()
        maximum = ImageChops.lighter(ImageChops.lighter(red, green), blue)
        return sum(maximum.histogram()[21:]) / (first.width * first.height)


def is_background_reset(operation: dict) -> bool:
    name = operation["tool"]
    args = operation["arguments"]
    if name == "fill_background":
        return args.get("opacity", 1) > 0
    return (
        name in {"draw_rectangle", "draw_gradient", "draw_rounded_rectangle"}
        and args.get("opacity", 1) >= 0.9
        and (args.get("x1"), args.get("y1"), args.get("x2"), args.get("y2")) == (0, 0, 199, 199)
    )


class PainterTurnPolicy:
    """Bound each native Painter turn without selecting or running the next agent."""

    def __init__(self, request: RunRequest, canvas: Canvas):
        self.request = request
        self.canvas = canvas
        self.start(1)

    def start(self, number: int):
        self.number = number
        self.initial_png = self.canvas.png_bytes()
        self.attempts = 0
        self.blocked = 0
        self.primitives = 0
        self.repeated = 0
        self.errors = 0
        self.consecutive_errors = 0
        self.last_error = ""
        self.background_used = False
        self.non_background_used = False
        self.seen = {snapshot_sha256(self.initial_png)}
        self.stagnant_requests = 0
        self.repeat_requests = 0
        self.last_primitives = 0
        self.last_repeated = 0
        self.reason = None

    @property
    def primitive_limit(self):
        if self.number == 1:
            return self.request.max_painter_primitives
        return self.request.max_refinement_primitives

    @property
    def tool_limit(self):
        return self.request.max_painter_tools

    def reject(self, message):
        self.blocked += 1
        return {"status": "error", "stage": "turn_guard", "message": message}

    def begin_attempt(self):
        if self.reason:
            return self.reject(f"Turn guard: {self.reason}. Finish with a truthful summary.")
        if self.attempts >= self.tool_limit:
            self.reason = "painter_tool_limit"
            return self.reject("Turn tool budget exhausted. Finish this turn.")
        self.attempts += 1
        return None

    def authorize(self, operations):
        """Check the entire normalized batch before it can modify the real canvas."""
        if self.primitives + len(operations) > self.primitive_limit:
            if self.primitives >= self.primitive_limit:
                self.reason = "painter_primitive_limit"
            return self.reject("Too many primitives for the remaining turn budget.")
        background = self.background_used
        other = self.non_background_used
        for operation in operations:
            if is_background_reset(operation):
                if self.number > 1 or background or other:
                    return self.reject(
                        "Full-canvas restart blocked; remove the fill or full-size gradient/rectangle "
                        "from the batch and submit only local edits. No operations were applied."
                    )
                background = True
            else:
                other = True
        if self.number > 1 and self.request.max_refinement_change < 1:
            staged = self.canvas.fork()
            try:
                staged.draw_batch(operations)
            except CanvasValidationError as exc:
                return self.reject(str(exc))
            change = significant_change(self.initial_png, staged.png_bytes())
            if change > self.request.max_refinement_change:
                return self.reject(
                    "Refinement exceeds cumulative pixel-change budget; use smaller local edits."
                )
        return None

    def observe(self, result, operations):
        if result.get("status") != "ok":
            self.errors += 1
            self.last_error = str(result.get("message", "Drawing tool rejected."))[:400]
            self.consecutive_errors += 1
            if self.consecutive_errors >= MAX_CONSECUTIVE_ERRORS:
                self.reason = self.reason or "painter_consecutive_errors"
            return
        self.consecutive_errors = 0
        self.last_error = ""
        self.primitives += len(operations)
        self.repeated += result.get("repeated_operations", 0)
        for operation in operations:
            if is_background_reset(operation):
                self.background_used = True
            else:
                self.non_background_used = True
        if self.primitives >= self.primitive_limit:
            self.reason = self.reason or "painter_primitive_limit"
        if self.attempts >= self.tool_limit:
            self.reason = self.reason or "painter_tool_limit"

    def observe_request_boundary(self, png: bytes):
        """Detect exact repeated frames and repetition-heavy successive model responses."""
        digest = snapshot_sha256(png)
        self.stagnant_requests = self.stagnant_requests + 1 if digest in self.seen else 0
        self.seen.add(digest)
        primitives = self.primitives - self.last_primitives
        repeated = self.repeated - self.last_repeated
        self.repeat_requests = (
            self.repeat_requests + 1 if primitives and repeated * 2 >= primitives else 0
        )
        self.last_primitives = self.primitives
        self.last_repeated = self.repeated
        if self.stagnant_requests >= MAX_STAGNANT_REQUESTS:
            self.reason = self.reason or "painter_stagnant_canvas"
        if self.repeat_requests >= MAX_REPEAT_REQUESTS:
            self.reason = self.reason or "painter_repeated_operations"

    def metrics(self):
        return {
            "tool_attempts": self.attempts,
            "blocked_tools": self.blocked,
            "successful_primitives": self.primitives,
            "repeated_operations": self.repeated,
            "tool_errors": self.errors,
            "significant_pixel_change": round(
                significant_change(self.initial_png, self.canvas.png_bytes()), 4
            ),
        }
