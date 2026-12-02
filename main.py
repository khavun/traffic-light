"""Configurable Raspberry Pi traffic light controller and CLI simulator."""

from __future__ import annotations

import argparse
import sys
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Protocol


class LightState(Enum):
    """Valid states of a standard three-color traffic light."""

    RED = "RED"
    GREEN = "GREEN"
    YELLOW = "YELLOW"


# Physical (BOARD) pin numbers on the 40-pin Raspberry Pi header.
# Pin 6 is GND (common cathode / ground).
DEFAULT_BOARD_PINS: dict[LightState, int] = {
    LightState.GREEN: 8,   # Physical Pin 8  (BCM GPIO 14)
    LightState.YELLOW: 10, # Physical Pin 10 (BCM GPIO 15)
    LightState.RED: 13,    # Physical Pin 13 (BCM GPIO 27)
}

_TRANSITIONS: dict[LightState, LightState] = {
    LightState.RED: LightState.GREEN,
    LightState.GREEN: LightState.YELLOW,
    LightState.YELLOW: LightState.RED,
}

_ANSI_COLORS: dict[LightState, str] = {
    LightState.RED: "\033[91m",
    LightState.GREEN: "\033[92m",
    LightState.YELLOW: "\033[93m",
}
_ANSI_RESET = "\033[0m"


class GpioBackend(Protocol):
    """Minimal GPIO interface for driving traffic light LEDs."""

    def setup(self, pins: dict[LightState, int]) -> None: ...
    def set_active(self, active: LightState) -> None: ...
    def cleanup(self) -> None: ...


class MockGpioBackend:
    """No-op GPIO backend used when running in simulation mode."""

    def setup(self, pins: dict[LightState, int]) -> None:
        self._pins = dict(pins)

    def set_active(self, active: LightState) -> None:
        pass

    def cleanup(self) -> None:
        pass


class RpiGpioBackend:
    """Raspberry Pi GPIO backend using physical BOARD pin numbering."""

    def __init__(self) -> None:
        import RPi.GPIO as GPIO  # type: ignore[import-not-found]

        self._gpio = GPIO
        self._pins: dict[LightState, int] = {}

    def setup(self, pins: dict[LightState, int]) -> None:
        self._pins = dict(pins)
        self._gpio.setmode(self._gpio.BOARD)
        self._gpio.setwarnings(False)
        for pin in self._pins.values():
            self._gpio.setup(pin, self._gpio.OUT, initial=self._gpio.LOW)

    def set_active(self, active: LightState) -> None:
        for state, pin in self._pins.items():
            level = self._gpio.HIGH if state == active else self._gpio.LOW
            self._gpio.output(pin, level)

    def cleanup(self) -> None:
        for pin in self._pins.values():
            self._gpio.output(pin, self._gpio.LOW)
        self._gpio.cleanup(list(self._pins.values()))


def create_backend(simulate: bool) -> tuple[GpioBackend, bool]:
    """Return `(backend, is_simulated)`. Falls back to mock if RPi.GPIO is absent."""
    if simulate:
        return MockGpioBackend(), True
    try:
        return RpiGpioBackend(), False
    except ImportError:
        return MockGpioBackend(), True


@dataclass
class TrafficLight:
    """State machine representing a traffic light with configurable phase durations."""

    red_duration: float = 5.0
    green_duration: float = 5.0
    yellow_duration: float = 2.0
    state: LightState = LightState.RED
    cycles_completed: int = 0
    pins: dict[LightState, int] = field(default_factory=lambda: dict(DEFAULT_BOARD_PINS))

    def __post_init__(self) -> None:
        for name, value in (
            ("red_duration", self.red_duration),
            ("green_duration", self.green_duration),
            ("yellow_duration", self.yellow_duration),
        ):
            if value <= 0:
                raise ValueError(f"{name} must be positive, got {value}")

        if len(set(self.pins.values())) != len(self.pins):
            raise ValueError(f"Each light must use a distinct physical pin: {self.pins}")

    def current_duration(self) -> float:
        """Return the duration in seconds for the current state."""
        durations = {
            LightState.RED: self.red_duration,
            LightState.GREEN: self.green_duration,
            LightState.YELLOW: self.yellow_duration,
        }
        return durations[self.state]

    def step(self) -> LightState:
        """Advance to the next traffic light state and return it."""
        previous = self.state
        self.state = _TRANSITIONS[self.state]
        if previous == LightState.YELLOW and self.state == LightState.RED:
            self.cycles_completed += 1
        return self.state

    def format_state(self, use_color: bool = True) -> str:
        """Format the current state and physical pin for terminal display."""
        label = f"[{self.state.value:<6}]"
        if use_color:
            color = _ANSI_COLORS[self.state]
            label = f"{color}{label}{_ANSI_RESET}"
        pin = self.pins[self.state]
        return f"{label} pin {pin:<2} ({self.current_duration():.1f}s)"


