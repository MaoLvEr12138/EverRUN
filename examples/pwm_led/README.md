# PeriphX STM32F103C8T6 Breathing LED Example

This example drives two PeriphX `pwm_led` instances from an STM32F103C8T6 over SPI. The MCU sweeps the PWM duty cycle to produce a breathing-light effect.

## Target Platform

- MCU: STM32F103C8T6
- IDE: Keil MDK-ARM uVision 5
- Compiler: Arm Compiler 5
- SPI: master, Mode 0, 8-bit, MSB first, manual CS

## Source Layout

- `src/manifest/manifest.yaml`: FPGA component, pin, and service configuration
- `src/mcu/main.c`: STM32 SPI transport and breathing-light application
- `src/mcu/Delay.c` and `Delay.h`: example timing helpers

`periphx_sdk.c` and `periphx_sdk.h` are generated artifacts and are intentionally not stored under `src/mcu/`.

## Generate Matching Artifacts

From the PeriphX repository root, run:

```powershell
python -m mlr build --workspace examples/pwm_led/src/manifest --generate-only
```

This writes:

- `examples/pwm_led/src/manifest/dist/rtl/periphx_generated.v`
- `examples/pwm_led/src/manifest/dist/sdk/periphx_sdk.c`
- `examples/pwm_led/src/manifest/dist/sdk/periphx_sdk.h`
- `examples/pwm_led/src/manifest/dist/meta/service_map.json`

To run Quartus and produce the matching FPGA bitstream, omit `--generate-only`:

```powershell
python -m mlr build --workspace examples/pwm_led/src/manifest
```

The full flow writes `examples/pwm_led/src/manifest/dist/periphx_generated.sof`. The `EDA_path` in the example manifest must point to a valid `quartus_sh` executable.

## MCU Build

1. Add `src/mcu/main.c`, `Delay.c`, and `Delay.h` to the STM32 Keil project.
2. Add the generated `manifest/dist/sdk/periphx_sdk.c` to the project.
3. Add `manifest/dist/sdk/` to the compiler include paths so `main.c` can include `periphx_sdk.h`.
4. Build with Arm Compiler 5 and flash the STM32F103C8T6.
5. Program the FPGA with the bitstream produced from the same manifest.

## Expected Behavior

- The STM32 periodically updates both PWM services through PeriphX.
- The LEDs show a smooth breathing effect after boot.

If the LEDs only blink or stay fixed, check the SPI mode, manual CS timing, wiring, clock rate, and that the MCU SDK and FPGA bitstream were generated from the same manifest.
