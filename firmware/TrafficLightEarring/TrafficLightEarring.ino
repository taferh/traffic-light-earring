/*
  TRAFFIC-LIGHT EARRING  (ESP32-C3FH4 + 3 x SK6805-EC20, see board/earring.py)

  Behaviour, and Bluetooth control from the phone page
  ----------------------------------------------------
  - Starts as a US traffic light: green 6 s, yellow 2 s, red 6 s.
  - Magnet tap (< 1.5 s, counted when the magnet is gone): next mode
      traffic -> flashing yellow -> flashing red -> chase -> rainbow -> party -> colour -> ...
  - Two taps within 0.7 s: Bluetooth on for 5 minutes (the earring blinks blue once).
  - Magnet held > 1.5 s (charging-case pocket): lights off. Lifted out: back on, same mode,
    Bluetooth on for 5 minutes.
  - In the case with the lid closed (5 V on the brass pins) the top lamp glows dim:
      red = charging, green = full. The chip sleeps and checks once a minute.
  - Battery below 3.5 V: three red blinks, then off until it is in the case.

  Phone page (Web Bluetooth, Chrome on Android): service EARRING_SVC below, name "Earring-XXXX".
    MODE    u8   read/write/notify   0..6 (list above)
    BRIGHT  u8   read/write          8..255 (signal colours; disco/rainbow run a bit lower)
    BATTERY u16  read/notify         battery mV, little endian
    COMMAND u8   write               1 restart the cycle (the page sends it to both earrings:
                                       that keeps the pair in step), 2 identify (3 white blinks),
                                     3 update mode (Wi-Fi OTA, 5 min), 4 lights off, 5 Bluetooth off
    COLOR   3 B  read/write          R, G, B for the colour mode
    STATUS  u8   read/notify         bit0 5 V present, bit1 charging, bit2 Wi-Fi update mode

  Power: Bluetooth runs only in a window (5 min after being lifted out of the case or a double
  tap, and while the phone is connected). With Bluetooth off the chip light-sleeps between the
  32 Hz animation steps; the SK6805 LEDs hold their colour by themselves.

  Build (Arduino IDE 2.x or arduino-cli)
  --------------------------------------
  - Boards Manager: "esp32" by Espressif, version 3.0.x or newer
  - Library Manager: "NimBLE-Arduino" by h2zero, version 2.x
  - Board: "ESP32C3 Dev Module"
      USB CDC On Boot: Enabled        (USB on the back pads D+/D-)
      CPU Frequency: 80 MHz
      Partition Scheme: Minimal SPIFFS (1.9MB APP with OTA)
  - arduino-cli compile -b esp32:esp32:esp32c3:CDCOnBoot=cdc,CPUFreq=80,PartitionScheme=min_spiffs
  - Copy secrets_example.h to secrets.h and put your Wi-Fi name, password and an OTA password in it.

  First flash / recovery: back cover off, pogo clip or wires on the back pads (D-, D+, GND), 5 V on
  the brass + pin (or the earring in the case with the lid magnet on the reed). Hold BOOT to GND
  while you tap EN to GND, release BOOT, then upload over USB.
  Later updates: "Update firmware" on the phone page, then upload over the network
  ("earring-xxxx" appears as a network port in the IDE).
*/

#include <Arduino.h>
#include <NimBLEDevice.h>
#include <WiFi.h>
#include <ArduinoOTA.h>
#include <esp_sleep.h>
#include <driver/gpio.h>
#include "secrets.h"     // WIFI_SSID, WIFI_PASS, OTA_PASS (copy secrets_example.h)

