# 手術後のリハビリの様子を、1つの画面で見守れるか

体の動きと部屋の環境をセンサーで読み取り、**活動量、異常、居場所**を表示する画面の試作です。

![活動量、現在のエリア、室温、光と音の量を並べた画面。模擬データで表示](docs/images/dashboard.png)

<sub>模擬データで撮影。</sub>

`Python` `Streamlit` `pandas` `NumPy` `pyserial` ／ 状態：試作（医療機器ではありません。患者さんでの利用や検証もしていません）

## 手術後に見続けたいこと

大学の授業で作った作品です。

手術後は、どれだけ動けたか、転んでいないか、休める環境かを続けて見る必要があります。小型センサー（micro:bit）の値を、1つの画面にまとめて表示します。

## 4種類の値を1画面に

| 機能 | 仕組み |
|---|---|
| 活動量 | 加速度の変化を足し合わせ、目標と比べる |
| 異常の表示 | 加速度2.5以上、または音量90以上で警告を出す |
| 居場所の推定 | 加速度から移動を計算し、ボタンを押した場所で補正する |
| 環境の表示 | 室温、光、音を目安の値と比べる |

## センサーから画面まで

```mermaid
flowchart LR
  S[センサー<br>シリアル通信] --> C[数値に変換]
  D[模擬データ] -.接続がないとき.-> C
  C --> K[活動量・警告・位置を計算] --> V[画面]
```

## センサーがなくても動き、位置のずれを抑える

- **センサーがなくても試せる**：接続できないときは、自動で模擬データに切り替わります。
- **位置のずれを抑える**：加速度からの位置計算は誤差が積み重なります。急な値を抑え、速度を少しずつ弱め、ボタンで正しい場所に戻します。

## 自分のPCで試す

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install streamlit pandas numpy pyserial pillow
.venv\Scripts\python -m streamlit run app.py
```

Python 3.13 と模擬データで、画面が表示されることを確認しました（2026-12-26）。

## 医療で使えない理由と、残る課題

- 画面に「AI分析」とありますが、AIのモデルは使っていません。決めた条件による判定で、一部の値は乱数です。
- 警告は画面に出るだけで、外部への通知はしません。
- 警告の基準値に医学的な裏づけはなく、位置の正確さも測っていません。
- センサーの接続先は `COM3` に固定されています。自動テストはありません。

## 担当とAIの利用

1人で、企画から発表まですべて担当しました。センサーには micro:bit を使いました。開発では大部分でAIを使っています。

---

**English summary** — A single-screen Streamlit prototype for monitoring post-surgery rehabilitation from motion and room sensors, falling back to simulated data when no sensor is connected. Alerts are simple thresholds with no medical validation; it is not a medical device.
