"""
PW-4: Train Selection.

Locates target train, clicks class tab, selects journey date.
Returns Book Now button selectors for Stage 2.
Target: 2-4 seconds.
"""
import asyncio

from agent import GoalType
from config.selectors import SELECTORS
from config.constants import get_class_full_name
from speedcore.network_interceptor import NetworkInterceptor
from speedcore.js_injector import FIND_TRAIN_ROW

S_TRAINS = SELECTORS["TRAINS"]


class PrewarmTrainSelect:
    def __init__(self, page, config, event_bus, agent=None):
        self.page = page
        self.config = config
        self.event_bus = event_bus
        self.journey = config["JOURNEY_DETAILS"]
        self.agent = agent

    async def execute(self):
        self.event_bus.emit("log", message="[PW-4] Selecting train...", level="phase")

        train_number = str(self.journey["train_number"]).strip()
        target_class = self.journey["class"]
        class_full = get_class_full_name(target_class)

        # Step 1: Find train row
        await self._wait_for_train_list()
        train_row_index = await self.page.evaluate(FIND_TRAIN_ROW, train_number)

        if train_row_index < 0:
            recovered = await self._attempt_recovery("target train not found in rendered results")
            if recovered:
                train_row_index = await self.page.evaluate(FIND_TRAIN_ROW, train_number)

        if train_row_index < 0:
            self.event_bus.emit("log",
                                message=f"Train {train_number} not found in results!",
                                level="error")
            raise RuntimeError(f"Train {train_number} not found")

        self.event_bus.emit("log",
                            message=f"Found train {train_number} at row {train_row_index}",
                            level="info")

        # Step 2: Register availability interceptor BEFORE clicking class tab
        interceptor = NetworkInterceptor(self.page, self.event_bus)
        avail_task = asyncio.create_task(interceptor.wait_for_availability(timeout=4000))

        # Step 3: Click class tab (this triggers the availability API call)
        await self._click_class_tab(train_row_index, target_class, class_full)

        # Step 4: Wait for availability cells to render in DOM
        await self._wait_for_availability_cells(train_row_index)
        await self._finalize_availability_wait(avail_task)

        # Step 5: Click target date in calendar
        await self._click_date_cell(train_row_index)

        # Step 6: Do not move ahead until this train row is actually bookable.
        try:
            await self._ensure_book_now_enabled(train_row_index)
        except Exception:
            recovered = await self._attempt_recovery("selected train row not bookable")
            if not recovered:
                raise
            await self._ensure_book_now_enabled(train_row_index)

        # Step 7: Build Book Now selectors scoped to this train
        book_now_selectors = self._build_book_now_selectors(train_row_index)
        self.event_bus.emit("log",
                            message=f"[PW-4] Train {train_number} selected, ready for Book Now",
                            level="phase")

        return {
            "selectors": book_now_selectors,
            "train_row_index": train_row_index,
            "train_number": train_number,
        }

    async def _wait_for_train_list(self):
        """Wait for train list component to render."""
        # Try the configured selector first, then fallbacks
        selectors = [
            S_TRAINS["TRAIN_COMPONENT"],
            ".bull-back",
            ".form-group.no-pad.list-group-item",
            'button:has-text("Book Now")',
        ]
        for sel in selectors:
            try:
                await self.page.wait_for_selector(sel, timeout=8000)
                self.event_bus.emit("log",
                                    message=f"Train list found via: {sel}",
                                    level="info")
                return
            except Exception:
                continue
        self.event_bus.emit("log",
                            message="Train list component not found after all selectors",
                            level="error")

    def _build_book_now_selectors(self, row_index):
        """Create row-scoped Book Now selectors first, then global fallbacks."""
        row_num = row_index + 1
        return [
            # Playwright-specific selector to scope Book Now to the exact train row.
            f":nth-match(.form-group.no-pad.bull-back.border-all, {row_num}) "
            f"button.btnDefault.train_Search:not(.disable-book)",
            f":nth-match(.form-group.no-pad.bull-back.border-all, {row_num}) "
            f"button.btnDefault.train_Search",
            *S_TRAINS["BOOK_NOW_CANDIDATES"],
        ]

    async def _click_class_tab(self, row_index, target_class, class_full):
        """Click the class tab for the target train, scoped to its row."""
        # Scope to the specific train row
        row_containers = self.page.locator(".form-group.no-pad.bull-back.border-all")
        row_count = await row_containers.count()

        if row_index < row_count:
            row = row_containers.nth(row_index)
        else:
            # Fallback: try app-train-avl-enq
            components = self.page.locator("app-train-avl-enq")
            if row_index < await components.count():
                row = components.nth(row_index)
            else:
                row = self.page  # last resort: search whole page

        # First recognize when the target class is already active in newer tabmenu UI.
        active_tab = row.locator(".ui-tabmenuitem.ui-state-active, .pre-avl.ui-state-active").first
        try:
            if await active_tab.count() > 0:
                active_text = await active_tab.text_content()
                if self._class_text_matches(active_text, target_class, class_full):
                    self.event_bus.emit("log",
                                        message=f"Class tab already active: {(active_text or '').upper().strip()}",
                                        level="info")
                    return
        except Exception:
            pass

        # Find class tabs within this specific train row
        for sel in S_TRAINS["CLASS_TAB_CANDIDATES"]:
            try:
                tabs = row.locator(sel)
                count = await tabs.count()
                for i in range(count):
                    text = await tabs.nth(i).text_content()
                    if self._class_text_matches(text, target_class, class_full):
                        text_upper = (text or "").upper().strip()
                        await tabs.nth(i).click()
                        self.event_bus.emit("log",
                                            message=f"Clicked class tab: {text_upper}",
                                            level="info")
                        return
            except Exception:
                continue

        self.event_bus.emit("log",
                            message=f"Class tab {target_class} not found",
                            level="error")

    def _class_text_matches(self, text, target_class, class_full):
        """Match both short code like 3A and full label like AC 3 Tier."""
        text_upper = (text or "").upper().replace("\n", " ").strip()
        text_upper = " ".join(text_upper.split())

        target_code = (target_class or "").upper().strip()
        target_full = (class_full or "").upper().strip()

        aliases = [target_code, target_full]
        alias_map = {
            "3A": ["AC 3 TIER", "AC 3 TIER (3A)"],
            "2A": ["AC 2 TIER", "AC 2 TIER (2A)"],
            "1A": ["AC FIRST CLASS", "AC FIRST CLASS (1A)", "FIRST AC"],
            "SL": ["SLEEPER", "SLEEPER (SL)"],
            "CC": ["AC CHAIR CAR", "CHAIR CAR"],
            "2S": ["SECOND SITTING"],
            "3E": ["AC 3 ECONOMY", "AC 3 TIER ECONOMY"],
        }
        aliases.extend(alias_map.get(target_code, []))

        for alias in aliases:
            alias = (alias or "").strip()
            if alias and alias in text_upper:
                return True
        return False

    async def _wait_for_availability_cells(self, row_index):
        """Wait for availability date cells to appear after class tab click."""
        # The availability loads lazily inside the train row. We poll for
        # date/status cells or an enabled Book Now button to avoid false positives.
        check_js = """
        (rowIndex) => {
            const rows = document.querySelectorAll('.form-group.no-pad.bull-back.border-all');
            const row = rows[rowIndex] || document.querySelectorAll('app-train-avl-enq')[rowIndex];
            if (!row) return {ready: false, reason: 'row not found'};

            const statusRe = /(WL|RAC|AVL|AVAILABLE|CURR|REGRET|TRAIN DEPARTED|NOT AVBL|GNWL|PQWL|RLWL)/i;
            const dateRe = /(Mon|Tue|Wed|Thu|Fri|Sat|Sun)[,\\s]+\\d{1,2}\\s+(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)/i;
            const shortDateRe = /\\b\\d{1,2}\\s+(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\\b/i;

            const nodes = row.querySelectorAll('td, div, span');
            const dateCells = [];
            for (const node of nodes) {
                const txt = (node.innerText || node.textContent || '').replace(/\\s+/g, ' ').trim();
                if (!txt || txt.length < 4 || txt.length > 90) continue;
                if ((dateRe.test(txt) || shortDateRe.test(txt)) && statusRe.test(txt)) {
                    dateCells.push(txt);
                }
            }

            const hasEnabledBookNow = Array.from(row.querySelectorAll('button')).some(btn => {
                const txt = (btn.innerText || btn.textContent || '').trim();
                return /book\\s*now/i.test(txt) && !btn.classList.contains('disable-book') && !btn.disabled;
            });

            return {
                ready: dateCells.length > 0 || hasEnabledBookNow,
                dateCellCount: dateCells.length,
                sample: dateCells.slice(0, 4),
                hasEnabledBookNow,
            };
        }
        """

        deadline = asyncio.get_event_loop().time() + 8
        while asyncio.get_event_loop().time() < deadline:
            try:
                state = await self.page.evaluate(check_js, row_index)
                if state.get("ready"):
                    self.event_bus.emit(
                        "log",
                        message=f"Availability cells loaded (cells={state.get('dateCellCount', 0)})",
                        level="info",
                    )
                    return
            except Exception:
                pass
            await asyncio.sleep(0.15)

        await asyncio.sleep(0.8)
        self.event_bus.emit("log",
                            message="Availability cells not fully detected, proceeding with fallback",
                            level="info")

    async def _finalize_availability_wait(self, avail_task):
        """Drain/cancel availability API waiter without blocking the flow."""
        try:
            await asyncio.wait_for(avail_task, timeout=0.2)
        except asyncio.TimeoutError:
            avail_task.cancel()
            self.event_bus.emit("log",
                                message="Availability API not observed, using DOM-ready signal",
                                level="info")
        except Exception:
            pass

    async def _click_date_cell(self, row_index):
        """Click the target date in the availability calendar, scoped to train row."""
        date_str = self.journey["journey_date"]
        # Parse DD/MM/YYYY
        parts = date_str.split("/")
        if len(parts) != 3:
            return

        day = parts[0].lstrip("0")
        month_num = int(parts[1])
        month_names = ["", "Jan", "Feb", "Mar", "Apr", "May", "Jun",
                       "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
        month_abbr = month_names[month_num] if month_num <= 12 else ""

        # IRCTC shows dates like "Tue, 31 Mar", "Wed, 01 Apr", "30 May" etc.
        date_labels = [
            f"{day} {month_abbr}",       # "30 May"
            f"{parts[0]} {month_abbr}",   # "30 May" (with leading zero)
            day,                          # "30" (last resort)
        ]

        # Use JS to find and click the date cell within the correct train row.
        # If exact date is missing, pick first non-departed date so execution can continue.
        click_js = """
        (args) => {
            const [rowIndex, dateLabels] = args;
            const rows = document.querySelectorAll('.form-group.no-pad.bull-back.border-all');
            const row = rows[rowIndex] || document.querySelectorAll('app-train-avl-enq')[rowIndex];
            if (!row) return {error: 'row not found'};

            const labelsUpper = dateLabels.map(x => String(x).toUpperCase());
            const dateRe = /(Mon|Tue|Wed|Thu|Fri|Sat|Sun)[,\\s]+\\d{1,2}\\s+(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)/i;
            const shortDateRe = /\\b\\d{1,2}\\s+(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\\b/i;
            const statusRe = /(WL|RAC|AVL|AVAILABLE|CURR|REGRET|TRAIN DEPARTED|NOT AVBL|GNWL|PQWL|RLWL)/i;

            const nodes = Array.from(row.querySelectorAll('.link .pre-avl, td.link .pre-avl, .pre-avl'));
            const candidates = [];

            for (const node of nodes) {
                const txtRaw = (node.innerText || node.textContent || '');
                const txt = txtRaw.replace(/\\s+/g, ' ').trim();
                if (!txt || txt.length < 4 || txt.length > 100) continue;
                if (!(dateRe.test(txt) || shortDateRe.test(txt))) continue;
                if (!statusRe.test(txt)) continue;

                let score = 0;
                const txtUpper = txt.toUpperCase();
                for (const label of labelsUpper) {
                    if (txtUpper.includes(label)) {
                        score = Math.max(score, label.length > 3 ? 100 : 60);
                    }
                }

                if (/TRAIN\\s*DEPARTED/i.test(txtUpper)) score -= 30;

                const clickable = node.matches('[tabindex], .pre-avl') ? node :
                    (node.querySelector('[tabindex], .pre-avl') || node.closest('[tabindex], .pre-avl') || node);

                if (clickable.classList && clickable.classList.contains('ui-state-disabled')) continue;

                const activeBonus = clickable.classList && clickable.classList.contains('ui-state-active') ? 5 : 0;
                const tabindexBonus = clickable.hasAttribute && clickable.hasAttribute('tabindex') ? 5 : 0;
                candidates.push({node: clickable, txt, score: score + activeBonus + tabindexBonus});
            }

            candidates.sort((a, b) => b.score - a.score);

            const best = candidates.find(c => c.score >= 90);
            if (best) {
                best.node.click();
                return {clicked: best.txt.substring(0, 80), mode: 'exact'};
            }

            const nonDeparted = candidates.find(c => !/TRAIN\\s*DEPARTED/i.test(c.txt));
            if (nonDeparted) {
                nonDeparted.node.click();
                return {clicked: nonDeparted.txt.substring(0, 80), mode: 'fallback_non_departed'};
            }

            const found = candidates.slice(0, 6).map(c => c.txt.substring(0, 60));
            return {error: 'date not found', dateLabels, cellTexts: found};
        }
        """
        result = await self.page.evaluate(click_js, [row_index, date_labels])

        if result.get("clicked"):
            self.event_bus.emit("log",
                                message=f"Clicked date cell ({result.get('mode', 'match')}): {result['clicked']}",
                                level="info")
        else:
            self.event_bus.emit("log",
                                message=f"Date cell not found: {result}",
                                level="info")

    async def _ensure_book_now_enabled(self, row_index):
        """Block progression until Book Now is enabled for the selected train row."""
        check_js = """
        (rowIndex) => {
            const rows = document.querySelectorAll('.form-group.no-pad.bull-back.border-all');
            const row = rows[rowIndex] || document.querySelectorAll('app-train-avl-enq')[rowIndex];
            if (!row) return {ok: false, reason: 'row not found'};

            const buttons = Array.from(row.querySelectorAll('button'))
                .filter(b => /book\\s*now/i.test((b.innerText || b.textContent || '').trim()));

            if (!buttons.length) return {ok: false, reason: 'book now button missing'};

            const btn = buttons[0];
            const className = btn.className || '';
            const disabled = !!btn.disabled || btn.classList.contains('disable-book');

            const selectedDate = (() => {
                const dateCards = Array.from(row.querySelectorAll('.link .pre-avl, td.link .pre-avl, .pre-avl'));
                const dateRe = /(Mon|Tue|Wed|Thu|Fri|Sat|Sun)[,\\s]+\\d{1,2}\\s+(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)/i;
                const statusRe = /(WL|RAC|AVL|AVAILABLE|CURR|REGRET|TRAIN DEPARTED|NOT AVBL|GNWL|PQWL|RLWL)/i;

                const activeCard = dateCards.find(card => {
                    const txt = (card.textContent || '').replace(/\\s+/g, ' ').trim();
                    if (!(dateRe.test(txt) && statusRe.test(txt))) return false;

                    const style = window.getComputedStyle(card);
                    const className = card.className || '';
                    return className.includes('ui-state-active') ||
                        card.getAttribute('aria-selected') === 'true' ||
                        style.borderColor !== 'rgb(221, 221, 221)';
                });

                return activeCard ? (activeCard.textContent || '').replace(/\\s+/g, ' ').trim() : '';
            })();

            return {
                ok: !disabled,
                reason: disabled ? 'book now still disabled' : 'ready',
                className,
                selectedDate,
                buttonText: (btn.innerText || btn.textContent || '').replace(/\\s+/g, ' ').trim(),
            };
        }
        """

        deadline = asyncio.get_event_loop().time() + 10
        last_state = {}
        while asyncio.get_event_loop().time() < deadline:
            try:
                state = await self.page.evaluate(check_js, row_index)
                last_state = state or {}
                if state and state.get("ok"):
                    self.event_bus.emit("log",
                                        message="Book Now enabled for selected train row",
                                        level="info")
                    return
            except Exception:
                pass
            await asyncio.sleep(0.15)

        raise RuntimeError(
            f"PW-4 incomplete: selected train row not bookable yet ({last_state})"
        )

    async def _attempt_recovery(self, reason):
        if not self.agent:
            return False

        async def has_book_now():
            try:
                rows = self.page.locator(".form-group.no-pad.bull-back.border-all")
                count = await rows.count()
                for i in range(count):
                    btn = rows.nth(i).locator('button:has-text("Book Now")').first
                    if await btn.is_visible():
                        return True
            except Exception:
                return False
            return False

        return await self.agent.attempt_recovery(
            self.page,
            GoalType.RECOVER_SELECTED_TRAIN_ROW,
            "PW4",
            validators=[has_book_now],
            failure_reason=reason,
        )