// ------------------------------------------------------------------ pins (board/earring.py)
#define PIN_VIN_SENSE  3   // 5 V in, through 1M/1M  (analog: 2.5 V is too close to the logic threshold)
#define PIN_VBAT       4   // battery, through 1M/1M + 100 nF
#define PIN_HALL       5   // DRV5032FA, push-pull, LOW = magnet near
#define PIN_LED_DATA   6   // -> 22R -> top LED DIN (red lamp first in the chain)
#define PIN_CHRG      10   // TP4054 CHRG, open drain, LOW = charging (internal pull-up)
#define PIN_LED_PWR   20   // AO3400A gate, HIGH = LEDs powered (4.7k pull-down)

// ------------------------------------------------------------------ settings
#define TICK_HZ        32
#define T(s)           ((uint32_t)((s) * TICK_HZ + 0.5))
#define T_GREEN        T(6)
#define T_YELLOW       T(2)
#define T_RED          T(6)
#define T_FLASH        T(60.0 / 45)      // 45 flashes per minute
#define T_CHASE_STEP   T(0.4)
#define T_PARTY_BEAT   T(0.6)
#define T_MAG_DEBOUNCE 2
#define T_MAG_OFF      T(1.5)
#define T_MAG_RELEASE  4
#define T_DOUBLE_TAP   T(0.7)

static const uint16_t V_CUTOFF_MV   = 3500;   // SK6805 is rated from 3.5 V
static const uint16_t V_RESUME_MV   = 3800;
static const uint32_t BLE_WINDOW_MS = 5UL * 60UL * 1000UL;   // after lift-out / double tap / disconnect
static const uint32_t OTA_WINDOW_MS = 5UL * 60UL * 1000UL;
static const uint32_t CASE_CHECK_S  = 60;                    // in the case: wake and check once a minute
static const uint8_t  STATUS_LEVEL  = 10;                    // charge lamp in the case, 0..255
static const float    DIVIDER       = 2.0f;                  // 1M / 1M
static const bool     LIGHT_SLEEP   = true;                  // false: plain delay() between steps

static const char *EARRING_SVC = "6f5a1001-3c2b-4d8e-9a71-1b2c3d4e5f60";
static const char *UUID_MODE   = "6f5a1002-3c2b-4d8e-9a71-1b2c3d4e5f60";
static const char *UUID_BRIGHT = "6f5a1003-3c2b-4d8e-9a71-1b2c3d4e5f60";
static const char *UUID_BAT    = "6f5a1004-3c2b-4d8e-9a71-1b2c3d4e5f60";
static const char *UUID_CMD    = "6f5a1005-3c2b-4d8e-9a71-1b2c3d4e5f60";
static const char *UUID_COLOR  = "6f5a1006-3c2b-4d8e-9a71-1b2c3d4e5f60";
static const char *UUID_STATUS = "6f5a1007-3c2b-4d8e-9a71-1b2c3d4e5f60";

enum Mode  { M_TRAFFIC, M_FLASH_YELLOW, M_FLASH_RED, M_CHASE, M_RAINBOW, M_PARTY, M_COLOR, M_COUNT };
enum State { S_ON, S_OFF, S_LOWBAT };

// kept through deep sleep
RTC_DATA_ATTR static uint8_t  rtcValid = 0;
RTC_DATA_ATTR static uint8_t  mode = M_TRAFFIC;
RTC_DATA_ATTR static uint8_t  bright = 90;
RTC_DATA_ATTR static uint8_t  colR = 255, colG = 60, colB = 140;
RTC_DATA_ATTR static uint8_t  state = S_ON;
RTC_DATA_ATTR static uint8_t  offByPhone = 0;    // COMMAND 4: off until a magnet tap

struct RGB { uint8_t r, g, b; };
static RGB px[3];                 // lamp 0 = green (bottom), 1 = yellow, 2 = red (top)
static bool ledsOn = false, rmtReady = false;
static uint32_t t = 0;            // ticks into the current mode
static uint32_t magT = 0, freeT = 0, lastTapT = 0, tickCount = 0;
static uint8_t  pendingTap = 0;
static uint16_t batMv = 0;
static bool vinPresent = false, charging = false, otaMode = false;
static uint32_t otaStart = 0;

