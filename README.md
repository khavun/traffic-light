# Traffic Light

A configurable Raspberry Pi GPIO traffic light controller and terminal simulator written in Python.

## Structure

```text
traffic-light/
├── pyproject.toml
├── main.py
└── README.md
```

## Wiring (Raspberry Pi 40-Pin Header)

Using physical (`BOARD`) pin numbering:

| Signal | Physical Pin | BCM GPIO | Wire / Note |
| --- | --- | --- | --- |
| `GND` | **Pin 6** | — | Black wire (common ground) |
| `GREEN` | **Pin 8** | `GPIO 14` | Also UART TXD (disable serial console if it stays lit/flickers) |
| `YELLOW` | **Pin 10** | `GPIO 15` | Also UART RXD (disable serial console if it stays lit/flickers) |
| `RED` | **Pin 13** | `GPIO 27` | General-purpose GPIO |

> Make sure each LED has a current-limiting resistor (e.g. 220 Ω–330 Ω) in series unless you are using a pre-built traffic light module with built-in resistors.

## Requirements

- Python 3.12+
- On Raspberry Pi: `RPi.GPIO` (`pip install ".[rpi]"`)
- On macOS / Linux dev machines: no dependencies required (automatically falls back to terminal simulation)

## Usage

Run on Raspberry Pi (press `Ctrl+C` to stop and turn off all LEDs):

```bash
python3 main.py
```

Force simulation mode or run for a fixed number of cycles:

```bash
python3 main.py --simulate --cycles 2 --red 3 --green 4 --yellow 1.5 --speed 5
```

## Options

| Flag | Default | Description |
| --- | --- | --- |
| `--cycles` | infinite | Number of full `RED -> GREEN -> YELLOW` cycles to run |
| `--red` | `5.0` | Duration of the `RED` phase in seconds |
| `--green` | `5.0` | Duration of the `GREEN` phase in seconds |
| `--yellow` | `2.0` | Duration of the `YELLOW` phase in seconds |
| `--red-pin` | `13` | Physical `BOARD` pin for the `RED` LED |
| `--green-pin` | `8` | Physical `BOARD` pin for the `GREEN` LED |
| `--yellow-pin` | `10` | Physical `BOARD` pin for the `YELLOW` LED |
| `--speed` | `1.0` | Speed multiplier (e.g. `2.0` runs twice as fast) |
| `--simulate` | `false` | Force terminal simulation without accessing GPIO |
| `--no-color` | `false` | Disable ANSI color output |

## State Machine

```text
RED (Pin 13) -> GREEN (Pin 8) -> YELLOW (Pin 10) -> RED (Pin 13)
```