def run_simulation(
    light: TrafficLight,
    backend: GpioBackend,
    cycles: int | None = None,
    speed: float = 1.0,
    use_color: bool = True,
) -> None:
    """Run the traffic light loop until `cycles` complete or interrupted."""
    if speed <= 0:
        raise ValueError(f"speed must be positive, got {speed}")

    backend.setup(light.pins)
    try:
        while cycles is None or light.cycles_completed < cycles:
            backend.set_active(light.state)
            print(light.format_state(use_color=use_color), flush=True)
            time.sleep(light.current_duration() / speed)
            light.step()
    except KeyboardInterrupt:
        print("\nTraffic light stopped.", flush=True)
    finally:
        backend.cleanup()


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments for the traffic light controller."""
    parser = argparse.ArgumentParser(
        description="Control a Raspberry Pi traffic light (or simulate in terminal)."
    )
    parser.add_argument(
        "--cycles",
        type=int,
        default=None,
        help="Number of full RED -> GREEN -> YELLOW cycles to run (default: infinite).",
    )
    parser.add_argument(
        "--red",
        type=float,
        default=5.0,
        help="Duration of the RED phase in seconds (default: 5.0).",
    )
    parser.add_argument(
        "--green",
        type=float,
        default=5.0,
        help="Duration of the GREEN phase in seconds (default: 5.0).",
    )
    parser.add_argument(
        "--yellow",
        type=float,
        default=2.0,
        help="Duration of the YELLOW phase in seconds (default: 2.0).",
    )
    parser.add_argument(
        "--red-pin",
        type=int,
        default=DEFAULT_BOARD_PINS[LightState.RED],
        help="Physical BOARD pin for RED LED (default: 13).",
    )
    parser.add_argument(
        "--green-pin",
        type=int,
        default=DEFAULT_BOARD_PINS[LightState.GREEN],
        help="Physical BOARD pin for GREEN LED (default: 8).",
    )
    parser.add_argument(
        "--yellow-pin",
        type=int,
        default=DEFAULT_BOARD_PINS[LightState.YELLOW],
        help="Physical BOARD pin for YELLOW LED (default: 10).",
    )
    parser.add_argument(
        "--speed",
        type=float,
        default=1.0,
        help="Simulation speed multiplier, e.g. 2.0 runs 2x faster (default: 1.0).",
    )
    parser.add_argument(
        "--simulate",
        action="store_true",
        help="Force terminal simulation without accessing GPIO hardware.",
    )
    parser.add_argument(
        "--no-color",
        action="store_true",
        help="Disable ANSI color codes in terminal output.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """CLI entry point."""
    args = parse_args(argv)
    if args.cycles is not None and args.cycles <= 0:
        print("Error: --cycles must be a positive integer.", file=sys.stderr)
        return 2

    try:
        light = TrafficLight(
            red_duration=args.red,
            green_duration=args.green,
            yellow_duration=args.yellow,
            pins={
                LightState.RED: args.red_pin,
                LightState.GREEN: args.green_pin,
                LightState.YELLOW: args.yellow_pin,
            },
        )
        backend, is_simulated = create_backend(simulate=args.simulate)
        if is_simulated and not args.simulate:
            print(
                "Note: RPi.GPIO not available; running in terminal simulation mode.",
                file=sys.stderr,
            )
        use_color = sys.stdout.isatty() and not args.no_color
        run_simulation(
            light,
            backend=backend,
            cycles=args.cycles,
            speed=args.speed,
            use_color=use_color,
        )
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
