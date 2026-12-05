/*
DSP processing for vibration analysis
*/
#include "vib_features.h"
#include "FreeRTOS.h"
#include "arm_math.h"
#include "task.h"
#include "uart_log.h"

#define LSB_PER_G 16384.0f /* MPU6050 default ±2 g range */

static arm_rfft_fast_instance_f32 fft;
static float buf[VIB_FFT_LEN]; /* static, NOT on the task stack (4 KB each) */
static float fft_out[VIB_FFT_LEN];
static float mag[VIB_FFT_LEN / 2];
static float window[VIB_FFT_LEN];

// TODO: add to main
void vib_features_init(void) {
  // initialise fft
  arm_rfft_fast_init_f32(&fft, VIB_FFT_LEN);
  // precompute Hann window
  const uint32_t N = VIB_FFT_LEN;
  for (uint32_t i = 0; i < N; i++) {
    window[i] =
        0.5f * (1.0f - arm_cos_f32((2.0f * PI * (float)i) / (float)(N - 1U)));
  }
}

void vib_features_compute(const int16_t *raw, vib_features_t *out) {
  if (raw == NULL || out == NULL) {
    return;
  }

  const uint32_t N = VIB_FFT_LEN;
  const float inv_lsb = 1.0f / LSB_PER_G;

  for (uint32_t i = 0; i < N; i++) {
    buf[i] = (float)raw[i] * inv_lsb;
  }

  // remove DC/gravity to offset
  float mean = 0.0f;
  arm_mean_f32(buf, N, &mean);
  // computes buf - mean for each sample
  arm_offset_f32(buf, -mean, buf, N);

  arm_rms_f32(buf, N, &out->rms_g);

  float min_val = 0.0f, max_val = 0.0f;
  uint32_t min_idx = 0, max_idx = 0;
  arm_min_f32(buf, N, &min_val, &min_idx);
  arm_max_f32(buf, N, &max_val, &max_idx);
  float abs_min = (min_val < 0.0f) ? -min_val : min_val;
  float abs_max = (max_val < 0.0f) ? -max_val : max_val;
  out->peak_g = (abs_max > abs_min) ? abs_max : abs_min;

  if (out->rms_g > 1e-9f) {
    out->crest_factor = out->peak_g / out->rms_g;
  } else {
    out->crest_factor = 0.0f;
  }

  // multiply by window before applying fft
  arm_mult_f32(buf, window, buf, N);

  // apply forward FFT (0 = Forward FFT)
  arm_rfft_fast_f32(&fft, buf, fft_out, 0);

  // Clear packed Nyquist real value so mag[0] isn't corrupted
  fft_out[1] = 0.0f;
  arm_cmplx_mag_f32(fft_out, mag, N / 2);
  mag[0] = 0.0f;

  // find dominant frequency bin (skip DC bin 0)
  float m = 0.0f;
  uint32_t idx = 0;
  // scans blockSize elements starting at mag[1] of block size N/2-1, writes the
  // highest value to m. The second half of the FFT output [N/2, N-1] is simply
  // the complex conjugate mirror image of the first half, so we take the first
  // half as the accelerometer input buf consists of real numbers.
  arm_max_f32(&mag[1], (N / 2) - 1, &m, &idx);
  // offset indexes as index 0 holds mag[1] to align k with actual frequency bin
  uint32_t k = idx + 1;
  // f_peak = k * delta_f where delta_f = Fs/N. This is the bin width in hz.
  out->peak_hz = ((float)k * (float)VIB_FS_HZ) / (float)VIB_FFT_LEN;
}
