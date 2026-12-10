// T-18.4 step 1: ESP32-C3 SuperMini alone. LED on GPIO8 is active-low.
void setup() { pinMode(8, OUTPUT); Serial.begin(115200); }
void loop() { digitalWrite(8, LOW); delay(500); digitalWrite(8, HIGH); delay(500); Serial.println("alive"); }
