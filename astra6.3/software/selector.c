// ESP-IDF 5.x/6.x bench stimulus for the S3. Requires esp_driver_rmt.
// Call once in receive-only mode. Scope all three outputs before enabling the PHY.
// Gives repetitive 000 001 011 010 110 111 101 100 in GPIO40/38/39 order. Capture start is NOT synchronized here.
#include "driver/rmt_tx.h"
#include "esp_err.h"
static rmt_channel_handle_t channel[3];
static rmt_encoder_handle_t encoder[3];
static rmt_sync_manager_handle_t sync_group;
#define PAIR(a,b) { .level0=(a), .duration0=40, .level1=(b), .duration1=40 }
static const rmt_symbol_word_t table[3][4] = {
    {PAIR(0,0),PAIR(1,1),PAIR(1,1),PAIR(0,0)},  // GPIO38
    {PAIR(0,1),PAIR(1,0),PAIR(0,1),PAIR(1,0)},  // GPIO39
    {PAIR(0,0),PAIR(0,0),PAIR(1,1),PAIR(1,1)}   // GPIO40
};
void start_selector(void){
 for(int i=0;i<3;i++){
  rmt_tx_channel_config_t t={.gpio_num=38+i,.clk_src=RMT_CLK_SRC_DEFAULT,
      .resolution_hz=10000000,.mem_block_symbols=48,.trans_queue_depth=1};
  rmt_copy_encoder_config_t enc={0};
  ESP_ERROR_CHECK(rmt_new_tx_channel(&t,&channel[i]));
  ESP_ERROR_CHECK(rmt_new_copy_encoder(&enc,&encoder[i]));
  ESP_ERROR_CHECK(rmt_enable(channel[i]));
 }
 rmt_sync_manager_config_t s={.tx_channel_array=channel,.array_size=3};
 ESP_ERROR_CHECK(rmt_new_sync_manager(&s,&sync_group));
 rmt_transmit_config_t tx={.loop_count=-1};
 for(int i=0;i<3;i++) ESP_ERROR_CHECK(rmt_transmit(channel[i],encoder[i],table[i],sizeof(table[i]),&tx));
}
