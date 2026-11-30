"""A single-line label that shrinks its text instead of cutting it off."""

from __future__ import annotations

from gi.repository import Gtk, Pango


class FittingLabel(Gtk.Label):
    """A label that scales its font down so the whole text stays visible.

    The font size coming from CSS is the maximum: text is only ever scaled
    down. Ellipsizing stays enabled purely as a fallback for widths below the
    readability floor, and because it keeps the label's minimum width small, so
    a narrow container hands the label a smaller allocation instead of
    overflowing; at that allocation the text is scaled to fit, so no ellipsis
    shows in practice.

    Two details stop the scaling from feeding back into the layout:

    * the text is measured through a plain widget layout, not the label's own
      one: the label layout carries the scale attribute, so it would measure the
      already shrunken text and shrink it further on every allocation;
    * the height stays at the unscaled line height, so a smaller text does not
      shrink the label, and with it the pill or row that wraps it.

    The width the label is allocated has to come from the container as well, so
    a `FittingLabel` must fill its parent horizontally (`halign` ``FILL``) and
    centre its text with ``xalign``. A centred label is allocated its own natural
    width, which shrinks with the text, and the fit would walk the text down on
    every allocation while the surrounding box keeps its size.
    """

    #: Keeps absurdly narrow allocations from producing unreadable text.
    _MIN_SCALE = 0.5

    #: Pixels left free so rounded glyph edges are not clipped.
    _PADDING = 2

    def __init__(self) -> None:
        super().__init__()
        self._scale = 1.0
        self._unscaled_height = 0
        self.set_wrap(False)
        self.set_single_line_mode(True)
        self.set_ellipsize(Pango.EllipsizeMode.END)

    def do_size_allocate(self, width: int, height: int, baseline: int) -> None:
        # Fit before the label lays its text out, so the frame that allocates
        # the new width already paints the scaled text.
        self._fit_text(width)
        Gtk.Label.do_size_allocate(self, width, height, baseline)

    def do_measure(self, orientation: Gtk.Orientation, for_size: int):
        minimum, natural, minimum_baseline, natural_baseline = (
            Gtk.Label.do_measure(self, orientation, for_size)
        )
        if orientation != Gtk.Orientation.VERTICAL:
            # A horizontal measurement has no baseline. The C implementation
            # leaves the out parameters untouched for it, so they arrive here as
            # zero and GTK warns about a "horizontal baseline"; -1 means none.
            return minimum, natural, -1, -1

        # The label keeps the height it has at full size, so a scaled down text
        # does not resize the container that wraps it. An empty label reports no
        # line height, so it must not become the reference.
        if not self.get_text():
            return minimum, natural, minimum_baseline, natural_baseline
        if self._scale == 1.0:
            self._unscaled_height = natural
        elif self._unscaled_height:
            minimum = natural = self._unscaled_height
        return minimum, natural, minimum_baseline, natural_baseline

    def get_scale(self) -> float:
        """Returns the current font scale, where 1.0 is the CSS size."""
        return self._scale

    def _fit_text(self, width: int) -> None:
        text = self.get_text()
        if not text or width <= 0:
            return

        text_width = self._measure_text_width(text)
        if text_width <= 0:
            return

        if text_width <= width:
            scale = 1.0
        elif round(text_width * self._scale) <= width:
            # The text already fits at the current scale, so there is nothing to
            # do. This keeps the fit from chasing its own result when a container
            # sizes the label from its content.
            return
        else:
            available = max(width - self._PADDING, 1)
            scale = max(min(available / text_width, 1.0), self._MIN_SCALE)
        scale = round(scale, 3)
        if abs(scale - self._scale) < 0.001:
            return

        self._scale = scale
        if scale == 1.0:
            self.set_attributes(None)
            return

        attributes = Pango.AttrList()
        attributes.insert(Pango.attr_scale_new(scale))
        self.set_attributes(attributes)

    def _measure_text_width(self, text: str) -> int:
        """Measures the text at its CSS size, ignoring the current scale.

        ``Gtk.Label``'s own layout carries the scale attribute, so measuring
        through it would hand back the shrunken width and every allocation would
        shrink the text a little more.
        """
        return Gtk.Widget.create_pango_layout(self, text).get_pixel_size()[0]
