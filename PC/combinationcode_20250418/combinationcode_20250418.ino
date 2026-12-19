#include <LiquidCrystal.h>
#include <Wire.h>


// LCD ←→ Arduinoのピンの割り当て
// rs      →   D7
// rw      →   GND
// enable  →   D8
// d4      →   D9
// d5      →   D10
// d6      →   D11
// d7      →   D12

// [構文]LiquidCrystal(rs, rw,  enable, d0, d1, d2, d3, d4, d5, d6, d7)
/////ピン配置//////////////////////////////////
////モニター部//////////////////////////////
LiquidCrystal lcd(7, 8, 9, 10, 11, 12);
int s=0;
int sw=0;
int sw1=0;
int c=0;
int count=0;
int spinvol=0;
const int countdownPin=2;
const int countupPin=3;
const int switchPin=4;
//////////////////////////////////////////

////モーター用 ////////////////////////////
const int step_pin = 24;     //pul_pin
const int dir_pin = 22;
const int relay_pin = 23;    //ena_pin
const int push_pin=25;
const int pull_pin=26;

const int run_pin=6;
const int stop_pin=5;

const int running_led_pin=28;
const int push_led_pin=31;
const int pull_led_pin=29;

int i=0; 
int j=0;
int k=0;
int direction=0;
////////////////////////////////////////////

////i2c通信//////////////////////////////////
int val_axu=0;
int trigger_val=300;

//コマンドとしてi2cで送られてくる動作する：1/動作しない：：0
byte i2c_command=0;
int motor_command=0;
/////////////////////////////////////////////

// ① 前回値を記録する変数を追加
int last_c = -1;
int last_direction = -1;


///////////////////////////////////////////////
void setup() {
  ////LCD立ち上げ//////////////////////////////////////////////////////
  lcd.begin(16, 2);          // LCDの桁数と行数を指定する(16桁2行)
  lcd.clear();
  /////////////////////////////////////////////////////////////////////

  ////modeの初期表示/////////////////////////////////////////////////////
  char *moji1 = "Push size button"; //書き込みたい文字をポインタで設定
  char_display(0,0,moji1);
  ///////////////////////////////////////////////////////////////////////

  ////countの初期表示/////////////////////////////////////////////////////
  //val_display(0,1,0);
  char *moji2 = "Push + - button"; //書き込みたい文字をポインタで設定
  char_display(0,1,moji2);
  ///////////////////////////////////////////////////////////////////////

  ////ﾋﾟﾝﾓｰﾄﾞ設定////////////////////////////////////////////////////////
  ///ﾓﾆﾀｰ用//////////////////////////////////////////////////////////
  pinMode(switchPin,INPUT_PULLUP);
  pinMode(countdownPin,INPUT_PULLUP);
  pinMode(countupPin,INPUT_PULLUP);
  //////////////////////////////////////////////////////////////////

  ////モーター用////////////////////////////////////////////////////
  pinMode(step_pin, OUTPUT);
  pinMode(dir_pin, OUTPUT);
  pinMode(relay_pin, OUTPUT);

  pinMode(running_led_pin,OUTPUT);
  pinMode(push_led_pin,OUTPUT);
  pinMode(pull_led_pin,OUTPUT);

  pinMode(push_pin,INPUT_PULLUP);
  pinMode(pull_pin,INPUT_PULLUP);

  pinMode(run_pin,INPUT_PULLUP);  
  pinMode(stop_pin,INPUT_PULLUP);

  digitalWrite(dir_pin, LOW);
  digitalWrite(relay_pin, LOW);
  //////////////////////////////////////////////////////////////////////

  ////i2c立ち上げ///////////////////////////////////////////////////////
  Wire.begin();
  /////////////////////////////////////////////////////////////////////

  Serial.begin(9600);
}

