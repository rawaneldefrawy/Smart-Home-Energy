
import streamlit as st
import pandas as pd
import paho.mqtt.client as mqtt
import json
import threading
import time
import uuid

# =========================
# PAGE CONFIGURATION
# =========================

st.set_page_config(
    page_title="Smart Home Energy",
    page_icon="🏠",
    layout="wide"
)

MQTT_SERVER = "broker.hivemq.com"
MQTT_PORT = 1883
MQTT_TOPIC = "smart-home-energy-4829519226100961/data"

# =========================
# SHARED MQTT DATA
# =========================

@st.cache_resource
def get_mqtt_data():

    data = {
        "connected": False,
        "received": False,
        "payload": {},
        "last_message_time": None,
        "lock": threading.Lock()
    }

    # MQTT CONNECT CALLBACK
    def on_connect(client, userdata, flags, reason_code, properties):

        if not reason_code.is_failure:

            print("MQTT Connected!")

            with data["lock"]:
                data["connected"] = True

            result, mid = client.subscribe(MQTT_TOPIC)

            print("Subscribed to:", MQTT_TOPIC)

        else:

            print("MQTT Connection Failed:", reason_code)

    # MQTT DISCONNECT CALLBACK
    def on_disconnect(client, userdata, disconnect_flags,
                      reason_code, properties):

        with data["lock"]:
            data["connected"] = False

        print("MQTT Disconnected:", reason_code)

    # MQTT MESSAGE CALLBACK
    def on_message(client, userdata, msg):

        try:

            message = json.loads(
                msg.payload.decode("utf-8")
            )

            with data["lock"]:

                data["payload"] = message
                data["received"] = True
                data["last_message_time"] = time.time()

            print("Data Received:", message)

        except Exception as e:

            print("Message Error:", e)

    # CREATE MQTT CLIENT WITH UNIQUE ID
    client = mqtt.Client(
        callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
        client_id="SmartHomeDashboard_" + uuid.uuid4().hex[:10],
        protocol=mqtt.MQTTv311
    )

    client.on_connect = on_connect
    client.on_disconnect = on_disconnect
    client.on_message = on_message

    # AUTOMATIC RECONNECTION
    client.reconnect_delay_set(
        min_delay=1,
        max_delay=30
    )

    # ASYNCHRONOUS CONNECTION
    client.connect_async(
        MQTT_SERVER,
        MQTT_PORT,
        60
    )

    client.loop_start()

    return data


# =========================
# START MQTT
# =========================

try:

    mqtt_data = get_mqtt_data()
    mqtt_error = None

except Exception as e:

    mqtt_data = None
    mqtt_error = str(e)


# =========================
# DASHBOARD HEADER
# =========================

st.title("🏠 Smart Home Energy Dashboard")

st.subheader("Smart Home Energy Monitoring System")

st.markdown("---")


# =========================
# SIDEBAR SETTINGS
# =========================

st.sidebar.header("⚙️ Settings")

tariff = st.sidebar.number_input(
    "Electricity Price (EGP/kWh)",
    min_value=0.1,
    value=1.5,
    step=0.1
)

st.sidebar.info("LIVE MQTT Monitoring")


# =========================
# LIVE DASHBOARD
# =========================

@st.fragment(run_every=1)
def live_dashboard():

    if mqtt_data is None:

        st.error("Unable to connect to MQTT broker.")

        st.code(mqtt_error)

        return

    with mqtt_data["lock"]:

        connected = mqtt_data["connected"]
        received = mqtt_data["received"]
        data = mqtt_data["payload"].copy()
        last_message_time = mqtt_data["last_message_time"]

    # =========================
    # LIVE CONNECTION STATUS
    # =========================

    with st.sidebar:

        if connected:

            st.success("MQTT Connected")

        else:

            st.warning("Reconnecting to MQTT...")

        if received:

            st.success("Live Data Received")

    if not received:

        st.warning(
            "Waiting for ESP32 data from Wokwi..."
        )

        return

    # =========================
    # LAST DATA STATUS
    # =========================

    if not connected:

        st.warning(
            "MQTT disconnected. Showing the last received data."
        )

    if last_message_time is not None:

        age = time.time() - last_message_time

        if age > 10:

            st.warning(
                f"No new MQTT data for {int(age)} seconds."
            )

        else:

            st.success("Dashboard is receiving live data!")

    # =========================
    # APPLIANCE POWER
    # =========================

    ac_power = float(data.get("ac_power", 0))
    heater_power = float(data.get("heater_power", 0))
    washing_power = float(data.get("washing_power", 0))

    # =========================
    # APPLIANCE STATUS
    # =========================

    ac_status = bool(int(data.get("ac_status", 0)))
    heater_status = bool(int(data.get("heater_status", 0)))
    washing_status = bool(int(data.get("washing_status", 0)))

    # =========================
    # ENERGY
    # =========================

    ac_energy = float(data.get("ac_energy", 0))
    heater_energy = float(data.get("heater_energy", 0))
    washing_energy = float(data.get("washing_energy", 0))

    total_energy = float(data.get("total_energy", 0))

    total_cost = total_energy * tariff

    # =========================
    # APPLIANCE MONITORING
    # =========================

    st.header("🔌 Appliance Monitoring")

    col1, col2, col3 = st.columns(3)

    with col1:

        st.metric(
            "❄️ Air Conditioner",
            f"{ac_power:.2f} W"
        )

        if ac_status:
            st.success("ON")
        else:
            st.error("OFF")

    with col2:

        st.metric(
            "🔥 Water Heater",
            f"{heater_power:.2f} W"
        )

        if heater_status:
            st.success("ON")
        else:
            st.error("OFF")

    with col3:

        st.metric(
            "🧺 Washing Machine",
            f"{washing_power:.2f} W"
        )

        if washing_status:
            st.success("ON")
        else:
            st.error("OFF")

    st.markdown("---")

    # =========================
    # ENERGY CONSUMPTION
    # =========================

    st.header("⚡ Energy Consumption")

    col1, col2 = st.columns(2)

    col1.metric(
        "Total Energy",
        f"{total_energy:.6f} kWh"
    )

    col2.metric(
        "Estimated Cost",
        f"{total_cost:.4f} EGP"
    )

    st.markdown("---")

    # =========================
    # ENERGY COMPARISON
    # =========================

    st.header("📊 Appliance Energy Comparison")

    chart_data = pd.DataFrame({

        "Appliance": [
            "Air Conditioner",
            "Water Heater",
            "Washing Machine"
        ],

        "Energy (kWh)": [
            ac_energy,
            heater_energy,
            washing_energy
        ]

    })

    st.bar_chart(
        chart_data,
        x="Appliance",
        y="Energy (kWh)"
    )

    st.markdown("---")

    st.caption(
        "Smart Home Energy Digital Twin | "
        "Live MQTT Monitoring"
    )


live_dashboard()