// ------------------------------------------------------------------ LEDs (SK6805, GRB, 800 kHz)
// Own RMT driver so the data pin can be released (high impedance) whenever the LED power is cut:
// with the low-side switch open, a driven data pin would power the LEDs through their inputs.
static rmt_data_t bits[3 * 24];

static void ledsPower(bool on) {
  if (on == ledsOn) return;
  if (on) {
    gpio_hold_dis((gpio_num_t)PIN_LED_DATA);
    digitalWrite(PIN_LED_PWR, HIGH);
    delayMicroseconds(200);
    if (!rmtReady) rmtReady = rmtInit(PIN_LED_DATA, RMT_TX_MODE, RMT_MEM_NUM_BLOCKS_1, 10000000);  // 100 ns ticks
    delay(1);
  } else {
    if (rmtReady) { rmtDeinit(PIN_LED_DATA); rmtReady = false; }
    pinMode(PIN_LED_DATA, INPUT);                   // release the data line first
    delayMicroseconds(100);
    digitalWrite(PIN_LED_PWR, LOW);
  }
  ledsOn = on;
}

static void ledsShow() {
  ledsPower(true);
  if (!rmtReady) return;
  // chain order: red lamp (top) first, then yellow, then green
  const RGB *order[3] = {&px[2], &px[1], &px[0]};
  int k = 0;
  for (int i = 0; i < 3; i++) {
    uint8_t c[3] = {order[i]->g, order[i]->r, order[i]->b};
    for (int j = 0; j < 3; j++)
      for (int bit = 7; bit >= 0; bit--) {
        bool one = c[j] & (1 << bit);
        bits[k].level0 = 1; bits[k].duration0 = one ? 6 : 3;     // T1H 600 ns / T0H 300 ns
        bits[k].level1 = 0; bits[k].duration1 = one ? 6 : 9;
        k++;
      }
  }
  rmtWrite(PIN_LED_DATA, bits, k, RMT_WAIT_FOR_EVER);
  delayMicroseconds(90);                                          // reset / latch (>80 us low)
}

static void clearPx() { for (auto &p : px) p = {0, 0, 0}; }
static RGB scale(uint8_t r, uint8_t g, uint8_t b, uint8_t v) {
  return {(uint8_t)((r * v) >> 8), (uint8_t)((g * v) >> 8), (uint8_t)((b * v) >> 8)};
}
static RGB hue(uint16_t h /* 0..1535 */, uint8_t v) {
  uint8_t x = h & 0xFF;
  switch (h >> 8) {
    case 0:  return scale(255, x, 0, v);
    case 1:  return scale(255 - x, 255, 0, v);
    case 2:  return scale(0, 255, x, v);
    case 3:  return scale(0, 255 - x, 255, v);
    case 4:  return scale(x, 0, 255, v);
    default: return scale(255, 0, 255 - x, v);
  }
}
static uint8_t rnd8(uint16_t x) { x ^= x << 7; x ^= x >> 9; x ^= x << 8; return (uint8_t)(x ^ (x >> 8)); }

static void render() {
  const uint8_t bs = bright, bd = (uint8_t)(bright * 0.78f), br = (uint8_t)(bright * 0.55f);
  const RGB RED = scale(255, 0, 0, bs), YELLOW = scale(255, 130, 0, bs), GREEN = scale(0, 255, 110, bs);
  clearPx();
  switch (mode) {
    case M_TRAFFIC: {
      uint32_t p = t % (T_GREEN + T_YELLOW + T_RED);
      if (p < T_GREEN) px[0] = GREEN; else if (p < T_GREEN + T_YELLOW) px[1] = YELLOW; else px[2] = RED;
      break;
    }
    case M_FLASH_YELLOW: if (t % T_FLASH < T_FLASH / 2) px[1] = YELLOW; break;
    case M_FLASH_RED:    if (t % T_FLASH < T_FLASH / 2) px[2] = RED;    break;
    case M_CHASE:   px[(t / T_CHASE_STEP) % 3] = hue((t % 128) * 12, bd); break;
    case M_RAINBOW: for (int i = 0; i < 3; i++) px[i] = hue(((t % 256) * 6 + i * 512) % 1536, br); break;
    case M_PARTY: {
      uint32_t beat = t / T_PARTY_BEAT;
      for (int i = 0; i < 3; i++) { uint8_t h = rnd8(beat * 3 + i + 1); if (h & 1) px[i] = hue(h * 6, bd); }
      break;
    }
    case M_COLOR: for (auto &p : px) p = scale(colR, colG, colB, br); break;
  }
}

