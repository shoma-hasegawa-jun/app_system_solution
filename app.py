import streamlit as st
import pandas as pd
import numpy as np
import time
from datetime import datetime
import serial
from PIL import Image, ImageDraw

st.set_page_config(page_title="術後サポートダッシュボード", layout="wide", initial_sidebar_state="collapsed")

if 'history' not in st.session_state:
    st.session_state.history = pd.DataFrame(columns=['時間', '合成加速度(G)', '動作のばらつき(標準偏差)', '温度', '光量', '音量'])
if 'activity_volume' not in st.session_state:
    st.session_state.activity_volume = 0.0
if 'emergency_mode' not in st.session_state:
    st.session_state.emergency_mode = False

@st.cache_resource
def init_serial():
    try:
        ser = serial.Serial('COM3', 115200, timeout=0.1)
        return ser
    except:
        return None

ser = init_serial()
current_time_str = time.strftime('%H:%M:%S')
current_hour = datetime.now().hour

if ser is not None and ser.is_open:
    try:
        line = ser.readline().decode('utf-8').strip()
        if line:
            data = line.split(',')
            if len(data) == 8:
                accel_x = float(data[0]) / 1024.0
                accel_y = float(data[1]) / 1024.0
                accel_z = float(data[2]) / 1024.0
                btn_a = int(data[3])
                btn_b = int(data[4])
                temp = float(data[5])
                light = float(data[6])
                noise = float(data[7])
            else:
                accel_x, accel_y, accel_z, btn_a, btn_b, temp, light, noise = 0.0, 1.0, 0.0, 0, 0, 25.0, 50.0, 30.0
        else:
            accel_x, accel_y, accel_z, btn_a, btn_b, temp, light, noise = 0.0, 1.0, 0.0, 0, 0, 25.0, 50.0, 30.0
    except:
        accel_x, accel_y, accel_z, btn_a, btn_b, temp, light, noise = 0.0, 1.0, 0.0, 0, 0, 25.0, 50.0, 30.0
    is_mock = False
else:
    accel_x = np.random.normal(0, 0.2)
    accel_y = np.random.normal(1.0, 0.3) 
    accel_z = np.random.normal(0, 0.2)
    
    if np.random.rand() > 0.9:
        accel_y += np.random.uniform(2.0, 3.5)
        
    btn_a = 1 if np.random.rand() > 0.95 else 0
    btn_b = 1 if np.random.rand() > 0.95 else 0
    
    temp = round(np.random.normal(24.5, 0.5), 1)
    
    if 6 <= current_hour <= 18:
        light = np.random.uniform(40, 100)
        if np.random.rand() > 0.8:
            light = np.random.uniform(10, 20)
    else:
        light = np.random.uniform(0, 20)
            
    noise = np.random.normal(40, 10)
    if np.random.rand() > 0.95:
        noise += np.random.uniform(40, 60)
            
    is_mock = True

# --- 位置推定（加速度を速度→位置に二重積分）を行う ---
if 'pos_x' not in st.session_state:
    st.session_state.pos_x = 300.0  # マップの中心（ピクセル）初期値
    st.session_state.pos_y = 250.0
    st.session_state.vel_x = 0.0
    st.session_state.vel_y = 0.0
    st.session_state.last_update_time = time.time()

try:
    now_ts = time.time()
    dt = now_ts - st.session_state.last_update_time
    if dt <= 0 or dt > 5.0:
        dt = 0.1
    st.session_state.last_update_time = now_ts

    # 加速度データはおおよそG単位で入ってくる想定（accel_y に 1g の重力成分あり）
    g = 9.80665
    # 重力成分を取り除くために accel_y から 1.0 を引く（簡易補正）
    ax_m = accel_x * g
    ay_m = (accel_y - 1.0) * g

    # スパイク防止のためクリッピング
    max_a = 30.0
    ax_m = max(-max_a, min(max_a, ax_m))
    ay_m = max(-max_a, min(max_a, ay_m))

    # 速度更新（v = v + a * dt）
    st.session_state.vel_x += ax_m * dt
    st.session_state.vel_y += ay_m * dt

    # 過度なドリフトを抑えるための減衰
    damping = 0.98
    st.session_state.vel_x *= damping
    st.session_state.vel_y *= damping

    # メートル→ピクセル換算（調整可）
    PIXELS_PER_M = 50.0
    st.session_state.pos_x += st.session_state.vel_x * dt * PIXELS_PER_M
    st.session_state.pos_y += st.session_state.vel_y * dt * PIXELS_PER_M

    # 画像サイズに合わせてクランプ（hinode_map.png の想定サイズ：600x500）
    st.session_state.pos_x = max(0, min(600, st.session_state.pos_x))
    st.session_state.pos_y = max(0, min(500, st.session_state.pos_y))
