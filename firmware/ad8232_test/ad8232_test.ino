// T-18.4 step 4: AD8232 alone. Samples ECG at 250 Hz, prints one summary line per second.
// Wiring (docs/28 §3.2): 3.3V->3V3, GND->GND, OUTPUT->GPIO0, LO+->GPIO6, LO-->GPIO7. SDN left open.
// Pads: RA (red) right chest/arm, LA (yellow) left chest/arm, RL (green) right lower ribs/leg.
const int ECG_PIN = 0, LO_PLUS = 6, LO_MINUS = 7;
const int FS = 250;                 // Hz
int lastMin = 0, lastMax = 4095;    // previous second's range, used for the beat threshold
unsigned long lastBeatMs = 0;
int beats = 0;
bool above = false;

void setup() {
  Serial.begin(115200);
  delay(1500);
  pinMode(LO_PLUS, INPUT_PULLDOWN);   // pulldown: reads 0 if the wire is loose or board unpowered
  pinMode(LO_MINUS, INPUT_PULLDOWN);
  analogReadResolution(12);
  // OUTPUT wire check: a driven pin ignores the weak internal pulls; a loose wire follows them
  pinMode(ECG_PIN, INPUT_PULLUP);   delay(5); int up = analogRead(ECG_PIN);
  pinMode(ECG_PIN, INPUT_PULLDOWN); delay(5); int dn = analogRead(ECG_PIN);
  pinMode(ECG_PIN, INPUT);
  Serial.printf("OUTPUT wire check: pullup=%d pulldown=%d -> %s\n", up, dn,
                (up > 3900 && dn < 200) ? "LOOSE (GPIO0 not connected)" : "connected");
  Serial.println("AD8232 test - stick the 3 pads on, sit still, don't touch metal");
}

void loop() {
  int mn = 4095, mx = 0, offCount = 0;
  long sum = 0;
  beats = 0;
  int thr = lastMin + (lastMax - lastMin) * 6 / 10;
  for (int i = 0; i < FS; i++) {
    unsigned long t0 = micros();
    bool off = digitalRead(LO_PLUS) || digitalRead(LO_MINUS);
    int v = analogRead(ECG_PIN);
    if (off) offCount++;
    if (v < mn) mn = v;
    if (v > mx) mx = v;
    sum += v;
    // simple R-peak count: rising past 60% of last second's range, 250 ms refractory
    if (!above && v > thr && millis() - lastBeatMs > 250) { above = true; beats++; lastBeatMs = millis(); }
    if (above && v < thr) above = false;
    while (micros() - t0 < 1000000UL / FS) {}
  }
  lastMin = mn; lastMax = mx;
  Serial.printf("LO+=%d LO-=%d %s  ADC min=%d max=%d mean=%ld swing=%d  beats/s=%d (~%d bpm)\n",
                digitalRead(LO_PLUS), digitalRead(LO_MINUS),
                offCount > FS / 2 ? "LEADS OFF" : "leads on ",
                mn, mx, sum / FS, mx - mn, beats, beats * 60);
}
