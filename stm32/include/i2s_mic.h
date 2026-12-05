#ifndef I2S_MIC_H
#define I2S_MIC_H

void i2s_mic_init(void);
void i2s_mic_task(void *arg);
float i2s_mic_get_dbfs(void);

#endif
