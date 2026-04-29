from __future__ import annotations

from ...dialogs import AddCategoryDialog as LegacyAddCategoryDialog


class AddCategoryDialog(LegacyAddCategoryDialog):
    """Thin wrapper to keep existing dialog behavior and new UI imports."""

