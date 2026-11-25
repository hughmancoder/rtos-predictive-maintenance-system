#ifndef VIB_FEATURES_H
#define VIB_FEATURES_H
#include <stdint.h>

#define VIB_FFT_LEN 1024U // window length (samples)
#define VIB_FS_HZ 1000.0f // sample rate (Hz)

typedef struct {
  float rms_g;   /* AC RMS (gravity removed) */
  float peak_g;  /* max |x| after removing the mean */
  float crest;   /* peak / RMS */
  float peak_hz; /* dominant frequency */
} vib_features_t;

void vib_features_init(void);
void vib_features_compute(const int16_t *raw, vib_features_t *out);
void vib_dsp_task(void *arg);
void vib_dsp_submit(const int16_t *buf); /* called by mpu6050_task */

#endif