void loop() {

  ////モード設定 ///////////////////////////////////////
  sw=threemode_select(switchPin);
  /////////////////////////////////////////////////////

  ////i2ｃデータ取得////////////////////////////////////
  //Wire.requestFrom(1, 1);// request 1 bytes from Slave ID #1

  //while (Wire.available()) {
    //byte val_i2c = Wire.read();
    //val_axu=int(val_i2c)*4;
    //Serial.print("val_axu");
    //Serial.println(val_axu);
  //}
  /////////////////////////////////////////////////////

  ////i2ｃデータ取得（コマンドとしてi2cで送られてくる動作する：1/動作しない：：0）////////////////////////////////////
  Wire.requestFrom(1, 1);//Wire.requestFrom(address, count) request 1 bytes from Slave ID #2

  if (Wire.available()){
    i2c_command = Wire.read();
    motor_command=i2c_command;
    //Serial.print("i2c_command ::");
    //Serial.println(i2c_command);
  }
  /////////////////////////////////////////////////////

  ////ﾓｰﾄﾞの画面表示/////////////////////////////////////////
  if(sw!=sw1)
  {
    if(sw==0){
      char *moji = "20mL syringe"; //書き込みたい文字をポインタで設定
      char_display(0,0,moji);
    }
    if(sw==1){
      char *moji = "10mL syringe"; //書き込みたい文字をポインタで設定
      char_display(0,0,moji);
    }
    if(sw==2){
      char *moji = "1mL syringe"; //書き込みたい文字をポインタで設定
      char_display(0,0,moji);
    }
  }
  /////////////////////////////////////////////////////

/*
  /////カウント////////////////////////////////////////
  c=threemode_counter(countupPin,countdownPin,sw,c);
  display_volume_and_direction();  // ← ここを追加
*/
 /////カウント★変更後（c が変わったときだけ表示更新）////////////////////////////////////////
  int old_c = c;
  c = threemode_counter(countupPin,countdownPin,sw,c);

  if (c != last_c) {
    display_volume_and_direction();
    last_c = c;
  }

  ////////////////////////////////////////////////////

    ////ﾓｰﾄﾞの画面表示/////////////////////////////////////////
  if(sw==0){
    spinvol=648/16;
  }
  if(sw==1){
    spinvol=1051/16;
  }
  if(sw==2){
    spinvol=11787/16;
  }
  /////////////////////////////////////////////////////

  //Serial.print("spinvol;;");
  //Serial.println(spinvol);

////方向決定/////////////////////////////////////////
/*
if (digitalRead(push_pin) == LOW) {
  direction = 0;
  display_volume_and_direction();  // ← ここを追加
}
if (digitalRead(pull_pin) == LOW) {
  direction = 1;
  display_volume_and_direction();  // ← ここを追加
}
*/
  int new_direction = direction;

  if (digitalRead(push_pin) == LOW) new_direction = 0;
  if (digitalRead(pull_pin) == LOW) new_direction = 1;

  if (new_direction != direction) {
    direction = new_direction;
    display_volume_and_direction();
    last_direction = direction;
  }

/////////////////////////////////////////////////////
  //Serial.print("direction::");
  //Serial.println(direction);
  ////方向指示led点灯//////////////////////////////////
  if(direction==0){
    //Serial.println("push");
    digitalWrite(push_led_pin,HIGH);
    digitalWrite(pull_led_pin,LOW);
  }

  if(direction==1){   
    //Serial.println("pull");
    digitalWrite(push_led_pin,LOW);
    digitalWrite(pull_led_pin,HIGH);
  }
  ////////////////////////////////////////////////////
  ////モーター回転_スイッチによって/////////////////////////////////////
  if(digitalRead(run_pin)==LOW){
    while(digitalRead(run_pin)==LOW){
      i=i+1;
      //Serial.println(i);
      delay(1);
      if(i>=1000){
        break;
      }
    }
    //Serial.println(i);
    if(i<1000){
      motorfunc(direction,spinvol,c,1,stop_pin);
      i=0;
    }
    else{
      while(digitalRead(run_pin)==LOW)
      {
        spinMotor(direction,1,stop_pin);
        //Serial.println(i);
        //i=i+1;
        //digitalWrite(running_led_pin,HIGH);
      }
      //digitalWrite(running_led_pin,LOW);
      i=0;
    }
  }
  ////////////////////////////////////////////////////

  ////モーター回転_センサーによって/////////////////////////////////////
  //if(val_axu>trigger_val&&k==0){
    //k=1;
    //motorfunc(direction,spinvol,c,1,stop_pin);
  //}
  //if(val_axu<trigger_val){
    //k=0;
  //}
  ////////////////////////////////////////////////////

  //Serial.print("motor_command::");
  //Serial.println(motor_command);

  ////モーター回転_センサーによって（コマンドとしてi2cで送られてくる動作する：1/動作しない：：0）/////////////////////////////////////
  if(motor_command==1&&k==0){
    Serial.println("CALL motorfunc from I2C");  // ★ これを追加
    k=1;
    motorfunc(direction,spinvol,c,1,stop_pin);
    Serial.println("モーター作動中");
  }
  if(motor_command==0){
    k=0;
  }
  ////////////////////////////////////////////////////

  //Serial.print("k::");
  //Serial.println(k);
  ////////////////////////////////////////////////////

  ////loop用処理//////////////////////////////////////
  sw1=sw;
  ///////////////////////////////////////////////////
  //Serial.println("loop");
  //Serial.print("run_pin");
  //Serial.println(digitalRead(run_pin));
  
  //Serial.print("push_pin");
  //Serial.println(digitalRead(push_pin));

  //Serial.print("pull_pin");
  //Serial.println(digitalRead(pull_pin));

  //Serial.print("countupPin");
  //Serial.println(digitalRead(countupPin));

}

