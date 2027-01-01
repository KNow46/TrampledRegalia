"""Kinds of territory. Some field buildings can only stand on some of them."""

from enum import StrEnum


class Terrain(StrEnum):
    PLAIN = "plain"
    GOLD = "gold"
