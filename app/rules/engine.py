from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

RuleFunction = Callable[[dict[str, Any]], dict[str, Any]]


@dataclass(frozen=True)
class RuleSpec:
    name: str
    version: str
    transform: RuleFunction


@dataclass(frozen=True)
class RuleExecutionEntry:
    name: str
    version: str


@dataclass(frozen=True)
class RuleExecutionResult:
    payload: dict[str, Any]
    executed_rules: list[RuleExecutionEntry]


class RuleEngine:
    """Deterministic ordered rule execution engine."""

    def __init__(self, rules: list[RuleSpec]) -> None:
        self._rules = list(rules)

    def run(self, payload: dict[str, Any]) -> RuleExecutionResult:
        current = dict(payload)
        executed: list[RuleExecutionEntry] = []
        for rule in self._rules:
            current = rule.transform(current)
            executed.append(RuleExecutionEntry(name=rule.name, version=rule.version))
        return RuleExecutionResult(payload=current, executed_rules=executed)

    @property
    def rules(self) -> list[RuleSpec]:
        return list(self._rules)
