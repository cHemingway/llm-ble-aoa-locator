// Orbit 03, ESP-IDF 5.4+, ESP32-S3. No radio, alternating scan or timers.
// Tap BOOT once per element. Status light goes quiet before measurements.
#include <stdio.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "driver/gpio.h"
#include "esp_err.h"
static const unsigned state[8] = {2,3,4,1,5,0,7,6}; // AE1...8, MSB first 40/38/39
static const int pins[] = {40,38,39,4};
static void wait_ms(int duration) { vTaskDelay(pdMS_TO_TICKS(duration)+1); }
static void select_branch(int index) {
    unsigned bits=state[index];
    for(int i=0;i<3;i++)
        ESP_ERROR_CHECK(gpio_set_level(pins[i],(bits>>(2-i))&1));
    printf("AE%d   GPIO40/38/39 = %u%u%u\n",index+1,bits>>2,(bits>>1)&1,bits&1);
    fflush(stdout);
    for(int j=0;j<=index;j++) {
        ESP_ERROR_CHECK(gpio_set_level(4,1));
        wait_ms(105);
        ESP_ERROR_CHECK(gpio_set_level(4,0));
        wait_ms(160);
    }
}
void app_main(void) {
    for (int i=0;i<4;i++){
        ESP_ERROR_CHECK(gpio_reset_pin(pins[i]));
        ESP_ERROR_CHECK(gpio_set_level(pins[i],0));
        ESP_ERROR_CHECK(gpio_set_direction(pins[i],GPIO_MODE_OUTPUT));
    }
    ESP_ERROR_CHECK(gpio_reset_pin(0));
    ESP_ERROR_CHECK(gpio_set_direction(0,GPIO_MODE_INPUT));
    ESP_ERROR_CHECK(gpio_pullup_en(0));
    int index=0;
    select_branch(index);
    for (;;) {
        wait_ms(20);
        if(gpio_get_level(0)) continue;
        wait_ms(35);
        if(gpio_get_level(0)) continue;
        do {
            while (!gpio_get_level(0)) wait_ms(10);
            wait_ms(40);
        } while (!gpio_get_level(0));
        index=(index+1)%8;
        select_branch(index);
    }
}
