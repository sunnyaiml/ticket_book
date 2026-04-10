"""
EX-2 + EX-3: Wait for Passenger Form + Fill Passengers.

Waits for Angular passenger form to load, then fills all passengers
using master list autocomplete with JS-assisted speed.
Target: 2-4 seconds for filling (form load is IRCTC server-bound).
"""
import asyncio

from agent import GoalType
from config.selectors import SELECTORS
from speedcore.js_injector import (
    CHECK_PASSENGER_FORM, GET_PASSENGER_COUNT,
    SET_BERTH_PREFERENCE, SET_FOOD_PREFERENCE,
    SELECT_PASSENGER_FROM_MASTER_LIST,
)
from speedcore.selector_resolver import resolver

S_PASSENGER = SELECTORS["PASSENGER"]
S_BERTH = SELECTORS["BERTH_VALUES"]


class ExecutePassengers:
    def __init__(self, page, config, event_bus, agent=None):
        self.page = page
        self.config = config
        self.event_bus = event_bus
        self.agent = agent

    async def wait_for_passenger_form(self):
        """Wait for passenger form to load (IRCTC server-bound, 10-20s)."""
        self.event_bus.emit("log",
                            message="[EX-2] Waiting for passenger form...",
                            level="phase")

        timeout = self.config["BOT_CONFIG"].get("page_load_timeout", 25000)
        deadline = asyncio.get_event_loop().time() + timeout / 1000

        while asyncio.get_event_loop().time() < deadline:
            try:
                form_ready = await self.page.evaluate(CHECK_PASSENGER_FORM)
                if form_ready:
                    self.event_bus.emit("log",
                                        message="[EX-2] Passenger form loaded",
                                        level="phase")
                    await asyncio.sleep(0.5)  # Brief settle time
                    return
            except Exception:
                pass
            await asyncio.sleep(0.1)

        # Final fallback: wait for selector
        try:
            await self.page.wait_for_selector(
                S_PASSENGER["PASSENGER_COMPONENT"], timeout=10000
            )
            self.event_bus.emit("log",
                                message="[EX-2] Passenger form detected via selector",
                                level="info")
        except Exception:
            recovered = await self._attempt_recovery("passenger form did not load")
            if recovered:
                return
            self.event_bus.emit("log",
                                message="[EX-2] Passenger form timeout!",
                                level="error")
            raise RuntimeError(
                "EX-2 failed: passenger form did not load after Book Now. "
                "Stopping execution to avoid wrong-phase actions."
            )

    async def fill_passengers(self):
        """Fill all passenger details from master list."""
        self.event_bus.emit("log", message="[EX-3] Filling passengers...", level="phase")

        active_group = self.config.get("ACTIVE_GROUP", "all_passengers")
        groups = self.config.get("PASSENGER_GROUPS", {})
        passenger_names = groups.get(active_group, [])

        all_passengers = self.config.get("PASSENGERS", [])

        # Build ordered passenger list from active group
        passengers = []
        for name in passenger_names:
            for p in all_passengers:
                if p.get("master_list_name", "").lower() == name.lower():
                    passengers.append(p)
                    break

        if not passengers:
            passengers = all_passengers

        self.event_bus.emit("log",
                            message=f"Filling {len(passengers)} passenger(s)",
                            level="info")

        # Ensure enough passenger rows exist
        current_count = await self.page.evaluate(GET_PASSENGER_COUNT)
        for _ in range(len(passengers) - current_count):
            try:
                add_loc, _ = await resolver.resolve(
                    self.page, S_PASSENGER["ADD_PASSENGER_CANDIDATES"], timeout=2000
                )
                if add_loc:
                    await add_loc.click()
                    await asyncio.sleep(0.3)
            except Exception:
                break

        # Fill each passenger sequentially (Playwright serializes page operations)
        for i, passenger in enumerate(passengers):
            await self._fill_single_passenger(i, passenger)

        self.event_bus.emit("log",
                            message=f"[EX-3] All {len(passengers)} passengers filled",
                            level="phase")

    async def _fill_single_passenger(self, index, passenger):
        """Fill a single passenger from master list autocomplete."""
        name = passenger.get("master_list_name", "")
        berth = passenger.get("berth_preference", "No Preference")
        food = passenger.get("food_preference", "No Preference")

        self.event_bus.emit("log",
                            message=f"  Passenger {index + 1}: {name}",
                            level="info")

        # Step 1: Click autocomplete input for this passenger
        autocompletes = self.page.locator(S_PASSENGER["NAME_AUTOCOMPLETE"])
        if index >= await autocompletes.count():
            self.event_bus.emit("log",
                                message=f"Passenger row {index} not found",
                                level="error")
            return

        ac_input = autocompletes.nth(index).locator("input").first
        try:
            await ac_input.click()
        except Exception:
            pass
        await asyncio.sleep(0.1)

        # Step 2: Use the row's own autocomplete panel and match against
        # IRCTC's visible masterPassengerName entries.
        result = await self.page.evaluate(
            SELECT_PASSENGER_FROM_MASTER_LIST,
            [index, name]
        )

        if result.get("ok"):
            self.event_bus.emit("log",
                                message=f"  Selected from master list: {result.get('selectedText', name)}",
                                level="info")
        else:
            self.event_bus.emit("log",
                                message=f"  Master list match failed for {name}: {result}",
                                level="info")
            await self._fallback_manual_fill(index, passenger)
            return

        await asyncio.sleep(0.15)

        # Step 5: Set berth preference
        berth_value = S_BERTH.get(berth, "")
        if berth_value:
            await self.page.evaluate(SET_BERTH_PREFERENCE, [index, berth_value])

        # Step 6: Set food preference
        if food and food != "No Preference":
            await self.page.evaluate(SET_FOOD_PREFERENCE, [index, food])

    async def _fallback_manual_fill(self, index, passenger):
        """Fallback: manually fill passenger name, age, gender."""
        name = passenger.get("master_list_name", "")
        age = passenger.get("age", "")
        gender = passenger.get("gender", "Male")

        self.event_bus.emit("log",
                            message=f"  Manual fill for {name}",
                            level="info")

        # Fill name
        try:
            autocompletes = self.page.locator(S_PASSENGER["NAME_AUTOCOMPLETE"])
            ac_input = autocompletes.nth(index).locator("input").first
            await ac_input.fill(name)
            await asyncio.sleep(0.2)

            # Press Escape to close any dropdown
            await ac_input.press("Escape")
        except Exception:
            pass

        # Fill age
        if age:
            try:
                age_inputs = self.page.locator(S_PASSENGER["AGE_INPUT"])
                if index < await age_inputs.count():
                    await age_inputs.nth(index).fill(str(age))
            except Exception:
                pass

        # Select gender
        try:
            gender_selects = self.page.locator(S_PASSENGER["GENDER_CANDIDATES"][0])
            if index < await gender_selects.count():
                await gender_selects.nth(index).select_option(label=gender)
        except Exception:
            pass

    async def _is_passenger_form_ready(self):
        try:
            return await self.page.locator(S_PASSENGER["PASSENGER_COMPONENT"]).first.is_visible()
        except Exception:
            return False

    async def _attempt_recovery(self, reason):
        if not self.agent:
            return False
        return await self.agent.attempt_recovery(
            self.page,
            GoalType.RECOVER_PASSENGER_FORM,
            "EX2",
            validators=[self._is_passenger_form_ready],
            failure_reason=reason,
        )
