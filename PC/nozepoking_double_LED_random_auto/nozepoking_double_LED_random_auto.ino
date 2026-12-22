#include <Wire.h>

// -------------------- ピン定義 --------------------
const int sensor1 = A1;
const int sensor2 = A2;
const int led     = 2;

// -------------------- しきい値 --------------------
const int S2_TH = 800;   // sensor2 のノーズポーク判定しきい値

// -------------------- 時間設定 --------------------
const unsigned long POKE_TIME_MS    = 1000; // ノーズポーク成立時間（例: 1000ms = 1秒）
const unsigned long LED_DURATION_MS = 1500; // LED点灯時間

// -------------------- センサ値 --------------------
int val1 = 0;
int val2 = 0;

// -------------------- 通信関連 --------------------
byte i2c_command = 0;          // I2Cで返す値
volatile byte last_from_C = 0; // C側から受信した値

// 受信したコマンド（0=OFF, 1=ON）と確率(0-100)
int command = 0;
int int_rnd = 0;

// -------------------- ノーズポーク状態管理 --------------------
bool poking = false;                    // 現在ポーク中か
unsigned long poke_start_time = 0;      // ポーク開始時刻
bool poke_judged = false;               // このポークで判定済みか
bool pending_only = false;              // ONLY を出す保留フラグ（OFF方向で2秒成立したときだけtrue）

// -------------------- LED制御 --------------------
bool led_on = false;
unsigned long led_on_ms = 0;

// ---------- I2C: 読み出し要求 ----------
void requestEvent() {
  Wire.write(i2c_command);
}

// ---------- I2C: 受信 ----------
void receiveEvent(int howMany) {
  while (Wire.available()) {
    byte x = Wire.read();
    last_from_C = x;
    Serial.print(F("[C->A] status = "));
    Serial.println(x);
  }
}

// ---------- シリアル受信処理 ----------
/**
 * ASCII形式 "1 30\n" を受信して
 * command=1, int_rnd=30 のように解釈する
 */
bool readSerialCommand() {
  static String buf;

  while (Serial.available()) {
    char c = Serial.read();

    if (c == '\r') continue;

    if (c == '\n') {
      int cmd, rnd;
      if (sscanf(buf.c_str(), "%d %d", &cmd, &rnd) == 2) {
        command = constrain(cmd, 0, 1);
        int_rnd = constrain(rnd, 0, 100);

        Serial.print(F("cmd="));
        Serial.print(command);
        Serial.print(F(", rnd="));
        Serial.println(int_rnd);

        buf = "";
        return true;
      } else {
        buf = "";
        return false;
      }
    } else {
      buf += c;
    }
  }

  return false;
}

// ---------- セットアップ ----------
void setup() {
  Serial.begin(57600);
  Serial.println(F("Arduino start"));

  pinMode(sensor1, INPUT);
  pinMode(sensor2, INPUT);
  pinMode(led, OUTPUT);
  digitalWrite(led, LOW);

  Wire.begin(1);
  Wire.onRequest(requestEvent);
  Wire.onReceive(receiveEvent);

  //randomSeed(10);
  randomSeed(analogRead(0));

  Serial.setTimeout(1);
  Serial.println(F("Setup done"));
}

// ---------- ループ ----------
void loop() {
  // ---- コマンド受信 ----
  readSerialCommand();

  // ---- センサ読み取り ----
  val1 = analogRead(sensor1); // 未使用でも残しておく
  val2 = analogRead(sensor2);

  // ---- ノーズポーク状態更新 ----
  if (val2 > S2_TH) {
    // 立ち上がり
    if (!poking) {
      poking = true;
      poke_start_time = millis();
      poke_judged = false;
      pending_only = false;   // ← 開始時点では false
      i2c_command = 0;

      Serial.println(F("nosepoke_start"));
    }

    // 一定時間以上ポーク継続で、まだ未判定なら判定する
    if (!poke_judged &&
        (millis() - poke_start_time >= POKE_TIME_MS)) {

      poke_judged = true;

      if (command == 1) {
        int randomNumber = random(0, 100); // 0~99
        Serial.print(F("RandomNumber="));
        Serial.println(randomNumber);

        if (randomNumber < int_rnd) {
          // 水あり
          i2c_command = 1;
          pending_only = false;

          Serial.println(F("nozepoke_WATER"));
          Serial.println(i2c_command);

          // LED ON
          digitalWrite(led, HIGH);
          led_on = true;
          led_on_ms = millis();

        } else {
          // 水なし（確率外）
          i2c_command = 0;
          pending_only = false;   // ← 確率外では ONLY を出さない

          Serial.println(F("水が出ない (確率外)"));
        }
      } else {
        // command == 0 のときは方向違い
        i2c_command = 0;
        pending_only = true;    // ← OFF方向でPOKE_TIME_MSミリ秒成立したときだけ ONLY 候補

        Serial.println(F("水OFF中"));
      }
    }
  }
  else {
    // ポーク終了時処理
    if (poking) {
      // OFF方向でPOKE_TIME_MSミリ秒以上成立したポークだけ ONLY を出す
      if (pending_only) {
        Serial.println(F("nozepoke_ONLY"));
      }

      poking = false;
      poke_judged = false;
      pending_only = false;
      poke_start_time = 0;
      i2c_command = 0;

      Serial.println(F("nosepoke_end"));
    }
  }

  // ---- LED自動消灯（非ブロッキング）----
  if (led_on && (millis() - led_on_ms >= LED_DURATION_MS)) {
    digitalWrite(led, LOW);
    led_on = false;
  }

  delay(10);
}