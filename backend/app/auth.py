# A small data box holding the username. frozen=True means it can't be changed after creation.
from dataclasses import dataclass


@dataclass(frozen=True)
class CurrentUser:
    username: str
