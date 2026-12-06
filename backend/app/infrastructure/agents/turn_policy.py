"""Run-local Painter safeguards, applied to normalized operations under the tool lock."""

from collections import Counter
from io import BytesIO

from PIL import Image, ImageChops

from app.domain.painting import RunRequest
from app.infrastructure.agents.vision import snapshot_sha256
from app.infrastructure.canvas import Canvas, CanvasValidationError

MAX_CONSECUTIVE_ERRORS = 5
MAX_STAGNANT_REQUESTS = 3
MAX_REPEAT_REQUESTS = 2
MAX_INITIAL_BACKGROUND_OPERATIONS = 2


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
        self.recovery_error = ""
        self.recovery_code = None
        self.start(1)

    def start(self, number: int):
        self.number = number
        self.initial_png = self.canvas.png_bytes()
        self.attempts = 0
        self.invocations = 0
        self.blocked = 0
        self.primitives = 0
        self.repeated = 0
        self.errors = 0
        self.consecutive_errors = 0
        self.last_error = ""
        self.request_active = False
        self.request_failed = False
        self.deferred_tools = 0
        self.dispatch_errors = 0
        self.committed_tool_counts = Counter()
        self.background_used = 0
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

    @property
    def background_operations_remaining(self):
        if self.number != 1 or self.non_background_used:
            return 0
        return MAX_INITIAL_BACKGROUND_OPERATIONS - self.background_used

    @property
    def background_reset_allowed(self):
        return self.background_operations_remaining > 0

    def reject(self, message, **details):
        self.blocked += 1
        return {"status": "error", "stage": "turn_guard", "message": message, **details}

    def start_request(self):
        """Allow fresh tool attempts only after a new model request is prepared."""
        self.request_active = True
        self.request_failed = False

    def begin_attempt(self):
        self.invocations += 1
        if self.request_failed and not self.reason:
            self.deferred_tools += 1
            self.errors += 1
            return self.reject(
                "Drawing deferred: an earlier tool call in this model response failed. "
                "Inspect the first error and current image before submitting a corrected call. "
                "No operations applied.",
                guard_reason="response_recovery",
            )
        if self.reason:
            result = self.reject(f"Turn guard: {self.reason}. Finish with a truthful summary.")
            self.observe(result, [])
            return result
        if self.attempts >= self.tool_limit:
            self.reason = "painter_tool_limit"
            result = self.reject("Turn tool budget exhausted. Finish this turn.")
            self.observe(result, [])
            return result
        self.attempts += 1
        return None

    def refinement_budget(self, png=None):
        """Expose the net round-start pixel budget, not an estimate of drawn area."""
        if self.number == 1:
            return None
        total = 200 * 200
        current = significant_change(
            self.initial_png, png if png is not None else self.canvas.png_bytes()
        )
        limit = self.request.max_refinement_change
        return {
            "limit_pixels": int(limit * total),
            "changed_pixels": round(current * total),
            "remaining_net_pixels": max(0, int(limit * total) - round(current * total)),
            "limit_fraction": limit,
        }

    def authorize(self, operations):
        """Check the entire normalized batch before it can modify the real canvas."""
        if self.primitives + len(operations) > self.primitive_limit:
            if self.primitives >= self.primitive_limit:
                self.reason = "painter_primitive_limit"
            return self.reject("Too many primitives for the remaining turn budget.")
        background = self.background_used
        other = self.non_background_used
        for index, operation in enumerate(operations, start=1):
            if is_background_reset(operation):
                if self.number > 1 or other or background >= MAX_INITIAL_BACKGROUND_OPERATIONS:
                    if self.number > 1:
                        reason = "Full-canvas resets are not allowed in refinement rounds."
                    elif other:
                        reason = "A full-canvas background must precede all other drawing."
                    else:
                        reason = (
                            "At most two initial full-canvas background operations are allowed."
                        )
                    return self.reject(
                        f"Full-canvas restart blocked at operation {index} "
                        f"({operation['tool']}). {reason} "
                        "Submit local edits only, or an initial background first if permitted. "
                        "No operations were applied.",
                        guard_reason="background_restart",
                        operation_index=index,
                        operation_tool=operation["tool"],
                        background_reset_allowed=self.background_reset_allowed,
                        background_operations_remaining=self.background_operations_remaining,
                    )
                background += 1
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
                budget = self.refinement_budget()
                projected = round(change * 40000)
                return self.reject(
                    "Refinement exceeds cumulative pixel-change budget: "
                    f"{budget['changed_pixels']} pixels changed, "
                    f"{budget['remaining_net_pixels']} net pixels remaining, "
                    f"proposed {projected} of {budget['limit_pixels']} allowed. "
                    "No operations applied. Use a smaller region, thin strokes, or finish "
                    "this turn if no useful local repair fits.",
                    guard_reason="refinement_pixel_budget",
                    refinement_budget=budget,
                    projected_changed_pixels=projected,
                )
        return None

    def observe_dispatch_error(self, message):
        """Account for native dispatch failures that never entered the adapter."""
        self.invocations += 1
        self.attempts += 1
        self.dispatch_errors += 1
        self.observe({"status": "error", "message": str(message)}, [])
        if self.attempts >= self.tool_limit:
            self.reason = self.reason or "painter_tool_limit"

    def observe(self, result, operations):
        if result.get("status") != "ok":
            self.errors += 1
            self.last_error = str(result.get("message", "Drawing tool rejected."))[:400]
            if not self.request_failed:
                self.recovery_error = self.last_error
                self.recovery_code = result.get("error_code")
            if self.request_active:
                self.request_failed = True
            self.consecutive_errors += 1
            if self.consecutive_errors >= MAX_CONSECUTIVE_ERRORS:
                self.reason = self.reason or "painter_consecutive_errors"
            return
        self.consecutive_errors = 0
        self.last_error = ""
        if operations:
            self.recovery_error = ""
            self.recovery_code = None
        self.primitives += len(operations)
        self.committed_tool_counts.update(operation["tool"] for operation in operations)
        self.repeated += result.get("repeated_operations", 0)
        for operation in operations:
            if is_background_reset(operation):
                self.background_used += 1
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
        png = self.canvas.png_bytes()
        with Image.open(BytesIO(self.initial_png)) as first, Image.open(BytesIO(png)) as current:
            red, green, blue = ImageChops.difference(first, current).split()
            maximum = ImageChops.lighter(ImageChops.lighter(red, green), blue)
            bounds = maximum.point(lambda value: 255 if value > 20 else 0).getbbox()
        return {
            "tool_attempts": self.attempts,
            "tool_invocations": self.invocations,
            "blocked_tools": self.blocked,
            "successful_primitives": self.primitives,
            "repeated_operations": self.repeated,
            "tool_errors": self.errors,
            "dispatch_errors": self.dispatch_errors,
            "deferred_tools": self.deferred_tools,
            "committed_tool_counts": dict(self.committed_tool_counts),
            "changed_bounds": list(bounds) if bounds else None,
            "background_reset_allowed": self.background_reset_allowed,
            "background_operations_remaining": self.background_operations_remaining,
            "significant_pixel_change": round(significant_change(self.initial_png, png), 4),
            "refinement_budget": self.refinement_budget(png),
        }