static void blinkAll(RGB c, int n, int onMs, int offMs, int lamp = -1) {
  for (int i = 0; i < n; i++) {
    clearPx(); if (lamp < 0) { for (auto &p : px) p = c; } else px[lamp] = c;
    ledsShow(); delay(onMs);
    clearPx(); ledsShow(); delay(offMs);
  }
}

// ------------------------------------------------------------------ sensors
static bool magnet() { return digitalRead(PIN_HALL) == LOW; }
static uint16_t readMv(int pin) {
  uint32_t s = 0;
  for (int i = 0; i < 8; i++) s += analogReadMilliVolts(pin);
  return (uint16_t)(s / 8 * DIVIDER);
}
static void readPower() {
  batMv = readMv(PIN_VBAT);
  vinPresent = readMv(PIN_VIN_SENSE) > 3500;      // 5 V from the case
  charging = vinPresent && digitalRead(PIN_CHRG) == LOW;
}

// ------------------------------------------------------------------ Bluetooth
static NimBLEServer *srv = nullptr;
static NimBLECharacteristic *chMode, *chBright, *chBat, *chCmd, *chColor, *chStatus;
static bool bleOn = false, bleConnected = false;
static uint32_t bleUntil = 0;
static volatile int pendingCmd = 0;
static char devName[16];

static uint8_t statusByte() { return (vinPresent ? 1 : 0) | (charging ? 2 : 0) | (otaMode ? 4 : 0); }

class ServerCB : public NimBLEServerCallbacks {
  void onConnect(NimBLEServer *s, NimBLEConnInfo &info) override {
    bleConnected = true;
    s->updateConnParams(info.getConnHandle(), 24, 48, 0, 400);   // 30-60 ms interval, 4 s timeout
  }
  void onDisconnect(NimBLEServer *s, NimBLEConnInfo &info, int reason) override {
    bleConnected = false;
    bleUntil = millis() + BLE_WINDOW_MS;   // keep advertising for a while (advertising restarts itself)
  }
};
class CharCB : public NimBLECharacteristicCallbacks {
  void onWrite(NimBLECharacteristic *c, NimBLEConnInfo &info) override {
    NimBLEAttValue v = c->getValue();
    if (!v.length()) return;
    const uint8_t *d = v.data();
    if (c == chMode && d[0] < M_COUNT) { mode = d[0]; t = 0; }
    else if (c == chBright) bright = d[0] < 8 ? 8 : d[0];
    else if (c == chColor && v.length() >= 3) { colR = d[0]; colG = d[1]; colB = d[2]; }
    else if (c == chCmd) pendingCmd = d[0];
  }
};