////TB6600ドライバでステッピングモーターを動かす関数※ direction=0(押す)､1(引く)/////////////////////////////////
int motorfunc(int direction,int spinvol, int count,int times,int stop_pin){
  digitalWrite(running_led_pin,HIGH);
  for(int i=0;i<times;i++){
    for(int j=0;j<count;j++){
      spinMotor(direction,spinvol,stop_pin);
    }
  }  
  digitalWrite(running_led_pin,LOW);
  stopMotor();
} 
////////////////////////////////////////////////////////////////////////////////

////TB6600ドライバでステッピングモーターを動かす関数/////////////////////////////////
void spinMotor(int direction, int spinvol,int stop_pin){
  digitalWrite(relay_pin, HIGH);
  if(direction == 0){
    digitalWrite(dir_pin, LOW);
  }
  if(direction == 1){
    digitalWrite(dir_pin, HIGH);
  }                                                                              

  for(int i=0;i<spinvol;i++)
  {
    digitalWrite(step_pin, HIGH);
    delayMicroseconds(750);
    digitalWrite(step_pin, LOW);
    delayMicroseconds(750);
    if(digitalRead(stop_pin) == LOW){
      digitalWrite(relay_pin, LOW);
      digitalWrite(step_pin, LOW);
      Serial.println("stop");
      i=spinvol;
    }
  }
  digitalWrite(relay_pin, LOW);
} 
/////////////////////////////////////////////////////////////////////////////////

////TB6600ドライバでステッピングモーターを止める関数/////////////////////////////////
void stopMotor(){
  digitalWrite(relay_pin, LOW);
  digitalWrite(step_pin, LOW);
}
/////////////////////////////////////////////////////////////////////////////////

////3モード選択する関数//////////////////////////////////////////////////////////
int threemode_select(int switchPin)
{
  if(digitalRead(switchPin) == LOW)
  {
    s=s+1;

    while(digitalRead(switchPin) == LOW)
      {
        delay(100);
      }
  
   sw=s%3;
  }

  return sw;
}
//////////////////////////////////////////////////////////////////////////////////////

////1602Aモジュールに文字列を表示する関数//////////////////////////////////////////////
void char_display(int yoko,int tate,char *moji)
{

    //選択した場所から右端まで前画面を削除する//////
    lcd.setCursor(yoko, tate); 
    for(int i=yoko;i<16;i++){
      lcd.setCursor(i,tate); 
      lcd.print(" ");
    }  
    //////////////////////////////////////////////        
    lcd.setCursor(yoko, tate);                  
    lcd.print(moji);
    //Serial.println(moji);
}
//////////////////////////////////////////////////////////////////////////////////

////1602Aモジュールに値を表示する関数//////////////////////////////////////////////
void val_display(int yoko,int tate,int val)
{

    //選択した場所から右端まで前画面を削除する//////
    lcd.setCursor(yoko, tate); 
    for(int i=yoko;i<16;i++){
      lcd.setCursor(i,tate); 
      lcd.print(" ");
    }  
    //////////////////////////////////////////////        
    lcd.setCursor(yoko, tate);                  
    lcd.print(val);
    //Serial.println(val);
}
//////////////////////////////////////////////////////////////////////////////

