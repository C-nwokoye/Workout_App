# domain errors, so callers (like the API) can tell these cases apart without knowing how they are detected
# invalid input is reported with the built-in ValueError

class NotFoundError(Exception):
    """The requested user, profile, or program day does not exist."""

class ConflictError(Exception):
    """The request clashes with what is already saved, e.g. logging a program day twice."""