static void bleStart() {
  if (bleOn) { bleUntil = millis() + BLE_WINDOW_MS; return; }
  NimBLEDevice::init(devName);
  NimBLEDevice::setPower(3);                       // dBm: plenty for a phone in the same room
  srv = NimBLEDevice::createServer();
  static ServerCB scb;
  srv->setCallbacks(&scb, false);
  NimBLEService *svc = srv->createService(EARRING_SVC);
  auto RW = NIMBLE_PROPERTY::READ | NIMBLE_PROPERTY::WRITE;
  chMode   = svc->createCharacteristic(UUID_MODE, RW | NIMBLE_PROPERTY::NOTIFY);
  chBright = svc->createCharacteristic(UUID_BRIGHT, RW);
  chBat    = svc->createCharacteristic(UUID_BAT, NIMBLE_PROPERTY::READ | NIMBLE_PROPERTY::NOTIFY);
  chCmd    = svc->createCharacteristic(UUID_CMD, NIMBLE_PROPERTY::WRITE);
  chColor  = svc->createCharacteristic(UUID_COLOR, RW);
  chStatus = svc->createCharacteristic(UUID_STATUS, NIMBLE_PROPERTY::READ | NIMBLE_PROPERTY::NOTIFY);
  static CharCB cb;
  for (auto c : {chMode, chBright, chCmd, chColor}) c->setCallbacks(&cb);
  chMode->setValue(mode); chBright->setValue(bright);
  chBat->setValue(batMv);
  uint8_t rgb[3] = {colR, colG, colB}; chColor->setValue(rgb, 3);
  chStatus->setValue(statusByte());
  svc->start();
  NimBLEAdvertising *adv = NimBLEDevice::getAdvertising();
  NimBLEAdvertisementData ad, sr;
  ad.setFlags(BLE_HS_ADV_F_DISC_GEN | BLE_HS_ADV_F_BREDR_UNSUP);
  ad.addServiceUUID(EARRING_SVC);                  // 128-bit UUID: the name goes in the scan response
  sr.setName(devName);
  adv->setAdvertisementData(ad);
  adv->setScanResponseData(sr);
  adv->setMinInterval(800); adv->setMaxInterval(1000);   // 0.5-0.6 s: easy on the battery
  adv->start();
  bleOn = true;
  bleUntil = millis() + BLE_WINDOW_MS;
  Serial.printf("Bluetooth on as %s\n", devName);
}

static void bleStop() {
  if (!bleOn) return;
  NimBLEDevice::deinit(true);
  bleOn = bleConnected = false;
  Serial.println("Bluetooth off");
}

static void bleNotify() {
  if (!bleOn || !bleConnected) return;
  static uint8_t lastMode = 255, lastStatus = 255;
  static uint32_t lastBat = 0;
  if (mode != lastMode) { lastMode = mode; chMode->setValue(mode); chMode->notify(); }
  uint8_t st = statusByte();
  if (st != lastStatus) { lastStatus = st; chStatus->setValue(st); chStatus->notify(); }
  if (millis() - lastBat > 30000) { lastBat = millis(); chBat->setValue(batMv); chBat->notify(); }
}

// ------------------------------------------------------------------ Wi-Fi update mode
static void otaBegin() {
  bleStop();
  otaMode = true;
  otaStart = millis();
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  char host[20];
  snprintf(host, sizeof host, "earring-%s", devName + 8);
  for (char *p = host; *p; p++) *p = tolower(*p);
  ArduinoOTA.setHostname(host);
  ArduinoOTA.setPassword(OTA_PASS);
  ArduinoOTA.onStart([] { clearPx(); px[1] = {0, 0, 60}; ledsShow(); });
  ArduinoOTA.onEnd([] { clearPx(); px[0] = {0, 60, 0}; ledsShow(); });
  ArduinoOTA.begin();
  Serial.printf("update mode: %s, OTA host %s\n", WIFI_SSID, host);
}
static void otaLoop() {
  ArduinoOTA.handle();
  clearPx();
  uint8_t v = (millis() / 4) % 120;                 // blue breathing on the yellow lamp
  px[1] = {0, 0, (uint8_t)(v < 60 ? v : 120 - v)};
  if (WiFi.status() != WL_CONNECTED && (millis() / 500) % 2) px[2] = {20, 0, 0};
  ledsShow();
  if (millis() - otaStart > OTA_WINDOW_MS || magnet()) ESP.restart();   // timeout or a tap cancels
  delay(20);
}