////３モード切替できてカウントする関数///////////////////////////////////////////////////////
int threemode_count(int countupPin,int countdownPin,int sw,int count){
  if(digitalRead(countupPin) == LOW)
  {
    if(sw==0){
      count=count + 1;
    }

    if(sw==1){
      count=count + 2;
   }

    if(sw==2){
      count=count + 3;
    }
    val_display(0,1,count*50);
    char *moji2 = "uL"; //書き込みたい文字をポインタで設定
    char_display(4,1,moji2);
    delay(250);

    while(digitalRead(countupPin) == LOW)
      {
      if(sw==0){
        count=count + 1;
     }

    if(sw==1){
       count=count + 2;
      }

      if(sw==2){
        count=count + 3;
      }
      val_display(0,1,count*50);
      char *moji2 = "uL"; //書き込みたい文字をポインタで設定
      char_display(4,1,moji2);
      delay(100);
      }
  }
   if(digitalRead(countdownPin) == LOW)
  {
    if(sw==0){
      count=count - 1;
    }

    if(sw==1){
      count=count - 2;
   }

    if(sw==2){
      count=count - 3;
    }
    val_display(0,1,count*50);
    char *moji2 = "uL"; //書き込みたい文字をポインタで設定
    char_display(4,1,moji2);
    delay(250);

    while(digitalRead(countdownPin) == LOW)
    {
      if(sw==0){
        count=count - 1;
     }

      if(sw==1)
      {                                                                                              
       count=count - 2;
      }

      if(sw==2){
        count=count - 3;
      }
      val_display(0,1,count*50);
      char *moji2 = "uL"; //書き込みたい文字をポインタで設定
      char_display(4,1,moji2);
      delay(100);
      }
  }
  return count;
}
/////////////////////////////////////////////////////////////////////////////////////////

////タダのカウント//////////////////////////////////////////////////////////////////////////
////３モード切替できてカウントする関数///////////////////////////////////////////////////////
int threemode_counter(int countupPin,int countdownPin,int sw,int count){
  if(digitalRead(countupPin) == LOW)
  {
    if(sw==0){
      count=count + 1;
    }

    if(sw==1){
      count=count + 1;
   }

    if(sw==2){
      count=count + 1;
    }
    val_display(0,1,count*50);
    char *moji2 = "uL"; //書き込みたい文字をポインタで設定
    char_display(4,1,moji2);
    delay(250);

    while(digitalRead(countupPin) == LOW)
      {
      if(sw==0){
        count=count + 1;
        if(count<0){
          count=0;
        }
     }

    if(sw==1){
       count=count + 1;
       if(count<0){
         count=0;
       }
      }

      if(sw==2){
        count=count + 1;
        if(count<0){
          count=0;
        }
      }
      val_display(0,1,count*50);
      char *moji2 = "uL"; //書き込みたい文字をポインタで設定
      char_display(4,1,moji2);
      delay(100);
      }
  }
   if(digitalRead(countdownPin) == LOW)
  {
    if(sw==0){
      count=count - 1;
      if(count<0){
        count=0;
      }
    }

    if(sw==1){
      count=count - 1;
      if(count<0){
        count=0;
      }
   }

    if(sw==2){
      count=count - 1;
      if(count<0){
        count=0;
      }
    }
    val_display(0,1,count*50);
    char *moji2 = "uL"; //書き込みたい文字をポインタで設定
    char_display(4,1,moji2);
    delay(250);

    while(digitalRead(countdownPin) == LOW)
      {
      if(sw==0){
        count=count - 1;
        if(count<0){
          count=0;
        }
     }

      if(sw==1)
      {                                                      
        count=count - 1;
        if(count<0){
          count=0;
        }
      }

      if(sw==2){
        count=count - 1;
        if(count<0){
          count=0;
        }
      }
    
      val_display(0,1,count*50);
      char *moji2 = "uL"; //書き込みたい文字をポインタで設定
      char_display(4,1,moji2);
      delay(100);
      }
  }
  return count;
}
/////////////////////////////////////////////////////////////////////////////////////////

// 追加：体積＋方向をまとめて表示する関数
void display_volume_and_direction() {
  // 2行目を一度クリア
  lcd.setCursor(0, 1);
  for (int i = 0; i < 16; i++) {
    lcd.setCursor(i, 1);
    lcd.print(" ");
  }

  // 先頭から "○○uL pull/push" を表示
  lcd.setCursor(0, 1);
  lcd.print(c * 50);   // c はグローバル変数
  lcd.print("uL ");

  if (direction == 0) {
    lcd.print("    [push]");
  } else {
    lcd.print("    [pull]");
  }
}
