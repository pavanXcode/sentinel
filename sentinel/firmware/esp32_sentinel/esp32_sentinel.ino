/*
 * SENTINEL ESP32 — TFT display + JPEG stream from Raspberry Pi
 *
 * TFT wiring (your project):
 *   CS=GPIO15, DC=GPIO2, RST=GPIO4, MOSI=23, SCK=18, MISO=19
 *
 * FIX vs old code:
 *   - WiFi credentials in secrets.h (not in repo)
 *   - setRotation(1) valid 0-3 only (was -4)
 *   - /status JSON overlay for threat text from Pi
 *   - WiFi reconnect
 *   - Safer JPEG buffer handling
 *
 * TFT_eSPI User_Setup.h: set TFT_RST to GPIO4 (OK) or move to GPIO16
 *   if boot issues — GPIO2 (D4) as DC is fine; avoid RST on GPIO2.
 */

#include <WiFi.h>
#include <WebServer.h>
#include <TFT_eSPI.h>
#include <TJpg_Decoder.h>
#include <ArduinoJson.h>
#include <esp_heap_caps.h>

#include "secrets.h"

static const size_t JPEG_BUF_SIZE = 49152;
static const uint16_t STATUS_BAR_H = 28;
static const uint16_t VIDEO_Y_MAX = 292;  // keep video above status bar (320 - 28)

TFT_eSPI tft = TFT_eSPI();
WebServer server(80);

uint8_t* jpegBuf = nullptr;
size_t jpegLen = 0;
volatile bool newFrame = false;

String threatLabel = "CLEAR";
String threatDetail = "SENTINEL Ready";
uint32_t lastStatusMs = 0;

bool tft_output(int16_t x, int16_t y, uint16_t w, uint16_t h, uint16_t* bitmap) {
  if (y >= VIDEO_Y_MAX) return 0;
  if (y + h > VIDEO_Y_MAX) h = VIDEO_Y_MAX - y;
  tft.pushImage(x, y, w, h, bitmap);
  return 1;
}

void drawStatusBar() {
  tft.fillRect(0, tft.height() - STATUS_BAR_H, tft.width(), STATUS_BAR_H, TFT_BLACK);
  tft.setTextSize(1);
  uint16_t color = TFT_GREEN;
  if (threatLabel == "HIGH" || threatLabel == "CRITICAL") color = TFT_RED;
  else if (threatLabel == "MEDIUM") color = TFT_ORANGE;
  else if (threatLabel == "EMERGENCY") color = TFT_MAGENTA;
  tft.setTextColor(color, TFT_BLACK);
  tft.drawString(threatLabel, 4, tft.height() - STATUS_BAR_H + 4, 2);
  tft.setTextColor(TFT_DARKGREY, TFT_BLACK);
  String line2 = threatDetail;
  if (line2.length() > 28) line2 = line2.substring(0, 28);
  tft.drawString(line2, 4, tft.height() - STATUS_BAR_H + 16, 1);
  if (threatDetail.startsWith("REC")) {
    tft.fillCircle(tft.width() - 12, tft.height() - STATUS_BAR_H + 10, 5, TFT_RED);
    tft.setTextColor(TFT_RED, TFT_BLACK);
    tft.drawString("REC", tft.width() - 36, tft.height() - STATUS_BAR_H + 4, 1);
  } else if (threatLabel != "CLEAR") {
    tft.setTextColor(TFT_YELLOW, TFT_BLACK);
    tft.drawString("LIVE", tft.width() - 38, tft.height() - STATUS_BAR_H + 4, 1);
  }
}

void connectWiFi() {
  tft.fillScreen(TFT_BLACK);
  tft.setTextColor(TFT_CYAN, TFT_BLACK);
  tft.drawString("SENTINEL", 50, 100, 4);
  tft.setTextColor(TFT_DARKGREY, TFT_BLACK);
  tft.drawString("WiFi...", 70, 150, 2);

  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  uint8_t tries = 0;
  while (WiFi.status() != WL_CONNECTED && tries < 60) {
    delay(500);
    Serial.print(".");
    tries++;
  }
  Serial.println();
  if (WiFi.status() != WL_CONNECTED) {
    tft.setTextColor(TFT_RED, TFT_BLACK);
    tft.drawString("WiFi FAIL", 50, 180, 2);
    return;
  }
  Serial.print("IP: ");
  Serial.println(WiFi.localIP());
  tft.fillScreen(TFT_BLACK);
  tft.setTextColor(TFT_GREEN, TFT_BLACK);
  tft.drawString("Ready", 70, 100, 4);
  tft.setTextColor(TFT_DARKGREY, TFT_BLACK);
  tft.drawString(WiFi.localIP().toString(), 10, 150, 2);
  delay(800);
}

void setup() {
  Serial.begin(115200);

  jpegBuf = (uint8_t*)heap_caps_malloc(JPEG_BUF_SIZE, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
  if (!jpegBuf) {
    jpegBuf = (uint8_t*)heap_caps_malloc(JPEG_BUF_SIZE, MALLOC_CAP_8BIT);
  }
  if (!jpegBuf) {
    Serial.println("FATAL: no JPEG buffer");
    while (true) delay(1000);
  }

  tft.init();
  // Valid rotations: 0, 1, 2, 3 only. Tune for your 240x320 panel.
  tft.setRotation(1);
  tft.invertDisplay(true);
  tft.fillScreen(TFT_BLACK);

  TJpgDec.setJpgScale(1);
  TJpgDec.setCallback(tft_output);
  TJpgDec.setSwapBytes(true);

  connectWiFi();

  server.on("/frame", HTTP_POST, []() {
    server.send(200, "text/plain", "OK");
  }, []() {
    HTTPUpload& upload = server.upload();
    if (upload.status == UPLOAD_FILE_START) {
      jpegLen = 0;
    } else if (upload.status == UPLOAD_FILE_WRITE) {
      if (jpegLen + upload.currentSize <= JPEG_BUF_SIZE) {
        memcpy(jpegBuf + jpegLen, upload.buf, upload.currentSize);
        jpegLen += upload.currentSize;
      }
    } else if (upload.status == UPLOAD_FILE_END) {
      newFrame = true;
    }
  });

  server.on("/status", HTTP_POST, []() {
    if (!server.hasArg("plain")) {
      server.send(400, "text/plain", "need JSON body");
      return;
    }
    StaticJsonDocument<256> doc;
    DeserializationError err = deserializeJson(doc, server.arg("plain"));
    if (err) {
      server.send(400, "text/plain", "bad json");
      return;
    }
    if (doc["threat"]) threatLabel = doc["threat"].as<String>();
    if (doc["detail"]) threatDetail = doc["detail"].as<String>();
    lastStatusMs = millis();
    drawStatusBar();
    server.send(200, "text/plain", "OK");
  });

  server.on("/ping", HTTP_GET, []() {
    server.send(200, "text/plain", "OK");
  });

  server.begin();
  drawStatusBar();
}

void loop() {
  if (WiFi.status() != WL_CONNECTED) {
    connectWiFi();
  }

  server.handleClient();

  if (!newFrame) return;
  newFrame = false;
  if (jpegLen < 100) return;

  tft.fillRect(0, 0, tft.width(), VIDEO_Y_MAX, TFT_BLACK);
  TJpgDec.drawJpg(0, 0, jpegBuf, jpegLen);
  drawStatusBar();
}
