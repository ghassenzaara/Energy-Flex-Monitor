# OPC UA Energy Optimizer

A Python-based simulation to manage industrial energy loads using OPC UA. Built as a technical proof-of-concept for the HiWi application at **ETA-Fabrik**.

##  Project Overview
This project connects a **Server** (simulating two machines) and a **Client** (the energy manager) to demonstrate **Load Shedding**. It automatically cuts power to non-critical machines when the grid limit (13.8 kW) is exceeded.

##  Engineering Challenges & Solutions
During development, several critical control theory and implementation challenges were encountered and solved:

### 1. Optimization Deadlock & State Awareness
* **The Challenge:** When the grid was overloaded but *both* machines were flagged as "Necessary" (Critical Priority), the initial algorithm entered a loop, endlessly attempting to optimize and spamming the logs with failure messages.
* **The Solution:** Implemented a **State-Aware Logic** in the Client. A "Failure Flag" latches when optimization is impossible. The system then enters a passive monitoring state and only re-triggers the optimization logic when a context change (e.g., a machine becoming "Unnecessary") is detected.

### 2. Control Loop Oscillation ("Bang-Bang" Control)
* **The Challenge:** Instantaneously switching machines On/Off caused power spikes, leading to the system cutting power, immediately detecting low load, and turning it back on (Flickering).
* **The Solution:** Implemented **Soft-Start Inertia** in the Server simulation.
    * **Ramp Up:** Simulates physical motor spin-up at a gradual rate (`0.8 kW/s`).
    * **Ramp Down:** Simulates realistic motor braking with a faster decay rate (`2.0 kW/s`).
    * This asymmetry stabilizes the control loop and prevents immediate re-triggering during shutdown sequences.

### 3. Sensor Noise & Safety Margins
* **The Challenge:** Real-world sensors are noisy. Simulating Gaussian noise (`±0.1 kW`) caused the total load to fluctuate above the 14.0 kW limit even when stable, triggering false alarms.
* **The Solution:** Implemented a **Hysteresis Safety Margin**. The limit was adjusted to **13.8 kW** to account for the worst-case constructive interference of noise (-0.2 kW) from two sensors.

##  Tech Stack
* **Language:** Python 3.12 (Downgraded from 3.14 to resolve `asyncua` serialization conflicts)
* **Protocol:** OPC UA (IEC 62541)
* **Library:** `opcua-asyncio`

##  Logic Visualization
1.  **Server:** Simulates stochastic production schedules (random `IsNecessary` flags) and physical power profiles.
2.  **Client:** Aggregates load: `Total = Machine_1 + Machine_2`.
3.  **Decision Engine:**
    * *IF* `Total > 13.8 kW` *AND* `Machine_X != Necessary` -> **SHUTDOWN**.
    * *IF* `Total > 13.8 kW` *AND* `All Machines == Necessary` -> **REPORT CRITICAL STATE & WAIT**.

##  How to Run
To test the simulation locally:

### 1. Prerequisites
Ensure you have Python 3.10+ installed.
```bash
  pip install asyncua
```

### 2. Start the Digital Twin (Server)
Open the first terminal. This simulates the physics and sensors.
```bash
  python server.py
```
*You will see the motor inertia simulation and sensor readings starting.*

### 3. Start the Optimizer (Client)
Open a second terminal. This runs the control logic.
```bash
  python client.py
```
*Watch the output as the Client detects high loads and intelligently sheds power based on machine necessity.*