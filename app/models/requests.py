"""Pydantic request models for FractalVision Lab API."""

from pydantic import BaseModel, Field, model_validator

from app.models.enums import AnalysisMode, ThresholdMethod


class AnalyzeRequestParams(BaseModel):
    """Parameters for single image analysis (parsed from multipart form fields)."""
    analysis_mode: AnalysisMode = AnalysisMode.FULL_MASK
    threshold_method: ThresholdMethod = ThresholdMethod.OTSU
    manual_threshold: int | None = Field(None, ge=0, le=255)
    invert: bool = False
    denoise: bool = False
    blur_level: int = Field(default=0, ge=0)
    box_sizes: str | None = Field(
        default=None,
        description="Comma-separated powers of 2, e.g. '4,8,16,32,64,128,256'",
    )
    grid_offsets: str = Field(
        default="0,0.25,0.5,0.75",
        description="Comma-separated grid origin offsets as fractions of box size",
    )
    run_sensitivity: bool = False


class GenerateFractalRequest(BaseModel):
    """Request body for standard fractal generation and analysis."""
    iterations: int = Field(default=5, ge=1, le=12)
    image_size: int = Field(default=1024, ge=128, le=4096)
    box_sizes: list[int] | None = Field(
        default=None,
        description="Custom box sizes (powers of 2). Auto-selected if not provided.",
    )

    @model_validator(mode="after")
    def validate_box_sizes(self) -> "GenerateFractalRequest":
        """Ensure optional custom box sizes are bounded, distinct, and valid for regression."""
        if self.box_sizes is None:
            return self
        if not (2 <= len(self.box_sizes) <= 32):
            raise ValueError("box_sizes must contain between 2 and 32 values.")
        if any(size < 2 or size > self.image_size for size in self.box_sizes):
            raise ValueError(
                f"Each box_size must be between 2 and image_size ({self.image_size})."
            )
        if len(set(self.box_sizes)) != len(self.box_sizes):
            raise ValueError("box_sizes must not contain duplicate values.")
        return self
