#include <Wire.h>

// ---- 変数定義 ----
int val1 = 0;
int val2 = 0;

const int sensor1 = A1;
const int sensor2 = A2;

int i = 0;                 // ノーズポーク連続カウント
byte i2c_command = 0;      // I2C で返す値
bool pending_only = false; // 追加：ONLYの保留フラグ

volatile byte last_from_C = 0;  // ★ これを追加

const int led = 2;         // LED ピン

// 受信したコマンド（0=OFF, 1=ON）と確率(0-100)
int command = 0;
int int_rnd = 0;
int nozepoke_count=30; //ノーズポークする時のiのカウント（長いほどノーズポークが必要）

const int TH = 800;   // sensor のしきい値（必要なら調整）
//bool s1_over = false;    // 直前ループでしきい値超えだったか

// --- LED非ブロッキング点灯用 ---
bool led_on = false;
unsigned long led_on_ms = 0;
const unsigned long LED_DURATION_MS = 1500;

// --- 水トリガの二度打ち防止（1ポーク1回） ---
bool water_latched = false;

// ---------- I2C ----------
void requestEvent() {
  Wire.write(i2c_command);
}

// ---------- 受信処理 ----------
/**
 * 1) ASCII 形式（例「1 30⏎」）なら command=1, int_rnd=30 と解釈
 * 2) それ以外は「バイナリ2バイト連続」とみなして読む
 *    （旧仕様と互換）
 *
 * @retval true  解析成功
 * @retval false 受信データ不足またはフォーマット不正
 */
bool readSerialCommand() {
  static String buf;
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\r') continue;
    if (c == '\n') {
      int cmd, rnd, npc;
      int n = sscanf(buf.c_str(), "%d %d %d", &cmd, &rnd, &npc);

      if (n >= 2) {
        command = constrain(cmd, 0, 1);
        int_rnd  = constrain(rnd, 0, 100);

        // 3つ目が来たときだけ nozepoke_count を更新（互換性維持）
        if (n == 3) {
          // 適当な範囲に制限（必要なら変えてOK）
          nozepoke_count = constrain(npc, 1, 10000);
        }

        buf = "";
        return true;
      }

      buf = "";
      return false;
    } else {
      buf += c;
    }
  }
  return false;
}

void receiveEvent(int howMany) {
  while (Wire.available()) {
    byte x = Wire.read();
    last_from_C = x;
    Serial.print(F("[C->A] status = "));
    Serial.println(x);   // ★ これがPCのPythonから見える
  }
}

// ---------- セットアップ ----------
void setup() {
  Serial.begin(57600);
  Serial.println(F("Arduino start"));

  pinMode(sensor1, INPUT);
  pinMode(sensor2, INPUT);
  pinMode(led, OUTPUT);

  Wire.begin(1);
  Wire.onRequest(requestEvent);
  Wire.onReceive(receiveEvent);   // ★ これを追加
  
  randomSeed(10);
  Serial.println(F("Setup done"));

  Serial.setTimeout(1);
}

// ---------- ループ ----------
void loop() {
  // ---- 受信処理 ----
  if (readSerialCommand()) {
    Serial.print(F("cmd=")); Serial.print(command);
    Serial.print(F(", rnd=")); Serial.print(int_rnd);
    Serial.print(F(", nozepoke_count=")); Serial.println(nozepoke_count);
  }

  // ---- センサ読み取り ----
  /*
  val1 = analogRead(sensor1);
  if (command == 1) {
    val2 = analogRead(sensor2);
  } else {
    val2 = 0;
  }
  */

  //val1 = analogRead(sensor1);
  val2 = analogRead(sensor2);
  
  //Serial.print("sensor1::");
  //Serial.println(val1);

  //Serial.print("sensor2::");
  //Serial.println(val2);

  // ---- ノーズポーク判定（sensor1 のみ使用）----
  // sensor1 の立ち上がり検出（超えた瞬間に1回だけ出す）
  /*
  if (val1 > S1_TH) {
    if (!s1_over) {
      Serial.println(F("nozepoke_ONLY"));
      s1_over = true;
    }
  } else {
    s1_over = false;
  }
   if (val1 > 800) {
    Serial.println(F("nozepoke_ONLY"));
  }
  */

    // ---- ノーズポーク判定（sensor2 のみ使用）----  ※このブロックは1回だけでOK
  if (val2 > TH) {
    if (i == 0) {
      // 立ち上がり：ONLY を「保留」する（まだ出さない）
      pending_only = true;
    }
    i++;
    // i2c_command = 0;   // ★ここは消す（コメントアウト）
  } 
  else {
    if (pending_only) {
      Serial.println(F("nozepoke_ONLY"));
      pending_only = false;
    }
    i = 0;
    i2c_command = 0;

    // ★追加：ポークが終わったら次の水トリガを許可
    water_latched = false;
  }

// ---- 動作トリガ ----
  if (!water_latched && i >= nozepoke_count && command == 1) {
    water_latched = true;  // このポーク中はもう判定しない

    int randomNumber = random(0, 100);
    Serial.print(F("RandomNumber=")); Serial.println(randomNumber);

    if (randomNumber <= int_rnd) {
      // 先にI2Cへ返す値をセット（C側がいつ読みに来ても1を返せる）
      i2c_command = 1;

      // ログ
      Serial.println(F("nozepoke_WATER"));
      Serial.println(i2c_command);

      // ONLYは出さない
      pending_only = false;

      // LEDを2秒点灯（非ブロッキング開始）
      digitalWrite(led, HIGH);
      led_on = true;
      led_on_ms = millis();

    } else {
      Serial.println(F("水が出ない (確率外)"));
      pending_only = false;
    }
  }
  // ---- LED自動消灯（非ブロッキング）----
  if (led_on && (millis() - led_on_ms >= LED_DURATION_MS)) {
    digitalWrite(led, LOW);
    led_on = false;
  }
  delay(10);
}