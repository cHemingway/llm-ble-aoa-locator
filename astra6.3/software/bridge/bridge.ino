// Arduino ESP32-C3, UART measurement line -> unicast UDP on the local LAN.
// Configure locally before use. The host should send records during network windows. Wi-Fi management remains active.
#include <WiFi.h>
#include <WiFiUdp.h>
static const char *ssid="", *password="";
IPAddress server(192,168,1,20);
WiFiUDP udp;
char line[256];
size_t used=0;
bool overflow=false;
void setup(){
  Serial1.begin(460800,SERIAL_8N1,4,5); // RX = 4, TX = 5
  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(true);
  if(*ssid) WiFi.begin(ssid,password);
}
void loop(){
  while(Serial1.available()){
    int c=Serial1.read();
    if(c=='\n'){
      if(!overflow && used>4 && !memcmp(line,"AOA,",4) && WiFi.status()==WL_CONNECTED){
        if(udp.beginPacket(server,45880)){
          udp.write((const uint8_t *)line,used);
          udp.endPacket();
        }
      }
      used=0;overflow=false;
    }else if(c!='\r'){
      if(used<sizeof(line))line[used++]=(char)c;
      else overflow=true;
    }
  }
  delay(1);
}
