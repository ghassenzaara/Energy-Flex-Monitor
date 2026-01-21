import asyncio
import logging
import random
from asyncua import Server, ua

# SIMULATION CONFIG
# How fast the machine spins up (kW per second)
RAMP_UP_RATE = 0.8
RAMP_DOWN_RATE = 2.0  # Motors stop faster than they start


async def main():
    server = Server()
    await server.init()
    server.set_endpoint("opc.tcp://0.0.0.0:4840/freeopcua/server/")
    server.set_server_name("ETA-Fabrik Simulation Server")

    uri = "http://eta-fabrik.de/production-line"
    idx = await server.register_namespace(uri)

    # --- MACHINE 1: CLEANING ---
    clean_obj = await server.nodes.objects.add_object(idx, "CleaningMachine")
    p_clean = await clean_obj.add_variable(idx, "Power", 0.0)
    n_clean = await clean_obj.add_variable(idx, "IsNecessary", True)
    s_clean = await clean_obj.add_variable(idx, "PowerState", True)
    await s_clean.set_writable()

    # --- MACHINE 2: MILLING ---
    mill_obj = await server.nodes.objects.add_object(idx, "MillingMachine")
    p_mill = await mill_obj.add_variable(idx, "Power", 0.0)
    n_mill = await mill_obj.add_variable(idx, "IsNecessary", False)
    s_mill = await mill_obj.add_variable(idx, "PowerState", True)
    await s_mill.set_writable()

    print(f"Server started. Simulating Motor Inertia & Noisy Sensors...")

    # Internal variables to track "Actual" speed (not visible to OPC UA directly)
    current_p1 = 0.0
    current_p2 = 0.0

    async with server:
        while True:
            # 1. DETERMINE TARGET POWER
            # Cleaning Machine Target: 8.0 kW if ON, 0.1 kW if OFF
            target_p1 = 8.0 if (await s_clean.read_value()) else 0.1

            # Milling Machine Target: 6.0 kW if ON, 0.1 kW if OFF
            target_p2 = 6.0 if (await s_mill.read_value()) else 0.1

            # 2. APPLY RAMPING LOGIC (PHYSICS)
            # Machine 1 Logic
            if current_p1 < target_p1:
                current_p1 += RAMP_UP_RATE  # Ramp Up
                if current_p1 > target_p1: current_p1 = target_p1
            elif current_p1 > target_p1:
                current_p1 -= RAMP_DOWN_RATE  # Ramp Down
                if current_p1 < target_p1: current_p1 = target_p1

            # Machine 2 Logic
            if current_p2 < target_p2:
                current_p2 += RAMP_UP_RATE
                if current_p2 > target_p2: current_p2 = target_p2
            elif current_p2 > target_p2:
                current_p2 -= RAMP_DOWN_RATE
                if current_p2 < target_p2: current_p2 = target_p2

            # 3. ADD NOISE AND WRITE TO SERVER
            # UPDATED: Noise range increased to [-0.1, 0.1] for realism
            # Only add noise if motor is running (power > 1.0)
            noise1 = random.uniform(-0.1, 0.1) if current_p1 > 1.0 else 0.0
            noise2 = random.uniform(-0.1, 0.1) if current_p2 > 1.0 else 0.0

            await p_clean.write_value(current_p1 + noise1)
            await p_mill.write_value(current_p2 + noise2)

            # 4. RANDOM NECESSITY CHANGES (Scenario Simulation)
            if random.random() > 0.95:
                # Toggle Milling necessity
                current_nec = await n_mill.read_value()
                await n_mill.write_value(not current_nec)
                print(f"[SIMULATION] Milling Machine Necessity Changed to: {not current_nec}")

            # Debug Print (Showing the noisy values)
            total_load = (current_p1 + noise1) + (current_p2 + noise2)
            print(f"Load: {total_load:.2f} kW | Mill Necessary: {await n_mill.read_value()}")

            await asyncio.sleep(0.5)  # Run faster (0.5s) to make ramping smoother


if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING)
    asyncio.run(main())