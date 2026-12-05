# RTOS based predictive maintenance system

![C](https://img.shields.io/badge/C-00599C?style=for-the-badge&logo=c&logoColor=white)![FreeRTOS](https://img.shields.io/badge/FreeRTOS-2563EB?style=for-the-badge)
![STM32](https://img.shields.io/badge/STM32F401-03234B?style=for-the-badge&logo=stmicroelectronics&logoColor=white)

An STM32F401 running FreeRTOS monitors machine health (such as a desk fan) by sampling vibration from an MPU6050 accelerometer and audio from an INMP441 I2S microphone over DMA. Using CMSIS-DSP, it computes RMS and frequency features from the waveforms and compares them against healthy baseline thresholds to detect anomalies like imbalance, rattle, or wear.

The onboard PC13 LED indicates the current health state:
- Slow blink : STABLE (within healthy thresholds)
- Solid ON: FAULTY (vibration or sound exceeded threshold, held for 1 s after the last trigger to prevent flickering)

For example, across 100 normal and 100 abnormal clips from the MIMII fan audio dataset, healthy fans cluster tightly around -46.82 dBFS  while faulty fans shift to a mean of -44.77 dBFS, giving a baseline anomoly detection threshold around -46.30 dBFS which is hardcoded in i2c_mic.c.


## Pinout


### STM32F401CCU6 Black Pill

![Black Pill pinout](docs/blackpill-pinout.png)

| Pin | Function | Connection |
| --- | --- | --- |
| PC13 | GPIO out | On-board LED (active low) |
| PA2 / PA3 | USART2 TX / RX | USB-UART |
| PA9 / PA10 | USART1 TX / RX | ESP32 |
| PB6 / PB7 | I2C1 SCL / SDA | IMU + environmental sensors |
| PB0 | EXTI | IMU interrupt |
| PB10 / PB12 / PB15 | I2S2 CK / WS / SD | I2S microphone |

## STM32 FreeRTOS Tasks

| Task | Function | Priority | Stack Size in Words | Period | Role |
| --- | --- | --- | --- | --- | --- |
| `mpu` | `mpu6050_task` | `tskIDLE_PRIORITY + 2 (Highest)` | 512 | 1 kHz (`TIM2`) | Samples MPU6050 accelerometer over shared `I2C1` |
| `elog` | `uart_log_task` | `tskIDLE_PRIORITY + 1` | 256 | Event-driven | Flushes queued log messages over `USART2` |
| `led` | `led_task` | `tskIDLE_PRIORITY + 1` | 128 | 500 ms | Blinks `PC13` heartbeat LED and logs, tick count |
