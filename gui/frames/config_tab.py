"""
Configuration tab - all settings in one scrollable view.
Sections: Login, Browser, Journey, Passengers, Contact, Payment, Agent, Settings.
"""
import customtkinter as ctk
from utils.station_lookup import search_stations, get_station_name
from utils.train_lookup import search_trains, get_train_name
from config.constants import determine_tatkal_time, get_class_full_name


class ConfigTab(ctk.CTkScrollableFrame):
    def __init__(self, parent, config, save_callback):
        super().__init__(parent, fg_color="#0f172a")
        self.config = config
        self.save_callback = save_callback
        self.entries = {}

        self._build_login_section()
        self._build_browser_section()
        self._build_journey_section()
        self._build_passengers_section()
        self._build_contact_section()
        self._build_payment_section()
        self._build_agent_section()
        self._build_settings_section()

    def _section_header(self, text):
        lbl = ctk.CTkLabel(self, text=text, font=ctk.CTkFont(size=14, weight="bold"),
                           text_color="#60a5fa")
        lbl.pack(anchor="w", padx=10, pady=(15, 5))
        sep = ctk.CTkFrame(self, height=1, fg_color="#334155")
        sep.pack(fill="x", padx=10, pady=(0, 8))

    def _field_row(self, label, key, section, default="", show=None):
        frame = ctk.CTkFrame(self, fg_color="transparent")
        frame.pack(fill="x", padx=15, pady=2)

        lbl = ctk.CTkLabel(frame, text=label, font=ctk.CTkFont(size=12),
                           text_color="#cbd5e1", width=150, anchor="w")
        lbl.pack(side="left")

        val = self.config.get(section, {}).get(key, default)
        entry = ctk.CTkEntry(frame, font=ctk.CTkFont(size=12), fg_color="#1e293b",
                             border_color="#334155", text_color="#f8fafc",
                             show=show)
        entry.insert(0, str(val))
        entry.pack(side="left", fill="x", expand=True, padx=(5, 0))
        entry.bind("<FocusOut>", lambda e: self._on_change(section, key, entry))

        self.entries[(section, key)] = entry
        return entry

    def _build_login_section(self):
        self._section_header("Login Credentials")
        self._field_row("Username", "username", "IRCTC_CREDENTIALS")
        self._field_row("Password", "password", "IRCTC_CREDENTIALS", show="*")
        hint = ctk.CTkLabel(
            self,
            text="Env overrides supported: IRCTC_USERNAME / IRCTC_PASSWORD",
            font=ctk.CTkFont(size=11),
            text_color="#64748b",
        )
        hint.pack(anchor="w", padx=18, pady=(0, 4))

    def _build_browser_section(self):
        self._section_header("Browser Settings")
        self._field_row("Profile Path", "profile_path", "BROWSER")
        self._field_row("Profile Dir", "profile_dir", "BROWSER", default="Default")

        # Direct profile toggle
        frame = ctk.CTkFrame(self, fg_color="transparent")
        frame.pack(fill="x", padx=15, pady=2)
        lbl = ctk.CTkLabel(frame, text="Use Direct Profile", font=ctk.CTkFont(size=12),
                           text_color="#cbd5e1", width=150, anchor="w")
        lbl.pack(side="left")
        self.direct_profile_var = ctk.BooleanVar(
            value=self.config.get("BROWSER", {}).get("use_direct_profile", True)
        )
        switch = ctk.CTkSwitch(frame, text="", variable=self.direct_profile_var,
                                command=lambda: self._on_bool_change("BROWSER", "use_direct_profile",
                                                                      self.direct_profile_var))
        switch.pack(side="left", padx=5)

    def _build_journey_section(self):
        self._section_header("Journey Details")
        self._field_row("From Station", "from_station", "JOURNEY_DETAILS")
        self._field_row("From Name", "from_station_name", "JOURNEY_DETAILS")
        self._field_row("To Station", "to_station", "JOURNEY_DETAILS")
        self._field_row("To Name", "to_station_name", "JOURNEY_DETAILS")
        self._field_row("Journey Date", "journey_date", "JOURNEY_DETAILS")
        self._field_row("Train Number", "train_number", "JOURNEY_DETAILS")
        self._field_row("Train Name", "train_name", "JOURNEY_DETAILS")

        # Re-bind station/train fields to auto-fill names on FocusOut
        for key in ("from_station", "to_station", "train_number"):
            entry = self.entries[("JOURNEY_DETAILS", key)]
            entry.bind("<FocusOut>", lambda e, k=key, ent=entry:
                       self._on_station_or_train_change("JOURNEY_DETAILS", k, ent))

        # Class dropdown
        frame = ctk.CTkFrame(self, fg_color="transparent")
        frame.pack(fill="x", padx=15, pady=2)
        lbl = ctk.CTkLabel(frame, text="Class", font=ctk.CTkFont(size=12),
                           text_color="#cbd5e1", width=150, anchor="w")
        lbl.pack(side="left")
        classes = ["1A", "2A", "3A", "3E", "SL", "CC", "2S", "FC"]
        self.class_var = ctk.StringVar(
            value=self.config.get("JOURNEY_DETAILS", {}).get("class", "3A")
        )
        dropdown = ctk.CTkOptionMenu(frame, values=classes, variable=self.class_var,
                                      fg_color="#1e293b", button_color="#334155",
                                      command=lambda v: self._on_dropdown("JOURNEY_DETAILS", "class", v))
        dropdown.pack(side="left", padx=5)

        # Quota dropdown
        frame2 = ctk.CTkFrame(self, fg_color="transparent")
        frame2.pack(fill="x", padx=15, pady=2)
        lbl2 = ctk.CTkLabel(frame2, text="Quota", font=ctk.CTkFont(size=12),
                            text_color="#cbd5e1", width=150, anchor="w")
        lbl2.pack(side="left")
        quotas = ["GENERAL", "TATKAL", "PREMIUM TATKAL", "LADIES"]
        self.quota_var = ctk.StringVar(
            value=self.config.get("JOURNEY_DETAILS", {}).get("quota", "TATKAL")
        )
        dropdown2 = ctk.CTkOptionMenu(frame2, values=quotas, variable=self.quota_var,
                                       fg_color="#1e293b", button_color="#334155",
                                       command=lambda v: self._on_dropdown("JOURNEY_DETAILS", "quota", v))
        dropdown2.pack(side="left", padx=5)

    def _build_passengers_section(self):
        self._section_header("Passengers")
        self.passenger_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.passenger_frame.pack(fill="x", padx=10)

        passengers = self.config.get("PASSENGERS", [])
        self.passenger_entries = []

        for i, p in enumerate(passengers):
            self._add_passenger_row(i, p)

        # Add passenger button
        add_btn = ctk.CTkButton(self, text="+ Add Passenger", font=ctk.CTkFont(size=12),
                                fg_color="#1e40af", hover_color="#2563eb", height=30,
                                command=self._add_new_passenger)
        add_btn.pack(anchor="w", padx=15, pady=5)

    def _add_passenger_row(self, index, passenger):
        row = ctk.CTkFrame(self.passenger_frame, fg_color="#1e293b", corner_radius=6)
        row.pack(fill="x", padx=5, pady=2)

        idx_lbl = ctk.CTkLabel(row, text=f"#{index + 1}", font=ctk.CTkFont(size=11),
                               text_color="#64748b", width=30)
        idx_lbl.pack(side="left", padx=5)

        name_entry = ctk.CTkEntry(row, placeholder_text="Master List Name",
                                   font=ctk.CTkFont(size=11), fg_color="#0f172a",
                                   border_color="#334155", text_color="#f8fafc", width=160)
        name_entry.insert(0, passenger.get("master_list_name", ""))
        name_entry.pack(side="left", padx=2)

        age_entry = ctk.CTkEntry(row, placeholder_text="Age", font=ctk.CTkFont(size=11),
                                  fg_color="#0f172a", border_color="#334155",
                                  text_color="#f8fafc", width=50)
        age_entry.insert(0, str(passenger.get("age", "")))
        age_entry.pack(side="left", padx=2)

        gender_var = ctk.StringVar(value=passenger.get("gender", "Male"))
        gender_menu = ctk.CTkOptionMenu(row, values=["Male", "Female", "Transgender"],
                                         variable=gender_var, width=90,
                                         fg_color="#0f172a", button_color="#334155",
                                         font=ctk.CTkFont(size=11))
        gender_menu.pack(side="left", padx=2)

        berth_var = ctk.StringVar(value=passenger.get("berth_preference", "No Preference"))
        berth_menu = ctk.CTkOptionMenu(row, values=["Lower", "Middle", "Upper",
                                                      "Side Lower", "Side Upper", "No Preference"],
                                        variable=berth_var, width=110,
                                        fg_color="#0f172a", button_color="#334155",
                                        font=ctk.CTkFont(size=11))
        berth_menu.pack(side="left", padx=2)

        del_btn = ctk.CTkButton(row, text="X", width=28, height=28,
                                fg_color="#991b1b", hover_color="#b91c1c",
                                font=ctk.CTkFont(size=11),
                                command=lambda idx=index: self._remove_passenger(idx))
        del_btn.pack(side="right", padx=5)

        self.passenger_entries.append({
            "row": row,
            "name": name_entry,
            "age": age_entry,
            "gender": gender_var,
            "berth": berth_var,
        })

    def _add_new_passenger(self):
        new_p = {"master_list_name": "", "age": "", "gender": "Male",
                 "berth_preference": "No Preference", "food_preference": "No Preference"}
        idx = len(self.passenger_entries)
        self._add_passenger_row(idx, new_p)

    def _remove_passenger(self, index):
        if index < len(self.passenger_entries):
            entry = self.passenger_entries[index]
            entry["row"].destroy()
            self.passenger_entries.pop(index)

    def _build_contact_section(self):
        self._section_header("Contact Details")
        self._field_row("Mobile", "mobile", "CONTACT_DETAILS")

    def _build_payment_section(self):
        self._section_header("Payment")
        # Mode dropdown
        frame = ctk.CTkFrame(self, fg_color="transparent")
        frame.pack(fill="x", padx=15, pady=2)
        lbl = ctk.CTkLabel(frame, text="Payment Mode", font=ctk.CTkFont(size=12),
                           text_color="#cbd5e1", width=150, anchor="w")
        lbl.pack(side="left")
        modes = ["UPI", "CARD", "NET_BANKING"]
        self.payment_var = ctk.StringVar(
            value=self.config.get("PAYMENT", {}).get("mode", "UPI")
        )
        dropdown = ctk.CTkOptionMenu(frame, values=modes, variable=self.payment_var,
                                      fg_color="#1e293b", button_color="#334155",
                                      command=lambda v: self._on_dropdown("PAYMENT", "mode", v))
        dropdown.pack(side="left", padx=5)

        self._field_row("UPI ID", "upi_id", "PAYMENT")
        self._field_row("Bank Name", "bank_name", "PAYMENT")
        self._field_row("Preferred Gateway", "preferred_gateway", "PAYMENT", default="IRCTC iPay")

    def _build_agent_section(self):
        self._section_header("Recovery Agent")
        self._field_row("Confidence", "auto_execute_confidence", "AGENT", default="0.74")
        self._field_row("Max Attempts", "max_recovery_attempts", "AGENT", default="2")
        self._field_row("Takeover Timeout (ms)", "takeover_timeout_ms", "AGENT", default="3000")

        for label, key, default in [
            ("Agent Enabled", "enabled", True),
            ("DOM First", "dom_first", True),
            ("Native Input", "allow_native_input", True),
            ("Save Takeover Shots", "save_takeover_screenshots", True),
            ("Safe Pause On Challenge", "safe_pause_on_challenge", True),
        ]:
            frame = ctk.CTkFrame(self, fg_color="transparent")
            frame.pack(fill="x", padx=15, pady=2)
            lbl = ctk.CTkLabel(frame, text=label, font=ctk.CTkFont(size=12),
                               text_color="#cbd5e1", width=150, anchor="w")
            lbl.pack(side="left")
            var = ctk.BooleanVar(value=self.config.get("AGENT", {}).get(key, default))
            switch = ctk.CTkSwitch(frame, text="", variable=var,
                                   command=lambda k=key, v=var: self._on_bool_change("AGENT", k, v))
            switch.pack(side="left", padx=5)

    def _build_settings_section(self):
        self._section_header("Bot Settings")
        self._field_row("Tatkal Time", "tatkal_time", "BOT_CONFIG", default="BOOK_NOW")
        self._field_row("Click Delay (ms)", "click_delay_ms", "BOT_CONFIG", default="0")
        self._field_row("Retry Attempts", "retry_attempts", "BOT_CONFIG", default="3")
        self._field_row("Time Sync Interval (s)", "time_sync_interval_sec", "BOT_CONFIG", default="30")

        # Toggles
        for label, key, default in [
            ("Headless Mode", "headless_mode", False),
            ("Block Resources", "block_unnecessary_resources", True),
            ("Audio Alert", "audio_alert_on_captcha", True),
            ("Continuous Sync", "continuous_time_sync", True),
        ]:
            frame = ctk.CTkFrame(self, fg_color="transparent")
            frame.pack(fill="x", padx=15, pady=2)
            lbl = ctk.CTkLabel(frame, text=label, font=ctk.CTkFont(size=12),
                               text_color="#cbd5e1", width=150, anchor="w")
            lbl.pack(side="left")
            var = ctk.BooleanVar(value=self.config.get("BOT_CONFIG", {}).get(key, default))
            switch = ctk.CTkSwitch(frame, text="", variable=var,
                                    command=lambda k=key, v=var: self._on_bool_change("BOT_CONFIG", k, v))
            switch.pack(side="left", padx=5)

    def _on_change(self, section, key, entry):
        val = entry.get()
        if section not in self.config:
            self.config[section] = {}
        # Try numeric conversion
        try:
            val = int(val)
        except ValueError:
            try:
                val = float(val)
            except ValueError:
                pass
        self.config[section][key] = val
        self.save_callback()

    def _on_dropdown(self, section, key, value):
        if section not in self.config:
            self.config[section] = {}
        self.config[section][key] = value

        if section == "JOURNEY_DETAILS" and key == "class":
            self.config[section]["class_full"] = get_class_full_name(value)

        self.save_callback()

        # Auto-update tatkal_time when quota or class changes
        if section == "JOURNEY_DETAILS" and key in ("quota", "class"):
            self._auto_update_tatkal_time()

    def _on_bool_change(self, section, key, var):
        if section not in self.config:
            self.config[section] = {}
        self.config[section][key] = var.get()
        self.save_callback()

    def _on_station_or_train_change(self, section, key, entry):
        """Auto-fill station name or train name on FocusOut."""
        self._on_change(section, key, entry)

        value = entry.get().strip()
        if not value:
            return

        name_key = None
        result = None
        if key == "from_station":
            name_key = "from_station_name"
            result = get_station_name(value)
        elif key == "to_station":
            name_key = "to_station_name"
            result = get_station_name(value)
        elif key == "train_number":
            name_key = "train_name"
            result = get_train_name(value)

        if name_key and result:
            name_entry = self.entries.get((section, name_key))
            if name_entry:
                name_entry.delete(0, "end")
                name_entry.insert(0, result)
                self._on_change(section, name_key, name_entry)

    def _auto_update_tatkal_time(self):
        """Recalculate tatkal_time from current quota + class."""
        quota = self.config.get("JOURNEY_DETAILS", {}).get("quota", "GENERAL")
        travel_class = self.config.get("JOURNEY_DETAILS", {}).get("class", "3A")
        new_time = determine_tatkal_time(quota, travel_class)

        if "BOT_CONFIG" not in self.config:
            self.config["BOT_CONFIG"] = {}
        self.config["BOT_CONFIG"]["tatkal_time"] = new_time

        tatkal_entry = self.entries.get(("BOT_CONFIG", "tatkal_time"))
        if tatkal_entry:
            tatkal_entry.delete(0, "end")
            tatkal_entry.insert(0, new_time)

        self.save_callback()

    def collect_config(self):
        """Collect all current values from GUI into config dict."""
        # Collect text entries
        for (section, key), entry in self.entries.items():
            val = entry.get()
            try:
                val = int(val)
            except ValueError:
                try:
                    val = float(val)
                except ValueError:
                    pass
            if section not in self.config:
                self.config[section] = {}
            self.config[section][key] = val

        journey = self.config.setdefault("JOURNEY_DETAILS", {})
        journey["class"] = self.class_var.get()
        journey["quota"] = self.quota_var.get()
        journey["class_full"] = get_class_full_name(journey.get("class", "3A"))

        # Collect passengers
        passengers = []
        group_names = []
        for pe in self.passenger_entries:
            name = pe["name"].get().strip()
            if name:
                passengers.append({
                    "master_list_name": name,
                    "age": int(pe["age"].get() or 0),
                    "gender": pe["gender"].get(),
                    "berth_preference": pe["berth"].get(),
                    "food_preference": "No Preference",
                })
                group_names.append(name)

        self.config["PASSENGERS"] = passengers
        self.config["PASSENGER_GROUPS"] = {"all_passengers": group_names}
        self.config["ACTIVE_GROUP"] = "all_passengers"

        return self.config