// ------------------------------------------------------------------ sleep
static void holdOutputs(bool on) {
  gpio_num_t pins[2] = {(gpio_num_t)PIN_LED_PWR, (gpio_num_t)PIN_LED_DATA};
  for (auto p : pins) on ? gpio_hold_en(p) : gpio_hold_dis(p);
}

// Deep sleep. The lamp state is kept: LEDs either off (power cut, data released) or showing px
// (power held on, data held low). Wake: timer and/or the hall sensor.
static void deepSleep(uint32_t seconds, bool wakeOnMagnetGone, bool wakeOnMagnet) {
  bleStop();
  Serial.flush();
  if (ledsOn) {                                    // status lamp stays lit: hold the data line low
    if (rmtReady) { rmtDeinit(PIN_LED_DATA); rmtReady = false; }
    pinMode(PIN_LED_DATA, OUTPUT);
    digitalWrite(PIN_LED_DATA, LOW);
  }
  holdOutputs(true);
  gpio_deep_sleep_hold_en();
  if (seconds) esp_sleep_enable_timer_wakeup((uint64_t)seconds * 1000000ULL);
  if (wakeOnMagnetGone) esp_deep_sleep_enable_gpio_wakeup(BIT(PIN_HALL), ESP_GPIO_WAKEUP_GPIO_HIGH);
  else if (wakeOnMagnet) esp_deep_sleep_enable_gpio_wakeup(BIT(PIN_HALL), ESP_GPIO_WAKEUP_GPIO_LOW);
  esp_deep_sleep_start();
}

static void lightSleepTick(uint32_t us) {
  if (!LIGHT_SLEEP || bleOn || otaMode) { delayMicroseconds(us); return; }
  holdOutputs(true);                               // LED power and data keep their levels
  esp_sleep_enable_timer_wakeup(us);
  esp_light_sleep_start();
  holdOutputs(false);
}

// In the case: show the charge state on the top lamp, then sleep for a minute.
static void caseCycle() {
  readPower();
  clearPx();
  if (vinPresent) px[2] = charging ? RGB{STATUS_LEVEL, 0, 0} : RGB{0, STATUS_LEVEL, (uint8_t)(STATUS_LEVEL / 2)};
  if (vinPresent) ledsShow(); else ledsPower(false);
  deepSleep(CASE_CHECK_S, true, false);           // wake: a minute later, or lifted out
}

// ------------------------------------------------------------------ main
static void liftedOut() {
  state = S_ON; t = 0;
  bleStart();
}

void setup() {
  holdOutputs(false);
  gpio_deep_sleep_hold_dis();
  pinMode(PIN_LED_PWR, OUTPUT);
  digitalWrite(PIN_LED_PWR, LOW);
  pinMode(PIN_LED_DATA, INPUT);
  pinMode(PIN_HALL, INPUT);
  pinMode(PIN_CHRG, INPUT_PULLUP);            // no external pull-up on CHRG
  analogSetPinAttenuation(PIN_VBAT, ADC_11db);
  analogSetPinAttenuation(PIN_VIN_SENSE, ADC_11db);
  ledsOn = false;
  Serial.begin(115200);

  uint64_t mac = ESP.getEfuseMac();
  snprintf(devName, sizeof devName, "Earring-%02X%02X", (unsigned)((mac >> 32) & 0xFF), (unsigned)((mac >> 40) & 0xFF));

  esp_sleep_wakeup_cause_t why = esp_sleep_get_wakeup_cause();
  bool fromSleep = why != ESP_SLEEP_WAKEUP_UNDEFINED && rtcValid;
  rtcValid = 1;
  readPower();

  if (!fromSleep) {                                 // power-up (new cell): self test
    state = S_ON;
    const RGB c[3] = {{0, 90, 40}, {90, 46, 0}, {90, 0, 0}};
    for (int i = 0; i < 3; i++) { clearPx(); px[i] = c[i]; ledsShow(); delay(350); }
    if (batMv < V_CUTOFF_MV && !vinPresent) state = S_LOWBAT;
  }

  bool tapped = false;
  if (magnet()) {                                   // in the case (or a magnet held on it)
    if (fromSleep && why == ESP_SLEEP_WAKEUP_TIMER) caseCycle();   // still in the case
    delay(T_MAG_OFF * 1000 / TICK_HZ);              // a short tap is not the case: wait and look again
    if (magnet()) caseCycle();                      // does not return
    tapped = true;                                  // it was a tap
  }
  if (offByPhone) {                                 // switched off from the phone: a tap wakes it
    if (tapped) offByPhone = 0;
    else { ledsPower(false); deepSleep(0, false, true); }
  }
  if (state == S_LOWBAT) {
    readPower();
    if (vinPresent || batMv >= V_RESUME_MV) state = S_ON;
    else {
      if (tapped) blinkAll({120, 0, 0}, 3, 400, 600, 2);   // still flat: show it
      ledsPower(false);
      deepSleep(600, false, true);                  // look again in 10 min, or on a magnet
    }
  }
  liftedOut();
}

