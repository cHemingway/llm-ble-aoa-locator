"""Run the actual C selector under mock ESP-IDF delay and GPIO functions."""
from pathlib import Path
import tempfile,subprocess,csv
folder=Path(__file__).resolve().parent
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)
    for header in ('freertos/FreeRTOS.h','freertos/task.h','driver/gpio.h','esp_err.h'):
        f=root/header
        f.parent.mkdir(exist_ok=True,parents=True)
        f.touch()
    source=r"""
#include <stdlib.h>
#include <assert.h>
#define ESP_ERROR_CHECK(expr) assert((expr)==0)
#define GPIO_MODE_INPUT 1
#define GPIO_MODE_OUTPUT 2
#define pdMS_TO_TICKS(x) (x)
static int flashes, gpio[49], loop;
int gpio_reset_pin(int p){gpio[p]=0; return 0;}
int gpio_set_direction(int p,int mode){return 0;}
int gpio_pullup_en(int p){return 0;}
int gpio_set_level(int p,int v){gpio[p]=v;return 0;}
int gpio_get_level(int p){return (loop%4==3 || loop%4==0);}
void vTaskDelay(int t){
 if(t==106){assert(gpio[4]);flashes++;}
 if(t==161)assert(!gpio[4]);
 if(t==21){
   assert(flashes==1+(loop/4)%8);
   flashes=0;
   if(loop==32)exit(0);
 }
 if(t==21||t==36||t==11||t==41)loop++;
}
#include "main/static.c"
int main(void){app_main(); return 1;}
"""
    # Sequence of reads for one click is low, low, low, high, high.
    # The first read inside the release loop is held for a further 10 ms.
    (root/'host.c').write_text(source)
    subprocess.run(['cc','-std=c11','-Wall','-Werror','-I',str(root),'-I',str(folder),str(root/'host.c'),'-o',str(root/'host')],check=True)
    out=subprocess.check_output([str(root/'host')],text=True,timeout=2)
    print(out,end='')
    expected={}
    for r in csv.DictReader(open(folder.parents[1]/'hardware/timing.csv')):
        expected[int(r['AE'])]=''.join(r['GPIO'+n] for n in ('40','38','39'))
    assert out.splitlines()==[f'AE{i}   GPIO40/38/39 = {expected[i]}' for i in [1,2,3,4,5,6,7,8,1]]
    print('PASS host mock, including LED counts, debounce and wrap')
