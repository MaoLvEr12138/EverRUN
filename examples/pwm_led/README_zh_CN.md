# PeriphX STM32F103C8T6 呼吸灯示例

本示例通过 SPI 从 STM32F103C8T6 驱动两个 PeriphX `pwm_led` 实例。MCU 连续调整 PWM 占空比，实现呼吸灯效果。

## 目标平台

- MCU：STM32F103C8T6
- IDE：Keil MDK-ARM uVision 5
- 编译器：Arm Compiler 5
- SPI：主机、Mode 0、8 位、MSB first、手动 CS

## 源码结构

- `src/manifest/manifest.yaml`：FPGA 组件、引脚和服务配置
- `src/mcu/main.c`：STM32 SPI 传输适配和呼吸灯应用
- `src/mcu/Delay.c` 和 `Delay.h`：示例延时工具

`periphx_sdk.c` 和 `periphx_sdk.h` 是生成物，因此不再存放在 `src/mcu/` 中。

## 生成配套产物

在 PeriphX 仓库根目录运行：

```powershell
python -m mlr build --workspace examples/pwm_led/src/manifest --generate-only
```

该命令会生成：

- `examples/pwm_led/src/manifest/dist/rtl/periphx_generated.v`
- `examples/pwm_led/src/manifest/dist/sdk/periphx_sdk.c`
- `examples/pwm_led/src/manifest/dist/sdk/periphx_sdk.h`
- `examples/pwm_led/src/manifest/dist/meta/service_map.json`

如果要调用 Quartus 并生成配套 FPGA bitstream，请去掉 `--generate-only`：

```powershell
python -m mlr build --workspace examples/pwm_led/src/manifest
```

完整流程会输出 `examples/pwm_led/src/manifest/dist/periphx_generated.sof`。示例 manifest 中的 `EDA_path` 必须指向有效的 `quartus_sh` 可执行文件。

## MCU 编译

1. 将 `src/mcu/main.c`、`Delay.c` 和 `Delay.h` 加入 STM32 Keil 工程。
2. 将生成的 `manifest/dist/sdk/periphx_sdk.c` 加入工程。
3. 将 `manifest/dist/sdk/` 加入编译器头文件搜索路径，使 `main.c` 可以包含 `periphx_sdk.h`。
4. 使用 Arm Compiler 5 编译并烧录 STM32F103C8T6。
5. 给 FPGA 烧录由同一份 manifest 生成的 bitstream。

## 期望现象

- STM32 会通过 PeriphX 周期性更新两路 PWM 服务。
- 上电后 LED 呈现平滑的呼吸效果。

如果 LED 只闪烁、常亮或不亮，请检查 SPI 模式、手动 CS 时序、连线、时钟频率，以及 MCU SDK 和 FPGA bitstream 是否由同一份 manifest 生成。