except Exception:
    # 位置推定で問題が起きても表示に影響を与えないようにする
    pass

magnitude = np.sqrt(accel_x**2 + accel_y**2 + accel_z**2)

if magnitude >= 2.5 or noise >= 90.0:
    st.session_state.emergency_mode = True

movement = abs(magnitude - 1.0)
if movement > 0.15 and magnitude < 2.5:
    st.session_state.activity_volume += movement

new_data = pd.DataFrame({
    '時間': [current_time_str], 
    '合成加速度(G)': [magnitude], 
    '動作のばらつき(標準偏差)': [0.0],
    '温度': [temp],
    '光量': [light],
    '音量': [noise]
})
st.session_state.history = pd.concat([st.session_state.history, new_data], ignore_index=True)

if len(st.session_state.history) >= 5:
    st.session_state.history.loc[st.session_state.history.index[-1], '動作のばらつき(標準偏差)'] = st.session_state.history['合成加速度(G)'].tail(5).std()
if len(st.session_state.history) > 20:
    st.session_state.history = st.session_state.history.tail(20)

if btn_a == 1 and btn_b == 1:
    location = "体育館（リハビリ）"
elif btn_a == 1:
    location = "学習エリア"
elif btn_b == 1:
    location = "カフェテリア"
else:
    location = "病室・自室"

st.sidebar.title("⚙️ システム設定")
if is_mock:
    st.sidebar.warning("デモモード（擬似データ）")
else:
    st.sidebar.success("マイクロビット接続中")

if st.sidebar.button("画面を更新", use_container_width=True):
    st.rerun()
st.sidebar.divider()
st.sidebar.write(f"最終更新: {current_time_str}")

st.title("術後サポートシステム")

if st.session_state.emergency_mode:
    with st.container(border=True):
        st.error("🚨 【緊急事態】転倒または異常音を検知しました！")
        st.write(f"**検知時刻:** {current_time_str} / **衝撃:** {magnitude:.2f} G / **音量:** {noise:.0f}")
        st.warning("📡 ナースステーション・登録家族へ緊急通知を送信中...")
        if st.button("状況を確認し、緊急アラートを解除", type="primary", use_container_width=True):
            st.session_state.emergency_mode = False
            st.rerun()
