import asyncio
from asyncua import Client

# CONFIGURATION (Considering Sensor Noise: [-0.1 ; 0.1] for every sensor)
FACTORY_MAX_LIMIT = 13.8


async def main():
    url = "opc.tcp://localhost:4840/freeopcua/server/"

    async with Client(url=url) as client:
        print(f"Connected to Energy Manager at {url}")

        # 1. SETUP: Find the Namespace and Nodes
        uri = "http://eta-fabrik.de/production-line"
        idx = await client.get_namespace_index(uri)

        # Map Nodes
        clean_p = await client.nodes.root.get_child(["0:Objects", f"{idx}:CleaningMachine", f"{idx}:Power"])
        clean_nec = await client.nodes.root.get_child(["0:Objects", f"{idx}:CleaningMachine", f"{idx}:IsNecessary"])
        clean_state = await client.nodes.root.get_child(["0:Objects", f"{idx}:CleaningMachine", f"{idx}:PowerState"])

        mill_p = await client.nodes.root.get_child(["0:Objects", f"{idx}:MillingMachine", f"{idx}:Power"])
        mill_nec = await client.nodes.root.get_child(["0:Objects", f"{idx}:MillingMachine", f"{idx}:IsNecessary"])
        mill_state = await client.nodes.root.get_child(["0:Objects", f"{idx}:MillingMachine", f"{idx}:PowerState"])

        print(f">> System Armed. Max Load: {FACTORY_MAX_LIMIT} kW. Waiting for violations...")

        # STATE FLAGS (To prevent spamming logs)
        failure_logged = False

        while True:
            # 2. READ DATA
            p1 = await clean_p.read_value()
            p2 = await mill_p.read_value()
            total_load = p1 + p2

            nec_clean = await clean_nec.read_value()
            nec_mill = await mill_nec.read_value()

            state_clean = await clean_state.read_value()
            state_mill = await mill_state.read_value()

            # Optional: Print status only every 2 seconds or if something major happens
            # For now, we print simplified status
            print(f"GRID: {total_load:.2f} kW | Mill Needed: {nec_mill} | Clean Needed: {nec_clean}")

            # 3. OVERLOAD LOGIC
            if total_load > FACTORY_MAX_LIMIT:

                # Check for Solvability
                can_stop_mill = (not nec_mill) and state_mill
                can_stop_clean = (not nec_clean) and state_clean

                # SCENARIO A: We can fix it!
                if can_stop_mill:
                    print(f"   >>> [OPPORTUNITY] Load High ({total_load:.2f} kW). Milling Machine is free to stop.")
                    print("   >>> ACTION: EMERGENCY STOP -> MILLING MACHINE")
                    await mill_state.write_value(False)
                    failure_logged = False  # Reset flag because we fixed it

                elif can_stop_clean:
                    print(f"   >>> [OPPORTUNITY] Load High ({total_load:.2f} kW). Cleaning Machine is free to stop.")
                    print("   >>> ACTION: EMERGENCY STOP -> CLEANING MACHINE")
                    await clean_state.write_value(False)
                    failure_logged = False

                # SCENARIO B: We CANNOT fix it (Both Necessary)
                else:
                    if not failure_logged:
                        print(f"   >>> [CRITICAL FAILURE] Grid Overload ({total_load:.2f} kW) detected!")
                        print("   >>> REASON: Both machines are strictly NECESSARY. Cannot shed load.")
                        print("   >>> STATUS: Waiting for production schedule change...")
                        failure_logged = True  # Lock the error message so it prints only once

            # 4. NORMAL / RECOVERY STATE
            else:
                failure_logged = False  # Reset flag as load is normal

                # Restore Power if Safe (Hysteresis of 5kW)
                if total_load < (FACTORY_MAX_LIMIT - 5.0):
                    if nec_mill and (not state_mill):
                        print("   >>> RECOVERY: Restarting Milling Machine (Required)")
                        await mill_state.write_value(True)

                    if nec_clean and (not state_clean):
                        print("   >>> RECOVERY: Restarting Cleaning Machine (Required)")
                        await clean_state.write_value(True)

            await asyncio.sleep(1)


if __name__ == "__main__":
    asyncio.run(main())