void loop() {
  if (otaMode) { otaLoop(); return; }
  uint32_t t0 = micros();
  tickCount++;

  // ---- phone commands
  int cmd = pendingCmd; pendingCmd = 0;
  if (cmd == 1) t = 0;
  else if (cmd == 2) blinkAll({60, 60, 60}, 3, 150, 150);
  else if (cmd == 3) { otaBegin(); return; }
  else if (cmd == 4) { offByPhone = 1; ledsPower(false); deepSleep(0, false, true); }
  else if (cmd == 5) bleStop();

  // ---- magnet: tap, double tap, hold
  if (magnet()) {
    freeT = 0;
    if (magT < 0xFFFF) magT++;
    if (magT >= T_MAG_OFF) {                        // into the case / held: off
      ledsPower(false);
      state = S_OFF;
      pendingTap = 0;
      caseCycle();                                  // does not return
    }
  } else {
    if (freeT < 0xFFFF) freeT++;
    if (freeT == T_MAG_RELEASE && magT >= T_MAG_DEBOUNCE) {
      if (pendingTap && tickCount - lastTapT < T_DOUBLE_TAP) {   // second tap: Bluetooth window
        pendingTap = 0;
        bleStart();
        blinkAll({0, 0, 80}, 1, 200, 50, 1);
      } else { pendingTap = 1; lastTapT = tickCount; }
    }
    if (freeT >= T_MAG_RELEASE) magT = 0;
    if (pendingTap && tickCount - lastTapT >= T_DOUBLE_TAP) {   // single tap: next mode
      pendingTap = 0;
      mode = (mode + 1) % M_COUNT;
      t = 0;
    }
  }

  // ---- battery, every 10 s
  if (tickCount % T(10) == 0) {
    readPower();
    static uint8_t low = 0;
    low = (!vinPresent && batMv < V_CUTOFF_MV) ? low + 1 : 0;
    if (low >= 2) {
      ledsPower(false); delay(500);
      blinkAll({120, 0, 0}, 3, 400, 600, 2);
      ledsPower(false);
      state = S_LOWBAT;
      deepSleep(600, false, true);                  // look again in 10 min, or on a magnet
    }
  }

  // ---- Bluetooth window
  if (bleOn && !bleConnected && (int32_t)(millis() - bleUntil) > 0) bleStop();
  bleNotify();

  // ---- lights
  render();
  ledsShow();
  if (++t >= 64512UL * 4) t = 0;                    // all patterns restart together here

  uint32_t used = micros() - t0, period = 1000000UL / TICK_HZ;
  if (used < period) lightSleepTick(period - used);
}