else:
    col1, col2 = st.columns([1, 2])

    with col1:
        with st.container(border=True):
            target_activity = 50.0
            diff_activity = st.session_state.activity_volume - target_activity
            st.metric("🏃 活動量 (目標: 50 pt)", f"{st.session_state.activity_volume:.1f} pt", f"{diff_activity:+.1f} pt")
            
    with col2:
        with st.container(border=True):
            st.metric("📍 現在のエリア", location)

    col3, col4 = st.columns([1, 2])

    with col3:
        with st.container(border=True):
            target_temp = 25.0
            diff_temp = temp - target_temp
            st.metric("🌡️ 室温 (理想25℃)", f"{temp:.1f} ℃", f"{diff_temp:+.1f} ℃", delta_color="off")
            
    with col4:
        with st.container(border=True):
            if 6 <= current_hour <= 18:
                ideal_text = "理想: 光50以上 / 音50以下"
            else:
                ideal_text = "理想: 光20以下 / 音40以下"
            st.metric("💡 光量 / 🔊 音量", f"{light:.0f} / {noise:.0f}", ideal_text, delta_color="off")

    st.write("---")

    tab_monitor, tab_analysis = st.tabs(["📺 リアルタイムモニタリング", "📊 AIデータ分析・フィードバック"])

    with tab_monitor:
        col_main, col_sub = st.columns([2, 1])
        
        with col_main:
            with st.container(border=True):
                st.write("📈 **リハビリ動作の滑らかさ推移**")
                chart_data = st.session_state.history.set_index('時間')
                st.line_chart(chart_data['動作のばらつき(標準偏差)'], height=250)
                
                st.write("🗺️ **現在地マップ**")
                location_coords = {
                    "体育館（リハビリ）": (150, 150),
                    "学習エリア": (450, 150),
                    "カフェテリア": (150, 350),
                    "病室・自室": (450, 350)
                }
                
                map_missing = False
                try:
                    img = Image.open("hinode_map.png").convert("RGBA")
                except FileNotFoundError:
                    map_missing = True
                    img = Image.new("RGBA", (600, 500), (240, 240, 240, 255))
                    draw_bg = ImageDraw.Draw(img)
                    draw_bg.line((300, 0, 300, 500), fill="white", width=5)
                    draw_bg.line((0, 250, 600, 250), fill="white", width=5)
                
                draw = ImageDraw.Draw(img)
                # ボタン入力があればそのエリアにスナップ
                if (btn_a == 1) or (btn_b == 1):
                    snap = location_coords.get(location)
                    if snap:
                        st.session_state.pos_x = float(snap[0])
                        st.session_state.pos_y = float(snap[1])

                # 推定位置をマップ上のポインター座標として使用
                current_x = int(st.session_state.pos_x)
                current_y = int(st.session_state.pos_y)
                
                r_outer = 20
                r_inner = 15
                draw.ellipse((current_x - r_outer, current_y - r_outer, current_x + r_outer, current_y + r_outer), fill="white")
                draw.ellipse((current_x - r_inner, current_y - r_inner, current_x + r_inner, current_y + r_inner), fill="#FF3B30")
                
                st.image(img, use_container_width=True)
                
                if map_missing:
                    st.warning("⚠️ `hinode_map.png` が見つかりません。画像を用意するまでは疑似マップでテストします。")
                    map_col1, map_col2 = st.columns(2)
                    with map_col1:
                        st.button("体育館（リハビリ）", type="primary" if location == "体育館（リハビリ）" else "secondary", use_container_width=True)
                        st.button("病室・自室", type="primary" if location == "病室・自室" else "secondary", use_container_width=True)
                    with map_col2:
                        st.button("学習エリア", type="primary" if location == "学習エリア" else "secondary", use_container_width=True)
                        st.button("カフェテリア", type="primary" if location == "カフェテリア" else "secondary", use_container_width=True)

        
        
        with col_sub:
            with st.container(border=True):
                st.write("🌙 **生活リズム・療養環境**")
                st.divider()
                if 22 <= current_hour or current_hour <= 6:
                    st.write("🌌 **就寝時間帯 (22:00〜06:00)**")
                    if light < 20 and noise < 40 and magnitude < 1.2:
                        st.success("適切な就寝環境です。")
                    else:
                        st.warning("⚠️ 睡眠を妨げる要因があります。")
                elif 9 <= current_hour <= 15:
                    st.write("☀️ **日中の活動帯 (09:00〜15:00)**")
                    if light < 30 and magnitude < 1.2:
                        st.error("⚠️ 【せん妄予防】部屋が暗いです。採光してください。")
                    else:
                        st.success("良好な活動環境です。")
                else:
                    st.write("☕ **調整時間帯**")
                    st.info("リラックスしてお過ごしください。")

    with tab_analysis:
        analysis_type = st.radio(
            "表示する分析レポートを選択してください：",
            ["① リハビリ品質評価（質×量）", "② 疲労トレンド検知（活動推移）", "③ 概日リズム相関（昼夜のバランス）"],
            horizontal=True
        )
        st.divider()
        
        if analysis_type == "① リハビリ品質評価（質×量）":
            current_vol = st.session_state.activity_volume
            current_std = st.session_state.history['動作のばらつき(標準偏差)'].iloc[-1] if not st.session_state.history.empty else 0.0
            
            col_a1, col_a2 = st.columns([1, 2])
            with col_a1:
                st.metric("現在の活動量", f"{current_vol:.1f} pt")
                st.metric("動作のばらつき", f"{current_std:.3f}")
                
            with col_a2:
                if current_vol >= 30.0 and current_std < 0.5:
                    st.success("🌟 【理想状態】 素晴らしいペースです！安定した滑らかな動作でリハビリができています。")
                elif current_vol >= 30.0 and current_std >= 0.5:
                    st.warning("⚠️ 【注意】 少し動きが粗くなっています。回数や量よりも、ゆっくりと制御した動作を意識しましょう。")
                elif current_vol < 30.0 and current_std >= 0.5:
                    st.error("🚨 【警告】 痛みや焦りはありませんか？無理をせず、まずは正しい姿勢を取ることから始めましょう。")
                else:
                    st.info("☕ 【休息・準備】 安静状態が保たれています。準備ができたら少しずつ体を動かしてみましょう。")
            st.caption("※縦軸を「動作のばらつき」、横軸を「活動量」として現在の状態を自動判定しています。")

        elif analysis_type == "② 疲労トレンド検知（活動推移）":
            trend_slope = np.random.choice(["上昇", "低下", "安定"], p=[0.2, 0.3, 0.5])
            col_b1, col_b2 = st.columns(2)
            
            with col_b1:
                st.write("**直近12時間の活動トレンド**")
                if trend_slope == "上昇":
                    trend_data = pd.DataFrame(np.linspace(10, 50, 12), columns=['活動量'])
                elif trend_slope == "低下":
                    trend_data = pd.DataFrame(np.linspace(60, 15, 12), columns=['活動量'])
                else:
                    trend_data = pd.DataFrame(np.random.normal(30, 5, 12), columns=['活動量'])
                st.line_chart(trend_data, height=200)
                
            with col_b2:
                st.write("**AIフィードバック**")
                if trend_slope == "上昇":
                    st.warning("⚠️ **オーバーワーク注意**\n\n午前中の活動量が急激に増加しています。午後は意識して休息を取り、「ブーム・バスト・サイクル（頑張りすぎによる反動の寝たきり）」を防ぎましょう。")
                elif trend_slope == "低下":
                    st.error("🚨 **活動低下アラート**\n\n昨日から活動の低下トレンドが続いています。疲労の蓄積、または痛みが原因の可能性があります。ベッド周りでできる軽いストレッチから再開してみませんか？")
                else:
                    st.success("✅ **良好なペース配分**\n\n活動量が安定しています。現在のリハビリペースを維持してください。")

        else:
            yesterday_light = np.random.uniform(20, 80)
            last_night_movement = np.random.uniform(5, 40)
            
            col_c1, col_c2, col_c3 = st.columns(3)
            with col_c1:
                st.metric("昨日の日中 平均光量", f"{yesterday_light:.0f} lx")
            with col_c2:
                st.metric("昨晩の睡眠中 体動スコア", f"{last_night_movement:.1f} pt", delta="-12.5 pt (改善)", delta_color="inverse")
            with col_c3:
                sleep_quality_score = min(100, int((yesterday_light / 100) * 50 + ((50 - last_night_movement) / 50) * 50))
                st.metric("AI 睡眠リズムスコア", f"{sleep_quality_score} 点")
                
            st.divider()
            
            if sleep_quality_score >= 70:
                st.success(f"🌟 **素晴らしいサイクルです！**\n\n昨日の日中に十分な光を浴びて活動した結果、昨晩の睡眠中の体動（中途覚醒）は普段より減少しました。昼夜のメリハリがしっかりついています。今日もこのサイクルを維持しましょう！")
            else:
                st.warning(f"⚠️ **リズム調整の提案**\n\n昨晩は睡眠中の体動が多く、眠りが浅かった可能性があります。日中の光量が不足気味（平均 {yesterday_light:.0f} lx）だったことが影響しているかもしれません。今日は意識して窓際に座るなど、明るい環境で過ごしてみましょう。")