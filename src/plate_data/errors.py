"""Errors that stop a render or a check before any guess is made."""


class PlateError(Exception):
    """A required input is missing, inconsistent, or already used.

    Messages start with ``STOP:`` so a worker can quote them as written.
    """
